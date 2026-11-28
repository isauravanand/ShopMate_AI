from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Path, Depends
from sqlalchemy.orm import Session
from app.db import get_db
from app.schemas.product_schemas import ProductBase
from app.models.sqlalchemy import Product
from app.services.product_service import ProductService, Product_Service

product_router = APIRouter()

@product_router.get("/products/search")
def search_products(
    q: Optional[str] = Query(None, description="Keyword search query"),
    category: Optional[str] = Query(None, description="Category filter"),
    brand: Optional[str] = Query(None, description="Brand filter"),
    min_price: Optional[float] = Query(None, ge=0, description="Minimum price filter (INR)"),
    max_price: Optional[float] = Query(None, ge=0, description="Maximum price filter (INR)"),
    in_stock: Optional[bool] = Query(None, description="Filter products in stock"),
    on_sale_only: Optional[bool] = Query(None, description="Filter for products on sale"),
    sort_by: Optional[str] = Query("default", description="Sort order: price_asc, price_desc, newest, popularity"),
    page: int = Query(0, ge=0, description="Page number (0-indexed)"),
    limit: int = Query(10, gt=0, le=50, description="Items per page"),
    db: Session = Depends(get_db)
):
    """Multi-filter database product search with parameterization."""
    return ProductService.search_products(
        db=db,
        query=q,
        category=category,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
        on_sale_only=on_sale_only,
        sort_by=sort_by,
        page=page,
        limit=limit,
    )

@product_router.get("/products")
def read_products(
    page: int = Query(0, ge=0, description="Page number (0-indexed)"),
    limit: int = Query(10, gt=0, le=100, description="Number of items per page"),
    db: Session = Depends(get_db)
):
    # Retrieve paginated products list
    return Product_Service.get_products(db, page, limit)

@product_router.get("/products/{product_slug}", response_model=ProductBase)
def read_product(product_slug: str, db: Session = Depends(get_db)):
    return Product_Service.get_product(db, product_slug)

@product_router.post("/product/{product_slug}/review")
def post_review_product(product_slug: str):
    # Review submission placeholder (not yet implemented)
    return {"message": "Review feature not yet implemented", "product_slug": product_slug}
