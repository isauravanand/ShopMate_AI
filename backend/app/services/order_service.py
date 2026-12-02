import re
import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
from typing import List, Optional, Union, Dict, Any
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status

from app.config import (
    TAX_RATE,
    TAX_INCLUSIVE,
    FREE_SHIPPING_THRESHOLD,
    STANDARD_SHIPPING_FEE,
)
from app.models.sqlalchemy.order import Order, OrderItem, ShippingAddress
from app.models.sqlalchemy.cart import Cart, Cart_Item
from app.models.sqlalchemy.product import Product, ProductSize
from app.schemas.order_schemas import (
    AddressCreate,
    AddressResponse,
    CheckoutPreviewItem,
    CheckoutPreviewResponse,
    OrderCreateRequest,
    OrderItemResponse,
    OrderResponse,
    OrderListResponse,
)


class OrderService:
    IDEMPOTENCY_KEY_REGEX = re.compile(r"^[a-zA-Z0-9_\-:]+$")

    @classmethod
    def get_tax_rate(cls) -> Decimal:
        return Decimal(str(TAX_RATE))

    @classmethod
    def get_tax_inclusive(cls) -> bool:
        return bool(TAX_INCLUSIVE)

    @classmethod
    def get_free_shipping_threshold(cls) -> Decimal:
        return Decimal(str(FREE_SHIPPING_THRESHOLD))

    @classmethod
    def get_standard_shipping_fee(cls) -> Decimal:
        return Decimal(str(STANDARD_SHIPPING_FEE))

    @classmethod
    def calculate_financials(
        cls,
        subtotal: Decimal,
        discount_amount: Decimal = Decimal('0.00'),
        tax_rate: Optional[Decimal] = None,
        tax_inclusive: Optional[bool] = None,
        free_shipping_threshold: Optional[Decimal] = None,
        standard_shipping_fee: Optional[Decimal] = None,
    ) -> Dict[str, Decimal]:
        """
        Single authoritative calculation helper for checkout preview and order creation.
        Enforces Decimal arithmetic and ROUND_HALF_UP rounding rules.
        """
        subtotal = Decimal(str(subtotal)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        discount_amount = Decimal(str(discount_amount)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        rate = cls.get_tax_rate() if tax_rate is None else Decimal(str(tax_rate))
        is_inclusive = cls.get_tax_inclusive() if tax_inclusive is None else bool(tax_inclusive)
        threshold = cls.get_free_shipping_threshold() if free_shipping_threshold is None else Decimal(str(free_shipping_threshold))
        fee = cls.get_standard_shipping_fee() if standard_shipping_fee is None else Decimal(str(standard_shipping_fee))

        # Shipping Calculation
        if subtotal == Decimal('0.00'):
            shipping_charge = Decimal('0.00')
            amount_to_free_shipping = threshold
        elif subtotal >= threshold:
            shipping_charge = Decimal('0.00')
            amount_to_free_shipping = Decimal('0.00')
        else:
            shipping_charge = fee
            amount_to_free_shipping = (threshold - subtotal).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        # Tax & Final Total Calculation
        if is_inclusive:
            # Catalog prices already contain tax
            if rate > Decimal('0.00'):
                tax_amount = (subtotal - (subtotal / (Decimal('1.00') + rate))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            else:
                tax_amount = Decimal('0.00')
            final_total = (subtotal + shipping_charge - discount_amount).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        else:
            # Tax is exclusive and added on top of subtotal
            tax_amount = (subtotal * rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            final_total = (subtotal + shipping_charge + tax_amount - discount_amount).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        return {
            "subtotal": subtotal,
            "discount_amount": discount_amount,
            "shipping_charge": shipping_charge,
            "tax_amount": tax_amount,
            "final_total": final_total,
            "free_shipping_threshold": threshold,
            "amount_to_free_shipping": amount_to_free_shipping,
        }

    @classmethod
    def validate_idempotency_key(cls, key: Optional[str]) -> str:
        """Strict validation of client idempotency key length and format."""
        if not key or not key.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Idempotency key is required to place an order."
            )
        clean_key = key.strip()
        if len(clean_key) < 8 or len(clean_key) > 64:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Idempotency key must be between 8 and 64 characters in length."
            )
        if not cls.IDEMPOTENCY_KEY_REGEX.match(clean_key):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Idempotency key contains invalid characters. Only alphanumeric, hyphens, underscores, and colons are permitted."
            )
        return clean_key

    @classmethod
    def format_order_item_response(cls, item: OrderItem) -> OrderItemResponse:
        return OrderItemResponse(
            id=item.id,
            product_id=item.product_id,
            product_size_id=item.product_size_id,
            product_name=item.product_name_snapshot,
            product_image=item.product_image_snapshot,
            selected_size=item.selected_size_or_variant,
            quantity=item.quantity,
            unit_price=Decimal(str(item.unit_price)),
            line_total=Decimal(str(item.line_total)),
        )

    @classmethod
    def format_order_response(cls, order: Order) -> OrderResponse:
        items = [cls.format_order_item_response(item) for item in (order.items or [])]
        return OrderResponse(
            id=order.id,
            order_uuid=order.order_uuid,
            order_number=order.order_number,
            user_id=order.user_id,
            subtotal=Decimal(str(order.subtotal)),
            discount_amount=Decimal(str(order.discount_amount)),
            shipping_charge=Decimal(str(order.shipping_charge)),
            tax_amount=Decimal(str(order.tax_amount)),
            final_total=Decimal(str(order.final_total)),
            shipping_address_snapshot=order.shipping_address_snapshot or {},
            shipping_address_id=order.shipping_address_id,
            order_status=order.order_status,
            payment_status=order.payment_status,
            idempotency_key=order.idempotency_key,
            created_at=order.created_at or datetime.utcnow(),
            updated_at=order.updated_at or datetime.utcnow(),
            items=items,
        )

    @classmethod
    def checkout_preview(cls, db: Session, user_uuid: Union[uuid.UUID, str]) -> CheckoutPreviewResponse:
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

        if not cart or not cart.items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cart is empty"
            )

        preview_items: List[CheckoutPreviewItem] = []
        subtotal = Decimal('0.00')
        total_items = 0
        has_price_changes = False
        has_inventory_issues = False
        warnings: List[str] = []

        for item in cart.items:
            total_items += item.quantity
            prod = item.product
            if not prod and item.product_size and item.product_size.product:
                prod = item.product_size.product

            if not prod:
                has_inventory_issues = True
                warnings.append(f"Item #{item.id} is no longer available in the catalog.")
                continue

            current_unit_price = Decimal(str(prod.sale_price if prod.sale_price is not None else prod.price)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            cart_unit_price = Decimal(str(item.price)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

            price_changed = current_unit_price != cart_unit_price
            if price_changed:
                has_price_changes = True
                warnings.append(
                    f"Price for '{prod.product_name}' changed from ₹{cart_unit_price} to ₹{current_unit_price}."
                )

            stock_available = item.product_size.stock_quantity if item.product_size else 0
            is_available = stock_available >= item.quantity

            if not is_available:
                has_inventory_issues = True
                warnings.append(
                    f"Insufficient stock for '{prod.product_name}' ({item.product_size.size if item.product_size else 'Default'}). "
                    f"Available: {stock_available}, Requested: {item.quantity}."
                )

            line_total = (current_unit_price * Decimal(item.quantity)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            subtotal += line_total

            preview_items.append(
                CheckoutPreviewItem(
                    product_id=prod.id,
                    product_size_id=item.product_size_id,
                    product_name=prod.product_name or "Product",
                    image_url=prod.image_url,
                    size=item.product_size.size if item.product_size else "",
                    quantity=item.quantity,
                    current_unit_price=current_unit_price,
                    cart_unit_price=cart_unit_price,
                    line_total=line_total,
                    available_stock=stock_available,
                    is_available=is_available,
                    price_changed=price_changed,
                )
            )

        # Authoritative financial calculation using shared helper
        fin = cls.calculate_financials(subtotal=subtotal, discount_amount=Decimal('0.00'))

        return CheckoutPreviewResponse(
            items=preview_items,
            total_items=total_items,
            subtotal=fin["subtotal"],
            discount_amount=fin["discount_amount"],
            shipping_charge=fin["shipping_charge"],
            tax_amount=fin["tax_amount"],
            final_total=fin["final_total"],
            free_shipping_threshold=fin["free_shipping_threshold"],
            amount_to_free_shipping=fin["amount_to_free_shipping"],
            has_price_changes=has_price_changes,
            has_inventory_issues=has_inventory_issues,
            warnings=warnings,
        )

    @classmethod
    def create_order(
        cls,
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        order_data: OrderCreateRequest,
        idempotency_key_header: Optional[str] = None
    ) -> OrderResponse:
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)

        # 1. Mandatory Idempotency Validation
        raw_key = idempotency_key_header or order_data.idempotency_key
        idempotency_key = cls.validate_idempotency_key(raw_key)

        # 2. Check for existing order by (user_id, idempotency_key)
        existing_order = (
            db.query(Order)
            .options(joinedload(Order.items))
            .filter(Order.user_id == user_uuid, Order.idempotency_key == idempotency_key)
            .first()
        )
        if existing_order:
            return cls.format_order_response(existing_order)

        # 3. Shipping Address Resolution
        shipping_address_id: Optional[int] = None
        address_snapshot: Dict[str, Any] = {}

        if order_data.shipping_address_id:
            addr = (
                db.query(ShippingAddress)
                .filter(ShippingAddress.id == order_data.shipping_address_id, ShippingAddress.user_id == user_uuid)
                .first()
            )
            if not addr:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Specified shipping address not found"
                )
            shipping_address_id = addr.id
            address_snapshot = {
                "full_name": addr.full_name,
                "address_line1": addr.address_line1,
                "address_line2": addr.address_line2,
                "city": addr.city,
                "state": addr.state,
                "postal_code": addr.postal_code,
                "country": addr.country,
                "phone": addr.phone,
            }
        elif order_data.shipping_address:
            addr_in = order_data.shipping_address
            address_snapshot = {
                "full_name": addr_in.full_name.strip(),
                "address_line1": addr_in.address_line1.strip(),
                "address_line2": (addr_in.address_line2 or "").strip() or None,
                "city": addr_in.city.strip(),
                "state": addr_in.state.strip(),
                "postal_code": addr_in.postal_code.strip(),
                "country": (addr_in.country or "India").strip(),
                "phone": addr_in.phone.strip(),
            }

            if addr_in.save_address:
                new_address = ShippingAddress(
                    user_id=user_uuid,
                    full_name=address_snapshot["full_name"],
                    address_line1=address_snapshot["address_line1"],
                    address_line2=address_snapshot["address_line2"],
                    city=address_snapshot["city"],
                    state=address_snapshot["state"],
                    postal_code=address_snapshot["postal_code"],
                    country=address_snapshot["country"],
                    phone=address_snapshot["phone"],
                    is_default=addr_in.is_default,
                )
                db.add(new_address)
                db.flush()
                shipping_address_id = new_address.id
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A valid shipping address is required to place an order"
            )

        # 4. Retrieve Cart and Cart Items
        cart = (
            db.query(Cart)
            .filter(Cart.user_id == user_uuid)
            .first()
        )
        if not cart:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot place order: Cart is empty"
            )

        cart_items = db.query(Cart_Item).filter(Cart_Item.cart_id == cart.id).all()
        if not cart_items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot place order: Cart is empty"
            )

        # 5. Concurrency Protection & Row-Level Locking (SELECT ... FOR UPDATE)
        # Lock ProductSize inventory records in consistent ascending order to prevent deadlocks
        size_ids = [item.product_size_id for item in cart_items if item.product_size_id is not None]
        if not size_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cart items contain invalid variant selections"
            )

        sorted_size_ids = sorted(list(set(size_ids)))
        locked_sizes = (
            db.query(ProductSize)
            .filter(ProductSize.size_id.in_(sorted_size_ids))
            .with_for_update()
            .all()
        )
        size_map = {s.size_id: s for s in locked_sizes}

        # 6. Validate Product Availability & Inventory
        subtotal = Decimal('0.00')
        order_items_data = []

        for item in cart_items:
            product_size = size_map.get(item.product_size_id)
            if not product_size:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Product variant for item #{item.id} is no longer available"
                )

            product = db.query(Product).filter(Product.id == product_size.product_id).first()
            if not product or product.id != item.product_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Product variant for item #{item.id} does not match product"
                )

            if product_size.stock_quantity < item.quantity:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Insufficient inventory for '{product.product_name}' ({product_size.size}). "
                        f"Requested: {item.quantity}, Available: {product_size.stock_quantity}"
                    )
                )

            # Server-authoritative price calculation
            unit_price = Decimal(str(product.sale_price if product.sale_price is not None else product.price)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            line_total = (unit_price * Decimal(item.quantity)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            subtotal += line_total

            order_items_data.append({
                "product_id": product.id,
                "product_size_id": product_size.size_id,
                "product_name_snapshot": product.product_name or "Product",
                "product_image_snapshot": product.image_url,
                "selected_size_or_variant": product_size.size,
                "quantity": item.quantity,
                "unit_price": unit_price,
                "line_total": line_total,
                "product_size_ref": product_size,
            })

        # Monetary Calculations using shared helper
        fin = cls.calculate_financials(subtotal=subtotal, discount_amount=Decimal('0.00'))

        # Generate unique human-readable order number
        order_number = f"ORD-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

        try:
            # Create Order
            now = datetime.utcnow()
            order = Order(
                order_uuid=uuid.uuid4(),
                order_number=order_number,
                user_id=user_uuid,
                subtotal=fin["subtotal"],
                discount_amount=fin["discount_amount"],
                shipping_charge=fin["shipping_charge"],
                tax_amount=fin["tax_amount"],
                final_total=fin["final_total"],
                shipping_address_id=shipping_address_id,
                shipping_address_snapshot=address_snapshot,
                order_status="PENDING",
                payment_status="PENDING",
                idempotency_key=idempotency_key,
                created_at=now,
                updated_at=now,
            )
            db.add(order)
            db.flush()

            # Create Order Items & Decrement Inventory
            for item_data in order_items_data:
                order_item = OrderItem(
                    order_id=order.id,
                    product_id=item_data["product_id"],
                    product_size_id=item_data["product_size_id"],
                    product_name_snapshot=item_data["product_name_snapshot"],
                    product_image_snapshot=item_data["product_image_snapshot"],
                    selected_size_or_variant=item_data["selected_size_or_variant"],
                    quantity=item_data["quantity"],
                    unit_price=item_data["unit_price"],
                    line_total=item_data["line_total"],
                    created_at=now,
                )
                db.add(order_item)

                # Safely deduct stock
                item_data["product_size_ref"].stock_quantity -= item_data["quantity"]

            # Clear cart only after successful order items creation
            db.query(Cart_Item).filter(Cart_Item.cart_id == cart.id).delete()

            db.commit()
            db.refresh(order)
            return cls.format_order_response(order)

        except IntegrityError:
            # Race condition handling: a concurrent request committed with the same (user_id, idempotency_key)
            db.rollback()
            existing = (
                db.query(Order)
                .options(joinedload(Order.items))
                .filter(Order.user_id == user_uuid, Order.idempotency_key == idempotency_key)
                .first()
            )
            if existing:
                return cls.format_order_response(existing)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Concurrent checkout request conflicted. Please retry."
            )

        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to place order: {str(e)}"
            )

    @classmethod
    def get_user_orders(
        cls,
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        page: int = 1,
        size: int = 10
    ) -> OrderListResponse:
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)

        if page < 1:
            page = 1
        if size < 1 or size > 100:
            size = 10

        query = (
            db.query(Order)
            .options(joinedload(Order.items))
            .filter(Order.user_id == user_uuid)
            .order_by(Order.created_at.desc())
        )

        total = query.count()
        pages = (total + size - 1) // size if total > 0 else 1
        orders = query.offset((page - 1) * size).limit(size).all()

        return OrderListResponse(
            items=[cls.format_order_response(o) for o in orders],
            total=total,
            page=page,
            size=size,
            pages=pages,
        )

    @classmethod
    def get_order_by_identifier(
        cls,
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        order_identifier: str
    ) -> OrderResponse:
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)

        query = db.query(Order).options(joinedload(Order.items)).filter(Order.user_id == user_uuid)

        order = None
        if order_identifier.isdigit():
            order = query.filter(Order.id == int(order_identifier)).first()

        if not order:
            try:
                parsed_uuid = uuid.UUID(order_identifier)
                order = query.filter(Order.order_uuid == parsed_uuid).first()
            except ValueError:
                pass

        if not order:
            order = query.filter(Order.order_number == order_identifier).first()

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        return cls.format_order_response(order)

    @classmethod
    def cancel_order(
        cls,
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        order_identifier: str
    ) -> OrderResponse:
        """
        Atomically cancels an order and restores item inventory.
        Uses SELECT ... FOR UPDATE on the Order row to prevent concurrent race conditions
        and guarantee stock is restored strictly once.
        """
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)

        # 1. Lock the order row with SELECT ... FOR UPDATE
        query = db.query(Order).filter(Order.user_id == user_uuid).with_for_update()

        order = None
        if order_identifier.isdigit():
            order = query.filter(Order.id == int(order_identifier)).first()
        if not order:
            try:
                parsed_uuid = uuid.UUID(order_identifier)
                order = query.filter(Order.order_uuid == parsed_uuid).first()
            except ValueError:
                pass
        if not order:
            order = query.filter(Order.order_number == order_identifier).first()

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        # 2. Strict State Transition Checks
        current_order_status = (order.order_status or "").upper()
        current_payment_status = (order.payment_status or "").upper()

        if current_order_status == "CANCELLED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Order is already cancelled."
            )

        if current_order_status in ("SHIPPED", "DELIVERED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot cancel order in '{order.order_status}' status. Goods have already been dispatched."
            )

        if current_order_status not in ("PENDING", "PROCESSING"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid state transition: Cannot cancel order in '{order.order_status}' status."
            )

        # Prevent cancellation of paid orders without verified refund workflow
        if current_payment_status == "PAID":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot cancel paid orders without verified refund workflow."
            )

        if current_payment_status not in ("PENDING", "FAILED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot cancel order with payment status '{order.payment_status}'."
            )

        try:
            # 3. Lock inventory rows in ascending order to prevent deadlocks
            size_ids = [item.product_size_id for item in order.items if item.product_size_id is not None]
            if size_ids:
                sorted_size_ids = sorted(list(set(size_ids)))
                locked_sizes = (
                    db.query(ProductSize)
                    .filter(ProductSize.size_id.in_(sorted_size_ids))
                    .with_for_update()
                    .all()
                )
                size_map = {s.size_id: s for s in locked_sizes}

                # Restore stock
                for item in order.items:
                    if item.product_size_id and item.product_size_id in size_map:
                        size_map[item.product_size_id].stock_quantity += item.quantity

            # Transition status atomically
            order.order_status = "CANCELLED"
            db.commit()
            db.refresh(order)
            return cls.format_order_response(order)

        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to cancel order: {str(e)}"
            )

    @classmethod
    def get_user_addresses(cls, db: Session, user_uuid: Union[uuid.UUID, str]) -> List[AddressResponse]:
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)
        addresses = (
            db.query(ShippingAddress)
            .filter(ShippingAddress.user_id == user_uuid)
            .order_by(ShippingAddress.is_default.desc(), ShippingAddress.created_at.desc())
            .all()
        )
        return [AddressResponse.model_validate(a) for a in addresses]

    @classmethod
    def create_user_address(
        cls,
        db: Session,
        user_uuid: Union[uuid.UUID, str],
        data: AddressCreate
    ) -> AddressResponse:
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)

        if data.is_default:
            db.query(ShippingAddress).filter(ShippingAddress.user_id == user_uuid).update({"is_default": False})

        new_addr = ShippingAddress(
            user_id=user_uuid,
            full_name=data.full_name.strip(),
            address_line1=data.address_line1.strip(),
            address_line2=(data.address_line2 or "").strip() or None,
            city=data.city.strip(),
            state=data.state.strip(),
            postal_code=data.postal_code.strip(),
            country=(data.country or "India").strip(),
            phone=data.phone.strip(),
            is_default=data.is_default,
        )
        db.add(new_addr)
        db.commit()
        db.refresh(new_addr)
        return AddressResponse.model_validate(new_addr)

    @classmethod
    def delete_user_address(cls, db: Session, user_uuid: Union[uuid.UUID, str], address_id: int) -> bool:
        if isinstance(user_uuid, str):
            user_uuid = uuid.UUID(user_uuid)
        addr = (
            db.query(ShippingAddress)
            .filter(ShippingAddress.id == address_id, ShippingAddress.user_id == user_uuid)
            .first()
        )
        if not addr:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")
        db.delete(addr)
        db.commit()
        return True
