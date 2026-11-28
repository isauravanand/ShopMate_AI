from typing import List, Dict, Optional, Any
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func
from app.models.sqlalchemy import Product, ProductSize, Category
from app.schemas.product_schemas import ProductBase, ProductResponse, CategoryResponse, ProductSizeResponse
from fastapi import HTTPException
from fastapi_pagination import Page, paginate
import os
from colorama import Fore

def map_product_to_response(db_product: Product) -> ProductResponse:
    categories = [
        CategoryResponse(name=category.name, id=category.id)
        for category in (db_product.categories or [])
    ]
    sizes = [
        ProductSizeResponse(size=size.size, stock_quantity=size.stock_quantity, size_id=size.size_id)
        for size in (db_product.sizes or [])
    ]
    return ProductResponse(
        id=db_product.id,
        slug=db_product.slug,
        product_type=db_product.product_type,
        product_name=db_product.product_name,
        price=db_product.price,
        blurb=db_product.blurb,
        description=db_product.description,
        image_url=db_product.image_url,
        categories=categories,
        sizes=sizes,
        sale_price=db_product.sale_price,
        created_at=getattr(db_product, 'created_at', None),
        specifications=getattr(db_product, 'specifications', None)
    )

class Product_Service():
    
    # Create a new product
    @staticmethod
    def create_product(db: Session, product: ProductBase) -> Dict:
        product_data = product.model_dump() if hasattr(product, "model_dump") else product.dict()
        db_product = Product(**product_data)
        db.add(db_product)
        db.commit()
        db.refresh(db_product)
        response = map_product_to_response(db_product)
        return response.model_dump() if hasattr(response, "model_dump") else response.dict()

    # Get a list of all products with pagination
    @staticmethod
    def get_products(db: Session, page: int = 0, limit: int = 10) -> List[Product]:
        if page < 0:
            raise HTTPException(status_code=400, detail="Page index cannot be negative")
        if limit <= 0:
            raise HTTPException(status_code=400, detail="Limit must be a positive integer")
        try:
            products = db.query(Product).offset(page * limit).limit(limit).all()
            return products
        except HTTPException:
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(status_code=500, detail="Error fetching products")

    # Get a single product by slug
    @staticmethod
    def get_product(db: Session, product_slug: str):
        try:
            product = db.query(Product).filter(Product.slug == product_slug).first()
            if not product:
                raise HTTPException(status_code=404, detail="Product not found")
            return product
        except HTTPException:
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(status_code=500, detail="Error retrieving product")

    # Update a product
    @staticmethod
    def update_product(db: Session, product_slug: str, product: ProductBase) -> Dict:
        db_product = db.query(Product).filter(Product.slug == product_slug).first()
        if db_product:
            update_data = (
                product.model_dump(exclude_unset=True)
                if hasattr(product, "model_dump")
                else product.dict(exclude_unset=True)
                if hasattr(product, "dict")
                else dict(product)
            )
            for key, value in update_data.items():
                setattr(db_product, key, value)
            db.commit()
            db.refresh(db_product)
            response = map_product_to_response(db_product)
            return response.model_dump() if hasattr(response, "model_dump") else response.dict()
        return {}

    # Delete a product
    @staticmethod
    def delete_product(db: Session, product_slug: str) -> bool:
        db_product = db.query(Product).filter(Product.slug == product_slug).first()
        if db_product:
            db.delete(db_product)
            db.commit()
            return True
        return False

    # Advanced multi-filter database product search
    @staticmethod
    def search_products(
        db: Session,
        query: Optional[str] = None,
        category: Optional[str] = None,
        brand: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        in_stock: Optional[bool] = None,
        on_sale_only: Optional[bool] = None,
        sort_by: Optional[str] = "default",
        page: int = 0,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """Search products with keyword, category, brand, budget, stock, sorting, and pagination.

        Uses parameterized SQLAlchemy ORM expressions to prevent SQL injection and guarantee data integrity.
        """
        if min_price is not None and min_price < 0:
            raise HTTPException(status_code=400, detail="Minimum price cannot be negative")
        if max_price is not None and max_price < 0:
            raise HTTPException(status_code=400, detail="Maximum price cannot be negative")
        if min_price is not None and max_price is not None and min_price > max_price:
            raise HTTPException(
                status_code=400,
                detail=f"Minimum price ({min_price}) cannot exceed maximum price ({max_price})",
            )
        if page < 0:
            raise HTTPException(status_code=400, detail="Page index cannot be negative")
        if limit <= 0:
            raise HTTPException(status_code=400, detail="Limit must be a positive integer")

        safe_limit = max(1, min(limit, 50))
        safe_offset = page * safe_limit

        filters = []
        effective_price = func.coalesce(Product.sale_price, Product.price)

        # 1. Keyword search across name, blurb, description, and type
        if query and query.strip():
            clean_q = query.strip()
            words = [w.strip() for w in clean_q.split() if w.strip()]
            if len(words) > 1:
                word_filters = [
                    or_(
                        Product.product_name.ilike(f"%{w}%"),
                        Product.blurb.ilike(f"%{w}%"),
                        Product.description.ilike(f"%{w}%"),
                        Product.product_type.ilike(f"%{w}%"),
                    )
                    for w in words
                ]
                filters.append(
                    or_(
                        Product.product_name.ilike(f"%{clean_q}%"),
                        and_(*word_filters),
                    )
                )
            else:
                q_pattern = f"%{clean_q}%"
                filters.append(
                    or_(
                        Product.product_name.ilike(q_pattern),
                        Product.blurb.ilike(q_pattern),
                        Product.description.ilike(q_pattern),
                        Product.product_type.ilike(q_pattern),
                    )
                )

        # 2. Category filter
        if category and category.strip():
            cat_term = f"%{category.strip()}%"
            filters.append(
                or_(
                    Product.product_type.ilike(cat_term),
                    Product.categories.any(Category.name.ilike(cat_term)),
                )
            )

        # 3. Brand filter
        if brand and brand.strip():
            brand_term = f"%{brand.strip()}%"
            filters.append(
                or_(
                    Product.product_name.ilike(brand_term),
                    Product.blurb.ilike(brand_term),
                    Product.description.ilike(brand_term),
                )
            )

        # 4. Price range filters
        if min_price is not None:
            filters.append(effective_price >= min_price)
        if max_price is not None:
            filters.append(effective_price <= max_price)

        # 5. On-sale filter
        if on_sale_only:
            filters.append(and_(Product.sale_price.isnot(None), Product.sale_price < Product.price))

        # 6. In-stock filter
        if in_stock is True:
            filters.append(Product.sizes.any(ProductSize.stock_quantity > 0))
        elif in_stock is False:
            filters.append(~Product.sizes.any(ProductSize.stock_quantity > 0))

        db_query = db.query(Product)
        if filters:
            db_query = db_query.filter(and_(*filters))

        # 7. Sorting
        sort_clean = (sort_by or "default").lower().strip()
        if sort_clean in ("price_asc", "price_low_high", "price_low"):
            db_query = db_query.order_by(effective_price.asc(), Product.id.asc())
        elif sort_clean in ("price_desc", "price_high_low", "price_high"):
            db_query = db_query.order_by(effective_price.desc(), Product.id.asc())
        elif sort_clean == "newest":
            db_query = db_query.order_by(Product.id.desc())
        elif sort_clean == "popularity":
            db_query = db_query.order_by(Product.id.asc())
        else:
            db_query = db_query.order_by(Product.id.asc())

        total = db_query.count()
        items = db_query.offset(safe_offset).limit(safe_limit).all()

        return {
            "total": total,
            "page": page,
            "limit": safe_limit,
            "items": items,
            "products": [map_product_to_response(p) for p in items],
        }


# Backwards compatibility and standard naming alias
ProductService = Product_Service

