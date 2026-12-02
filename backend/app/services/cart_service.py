from datetime import datetime
from typing import Optional, Union
import uuid
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from fastapi import HTTPException, status

from app.models.sqlalchemy.cart import Cart, Cart_Item
from app.models.sqlalchemy.product import Product, ProductSize
from app.schemas.cart_schemas import (
    CartItemAdd,
    CartItemUpdate,
    CartItemResponse,
    CartResponse,
    ProductInCart
)


class CartService:
    @staticmethod
    def get_or_create_cart(db: Session, user_uuid: Union[uuid.UUID, str]) -> Cart:
        """Retrieve existing cart for the authenticated user, or create one if none exists."""
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)

        cart = (
            db.query(Cart)
            .options(
                joinedload(Cart.items).joinedload(Cart_Item.product_size).joinedload(ProductSize.product),
                joinedload(Cart.items).joinedload(Cart_Item.product)
            )
            .filter(Cart.user_id == user_uuid)
            .first()
        )

        if not cart:
            cart = Cart(user_id=user_uuid, created_at=datetime.utcnow())
            db.add(cart)
            try:
                db.commit()
                db.refresh(cart)
            except Exception:
                db.rollback()
                raise

        return cart

    @staticmethod
    def format_cart_response(cart: Cart) -> CartResponse:
        """Convert a Cart ORM instance into CartResponse with item details, subtotals, tax, and total."""
        items_response = []
        subtotal = 0.0
        total_items = 0

        for item in cart.items:
            item_subtotal = round(item.price * item.quantity, 2)
            subtotal += item_subtotal
            total_items += item.quantity

            # Resolve product
            prod = item.product
            if not prod and item.product_size and item.product_size.product:
                prod = item.product_size.product

            size_label = item.product_size.size if item.product_size else ""

            prod_in_cart = None
            if prod:
                prod_in_cart = ProductInCart(
                    id=prod.id,
                    slug=prod.slug or "",
                    product_name=prod.product_name or "",
                    product_type=prod.product_type,
                    price=prod.price,
                    sale_price=prod.sale_price,
                    blurb=prod.blurb,
                    image_url=prod.image_url
                )

            items_response.append(CartItemResponse(
                id=item.id,
                cart_id=item.cart_id,
                product_id=item.product_id,
                product_size_id=item.product_size_id,
                size=size_label,
                quantity=item.quantity,
                price=item.price,
                subtotal=item_subtotal,
                product=prod_in_cart
            ))

        if total_items == 0 or subtotal == 0.0:
            return CartResponse(
                id=cart.id,
                user_id=cart.user_id,
                items=items_response,
                total_items=0,
                subtotal=0.0,
                tax=0.0,
                total=0.0,
                created_at=cart.created_at
            )

        from decimal import Decimal
        from app.services.order_service import OrderService

        subtotal_dec = Decimal(str(round(subtotal, 2)))
        fin = OrderService.calculate_financials(subtotal=subtotal_dec)
        tax_amount = float(fin["tax_amount"])
        cart_total = float(fin["subtotal"]) if OrderService.get_tax_inclusive() else float(round(subtotal + tax_amount, 2))

        return CartResponse(
            id=cart.id,
            user_id=cart.user_id,
            items=items_response,
            total_items=total_items,
            subtotal=float(fin["subtotal"]),
            tax=tax_amount,
            total=cart_total,
            created_at=cart.created_at
        )

    @staticmethod
    def get_cart(db: Session, user_uuid: Union[uuid.UUID, str]) -> CartResponse:
        """Fetch the current cart for the authenticated user."""
        cart = CartService.get_or_create_cart(db, user_uuid)
        return CartService.format_cart_response(cart)

    @staticmethod
    def add_item_to_cart(
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        item_data: CartItemAdd
    ) -> CartResponse:
        """Add a product variant to the user's cart, validating stock and existing quantity."""
        if item_data.quantity <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quantity must be greater than zero"
            )

        # 1. Validate Product exists
        product = db.query(Product).filter(Product.id == item_data.product_id).first()
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found"
            )

        # 2. Validate Product Size / Variant
        product_size = None
        if item_data.product_size_id is not None:
            product_size = (
                db.query(ProductSize)
                .filter(
                    ProductSize.size_id == item_data.product_size_id,
                    ProductSize.product_id == product.id
                )
                .first()
            )
            if not product_size:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Product size variant not found for this product"
                )
        elif item_data.size:
            product_size = (
                db.query(ProductSize)
                .filter(
                    func.lower(ProductSize.size) == func.lower(item_data.size.strip()),
                    ProductSize.product_id == product.id
                )
                .first()
            )
            if not product_size:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Size '{item_data.size}' not found for this product"
                )
        else:
            # Check if product has exactly one size (e.g. 'One Size' or accessories)
            available_sizes = db.query(ProductSize).filter(ProductSize.product_id == product.id).all()
            if len(available_sizes) == 1:
                product_size = available_sizes[0]
            elif len(available_sizes) > 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Please select a valid size for this product"
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Product has no available variants"
                )

        # 3. Get or create the user's cart
        cart = CartService.get_or_create_cart(db, user_uuid)

        # 4. Check for existing cart item (same product and size)
        existing_item = (
            db.query(Cart_Item)
            .filter(
                Cart_Item.cart_id == cart.id,
                Cart_Item.product_id == product.id,
                Cart_Item.product_size_id == product_size.size_id
            )
            .first()
        )

        existing_qty = existing_item.quantity if existing_item else 0
        new_total_qty = existing_qty + item_data.quantity

        # 5. Validate stock availability
        if new_total_qty > product_size.stock_quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient stock. Requested: {new_total_qty}, Available: {product_size.stock_quantity}"
            )

        # 6. Authoritative pricing from database
        unit_price = product.sale_price if product.sale_price is not None else product.price

        # 7. Persist item
        try:
            if existing_item:
                existing_item.quantity = new_total_qty
                existing_item.price = unit_price
            else:
                new_item = Cart_Item(
                    cart_id=cart.id,
                    product_id=product.id,
                    product_size_id=product_size.size_id,
                    quantity=item_data.quantity,
                    price=unit_price
                )
                db.add(new_item)
            db.commit()
        except Exception:
            db.rollback()
            raise

        # Re-fetch cart with joined relationships
        cart = CartService.get_or_create_cart(db, user_uuid)
        return CartService.format_cart_response(cart)

    @staticmethod
    def update_cart_item_quantity(
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        item_id: int,
        quantity: int
    ) -> CartResponse:
        """Update the quantity of an item belonging to the authenticated user's cart."""
        if quantity <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quantity must be greater than zero"
            )

        cart = CartService.get_or_create_cart(db, user_uuid)

        item = db.query(Cart_Item).filter(Cart_Item.id == item_id).first()
        if not item or item.cart_id != cart.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cart item not found"
            )

        # Validate against stock
        product_size = db.query(ProductSize).filter(ProductSize.size_id == item.product_size_id).first()
        if product_size and quantity > product_size.stock_quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient stock. Requested: {quantity}, Available: {product_size.stock_quantity}"
            )

        try:
            item.quantity = quantity
            db.commit()
        except Exception:
            db.rollback()
            raise

        cart = CartService.get_or_create_cart(db, user_uuid)
        return CartService.format_cart_response(cart)

    @staticmethod
    def remove_cart_item(
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        item_id: int
    ) -> CartResponse:
        """Remove a specific item belonging to the authenticated user's cart."""
        cart = CartService.get_or_create_cart(db, user_uuid)

        item = db.query(Cart_Item).filter(Cart_Item.id == item_id).first()
        if not item or item.cart_id != cart.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cart item not found"
            )

        try:
            db.delete(item)
            db.commit()
        except Exception:
            db.rollback()
            raise

        cart = CartService.get_or_create_cart(db, user_uuid)
        return CartService.format_cart_response(cart)

    @staticmethod
    def clear_cart(db: Session, user_uuid: Union[uuid.UUID, str]) -> CartResponse:
        """Clear all items from the authenticated user's cart."""
        cart = CartService.get_or_create_cart(db, user_uuid)

        try:
            db.query(Cart_Item).filter(Cart_Item.cart_id == cart.id).delete()
            db.commit()
        except Exception:
            db.rollback()
            raise

        cart = CartService.get_or_create_cart(db, user_uuid)
        return CartService.format_cart_response(cart)
