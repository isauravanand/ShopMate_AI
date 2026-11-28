"""API endpoints for Product-Specific AI Assistant and Intelligent Product Comparison."""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.sqlalchemy.user import User
from app.services.user_service import UserServices
from app.schemas.product_assistant_schemas import (
    ProductChatMessageRequest,
    ProductChatMessageResponse,
    ProductComparisonRequest,
    ProductComparisonResponse,
    ProductSummaryInfo,
)
from app.services.product_assistant_service import ProductAssistantService
from app.ai.rate_limiter import enforce_chat_rate_limit

logger = logging.getLogger("shopmate.ai.product_router")

product_assistant_router = APIRouter(tags=["Product AI Assistant & Comparison"])


@product_assistant_router.post(
    "/ai/products/{product_id}/chat",
    response_model=ProductChatMessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask a product-specific question to the AI shopping assistant",
)
async def chat_about_product(
    product_id: int = Path(..., ge=1, description="Database ID of the product"),
    request: ProductChatMessageRequest = ...,
    db: Session = Depends(get_db),
    current_user: User = Depends(UserServices.get_current_user),
):
    """Consult the AI assistant regarding a specific catalog product.
    
    Product details and inventory are verified from PostgreSQL and combined with Qdrant knowledge retrieval.
    """
    enforce_chat_rate_limit(str(current_user.uuid))
    return await ProductAssistantService.chat_about_product(
        db=db,
        current_user=current_user,
        product_id=product_id,
        request=request,
    )


@product_assistant_router.post(
    "/ai/products/compare",
    response_model=ProductComparisonResponse,
    status_code=status.HTTP_200_OK,
    summary="Intelligently compare 2 or 3 products with AI trade-off analysis",
)
async def compare_products(
    request: ProductComparisonRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(UserServices.get_current_user),
):
    """Compare 2 or 3 products across specifications, price, value, and target use cases.
    
    All candidate products must exist in PostgreSQL. Missing specifications are clearly flagged as 'Not available'.
    """
    enforce_chat_rate_limit(str(current_user.uuid))
    return await ProductAssistantService.compare_products(
        db=db,
        current_user=current_user,
        request=request,
    )


@product_assistant_router.get(
    "/ai/products/{product_id}/specs",
    response_model=ProductSummaryInfo,
    status_code=status.HTTP_200_OK,
    summary="Get verified product snapshot and specifications",
)
def get_product_specs_summary(
    product_id: int = Path(..., ge=1, description="Database ID of the product"),
    db: Session = Depends(get_db),
):
    """Public read-only verified snapshot of product specifications and stock."""
    product = ProductAssistantService.get_product_or_404(db, product_id)
    return ProductAssistantService.build_product_summary(product)

