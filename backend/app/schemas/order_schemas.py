from decimal import Decimal
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid
from pydantic import BaseModel, Field, ConfigDict, field_validator


class AddressBase(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100, description="Recipient full name")
    address_line1: str = Field(..., min_length=5, max_length=255, description="Primary address line")
    address_line2: Optional[str] = Field(None, max_length=255, description="Apartment, suite, unit, etc.")
    city: str = Field(..., min_length=2, max_length=100, description="City")
    state: str = Field(..., min_length=2, max_length=100, description="State / Province")
    postal_code: str = Field(..., min_length=3, max_length=20, description="Postal code / PIN code")
    country: str = Field(default="India", max_length=100, description="Country")
    phone: str = Field(..., min_length=7, max_length=20, description="Contact phone number")


class AddressCreate(AddressBase):
    save_address: bool = Field(default=True, description="Save to user's address book for future checkouts")
    is_default: bool = Field(default=False, description="Set as default address")


class AddressResponse(AddressBase):
    id: int
    user_id: uuid.UUID
    is_default: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CheckoutPreviewItem(BaseModel):
    product_id: int
    product_size_id: Optional[int] = None
    product_name: str
    image_url: Optional[str] = None
    size: str = ""
    quantity: int
    current_unit_price: Decimal
    cart_unit_price: Decimal
    line_total: Decimal
    available_stock: int
    is_available: bool
    price_changed: bool


class CheckoutPreviewResponse(BaseModel):
    items: List[CheckoutPreviewItem]
    total_items: int
    subtotal: Decimal
    discount_amount: Decimal
    shipping_charge: Decimal
    tax_amount: Decimal
    final_total: Decimal
    free_shipping_threshold: Decimal = Decimal('999.00')
    amount_to_free_shipping: Decimal = Decimal('0.00')
    has_price_changes: bool
    has_inventory_issues: bool
    warnings: List[str] = []


class OrderCreateRequest(BaseModel):
    shipping_address_id: Optional[int] = Field(None, description="ID of saved shipping address")
    shipping_address: Optional[AddressCreate] = Field(None, description="New shipping address details")
    idempotency_key: Optional[str] = Field(None, max_length=64, description="Unique client key to prevent duplicate orders")


class OrderItemResponse(BaseModel):
    id: int
    product_id: Optional[int] = None
    product_size_id: Optional[int] = None
    product_name: str
    product_image: Optional[str] = None
    selected_size: Optional[str] = None
    quantity: int
    unit_price: Decimal
    line_total: Decimal

    model_config = ConfigDict(from_attributes=True)


class OrderResponse(BaseModel):
    id: int
    order_uuid: uuid.UUID
    order_number: str
    user_id: uuid.UUID
    subtotal: Decimal
    discount_amount: Decimal
    shipping_charge: Decimal
    tax_amount: Decimal
    final_total: Decimal
    shipping_address_snapshot: Dict[str, Any]
    shipping_address_id: Optional[int] = None
    order_status: str
    payment_status: str
    idempotency_key: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemResponse]

    model_config = ConfigDict(from_attributes=True)


class OrderListResponse(BaseModel):
    items: List[OrderResponse]
    total: int
    page: int
    size: int
    pages: int
