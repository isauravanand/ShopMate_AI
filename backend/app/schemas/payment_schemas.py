"""
Pydantic v2 schemas for the Razorpay payment integration.

Security notes:
- razorpay_signature and KEY_SECRET are NEVER returned in API responses.
- Amounts are always read from the server-side Order record, never from frontend input.
"""
import uuid
from decimal import Decimal
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_validator, Field


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class PaymentCreateRequest(BaseModel):
    """
    Request to create a Razorpay payment order for an existing ShopMate order.
    order_id accepts the integer pk or the order_uuid or the order_number string.
    """
    order_id: str = Field(..., description="ShopMate order ID (integer pk, UUID, or order_number).")


class PaymentVerifyRequest(BaseModel):
    """
    Payload sent by the frontend after the Razorpay checkout modal succeeds.
    The backend re-verifies the HMAC-SHA256 signature — never trusts the frontend claim.
    """
    razorpay_order_id: str = Field(..., min_length=1, max_length=64)
    razorpay_payment_id: str = Field(..., min_length=1, max_length=64)
    razorpay_signature: str = Field(..., min_length=1, max_length=256)


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class PaymentCreateResponse(BaseModel):
    """
    Returned to the frontend to initialize the Razorpay checkout modal.
    Contains the publishable key (key_id) only — never the secret.
    """
    key_id: str
    razorpay_order_id: str
    # Amount in smallest currency unit (paise for INR = rupees × 100)
    amount_in_paise: int
    currency: str
    order_number: str
    payment_uuid: str


class PaymentVerifyResponse(BaseModel):
    """Returned after server-side payment signature verification."""
    verified: bool
    payment_status: str
    order_status: str
    payment_uuid: str
    message: str


class PaymentStatusResponse(BaseModel):
    """Public payment status — does not expose signature or secret fields."""
    payment_uuid: str
    status: str
    order_id: int
    order_number: str
    amount: Decimal
    currency: str
    provider: str
    failure_reason: Optional[str] = None
    created_at: datetime
    verified_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
