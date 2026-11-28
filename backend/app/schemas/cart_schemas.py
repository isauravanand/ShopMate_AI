from typing import List, Optional
from datetime import datetime
import uuid
from pydantic import BaseModel, Field, ConfigDict


class ProductInCart(BaseModel):
    """Product summary included in cart item responses for immediate UI rendering."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    product_name: str
    product_type: Optional[str] = None
    price: float
    sale_price: Optional[float] = None
    blurb: Optional[str] = None
    image_url: Optional[str] = None


class CartItemAdd(BaseModel):
    """Request payload to add a product to the authenticated user's cart."""
    product_id: int = Field(..., description="The primary key ID of the product", json_schema_extra={"example": 5})
    product_size_id: Optional[int] = Field(None, description="The specific product size ID", json_schema_extra={"example": 1})
    size: Optional[str] = Field(None, description="Alternative: size string such as '10' or 'M'", json_schema_extra={"example": "10"})
    quantity: int = Field(default=1, gt=0, description="Quantity to add (must be at least 1)", json_schema_extra={"example": 1})


class CartItemUpdate(BaseModel):
    """Request payload to update the quantity of an existing cart item."""
    quantity: int = Field(..., gt=0, description="New quantity (must be at least 1)", json_schema_extra={"example": 2})


class CartItemResponse(BaseModel):
    """Response representation of an individual item in the cart."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    cart_id: int
    product_id: int
    product_size_id: int
    size: str
    quantity: int
    price: float
    subtotal: float
    product: Optional[ProductInCart] = None


class CartResponse(BaseModel):
    """Complete cart response with items, calculated item totals, and grand total."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: uuid.UUID
    items: List[CartItemResponse] = Field(default_factory=list)
    total_items: int = 0
    subtotal: float = 0.0
    tax: float = 0.0
    total: float = 0.0
    created_at: Optional[datetime] = None


# Backwards compatibility aliases
CartItemBase = CartItemResponse
CartBase = CartResponse
