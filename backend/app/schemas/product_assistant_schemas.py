import uuid
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class ProductChatMessageRequest(BaseModel):
    """Payload for asking a product-specific question to the AI shopping assistant."""
    question: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Customer inquiry about this specific product",
    )
    conversation_id: Optional[uuid.UUID] = Field(
        None,
        description="Optional conversation UUID to continue context, or null for a new thread",
    )


class ProductSummaryInfo(BaseModel):
    """Authoritative product snapshot verified from PostgreSQL."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    category: Optional[str] = None
    price: float
    sale_price: Optional[float] = None
    image_url: Optional[str] = None
    in_stock: bool
    total_stock: int
    available_variants: List[str] = []
    blurb: Optional[str] = None
    specifications: Optional[Dict[str, Any]] = None


class ProductChatMessageResponse(BaseModel):
    """Response returned after processing a product-specific question."""
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    role: str = "assistant"
    content: str
    created_at: datetime
    product: ProductSummaryInfo
    metadata: Optional[Dict[str, Any]] = None


class ProductComparisonRequest(BaseModel):
    """Payload requesting an AI-powered comparison of 2 or 3 products."""
    product_ids: List[int] = Field(
        ...,
        min_length=2,
        max_length=3,
        description="List of exactly 2 or 3 distinct product IDs to compare",
    )
    question: Optional[str] = Field(
        None,
        max_length=1000,
        description="Optional specific customer comparison question (e.g. 'Which is better for programming?')",
    )
    conversation_id: Optional[uuid.UUID] = Field(
        None,
        description="Optional conversation UUID to persist comparison history",
    )


class AttributeComparisonRow(BaseModel):
    """Single attribute comparison across all evaluated products."""
    attribute: str
    values: Dict[str, str] = Field(
        ...,
        description="Mapping from product ID (as string) to its attribute value or 'Not available'",
    )


class ProductComparisonResponse(BaseModel):
    """Predictable response schema for intelligent product comparison."""
    conversation_id: uuid.UUID
    products: List[ProductSummaryInfo]
    attribute_comparison: List[AttributeComparisonRow]
    advantages: Dict[str, List[str]] = Field(
        ...,
        description="Key advantages / strengths for each product ID",
    )
    disadvantages: Dict[str, List[str]] = Field(
        ...,
        description="Key limitations / trade-offs for each product ID",
    )
    missing_specifications: Dict[str, List[str]] = Field(
        default_factory=dict,
        description="Specifications not available in the database catalog per product ID",
    )
    price_comparison: Dict[str, Any] = Field(
        ...,
        description="Price comparison details, savings, and cheapest product identifier",
    )
    best_value_recommendation: Dict[str, Any] = Field(
        ...,
        description="Product offering the best value for money and the reasoning",
    )
    best_use_case_recommendation: Dict[str, Any] = Field(
        ...,
        description="Recommended product per target use-case scenario",
    )
    verdict_explanation: str = Field(
        ...,
        description="Detailed, balanced AI verdict explaining trade-offs",
    )
    limitations_note: Optional[str] = Field(
        None,
        description="Note regarding available data boundaries and confidence",
    )

