"""
Payment router — Razorpay integration endpoints.

Endpoints:
  POST /payments/create-order   → Create Razorpay payment order for a ShopMate order
  POST /payments/verify         → Verify payment signature and update statuses
  GET  /payments/{payment_uuid} → Get payment attempt status
  POST /payments/webhook        → Receive Razorpay webhook events (no auth; raw body)

Security:
- All endpoints except /webhook require JWT authentication.
- /webhook uses HMAC-SHA256 signature verification with RAZORPAY_WEBHOOK_SECRET.
- razorpay_signature and secrets are never returned in API responses.
"""
import logging

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.services.user_service import UserServices
from app.services import payment_service
from app.schemas.payment_schemas import (
    PaymentCreateRequest,
    PaymentCreateResponse,
    PaymentVerifyRequest,
    PaymentVerifyResponse,
    PaymentStatusResponse,
)

logger = logging.getLogger(__name__)

payment_router = APIRouter(prefix="/payments", tags=["Payments"])


@payment_router.post(
    "/create-order",
    response_model=PaymentCreateResponse,
    summary="Create a Razorpay payment order for a ShopMate order",
)
async def create_payment_order(
    request_body: PaymentCreateRequest,
    db: Session = Depends(get_db),
    current_user=Depends(UserServices.get_current_user),
):
    """
    Creates a Razorpay order and a PaymentAttempt record.
    Returns the data needed to initialize the Razorpay checkout modal on the frontend.
    Amount is always taken from the server-side Order.final_total.
    """
    return payment_service.create_payment_order(
        db=db,
        user_uuid=str(current_user.uuid),
        order_id=request_body.order_id,
    )


@payment_router.post(
    "/verify",
    response_model=PaymentVerifyResponse,
    summary="Verify Razorpay payment signature",
)
async def verify_payment(
    request_body: PaymentVerifyRequest,
    db: Session = Depends(get_db),
    current_user=Depends(UserServices.get_current_user),
):
    """
    Accepts Razorpay payment credentials from the frontend modal callback,
    verifies the HMAC-SHA256 signature server-side, cross-checks the amount
    against the Order record, and updates payment/order statuses.

    Never trusts the frontend payment amount.
    """
    return payment_service.verify_payment(
        db=db,
        user_uuid=str(current_user.uuid),
        razorpay_order_id=request_body.razorpay_order_id,
        razorpay_payment_id=request_body.razorpay_payment_id,
        razorpay_signature=request_body.razorpay_signature,
    )


@payment_router.get(
    "/{payment_uuid}",
    response_model=PaymentStatusResponse,
    summary="Get payment attempt status",
)
async def get_payment_status(
    payment_uuid: str,
    db: Session = Depends(get_db),
    current_user=Depends(UserServices.get_current_user),
):
    """Returns the status of a PaymentAttempt owned by the authenticated user."""
    return payment_service.get_payment_status(
        db=db,
        user_uuid=str(current_user.uuid),
        payment_uuid=payment_uuid,
    )


@payment_router.post(
    "/webhook",
    summary="Razorpay webhook receiver",
    status_code=status.HTTP_200_OK,
)
async def razorpay_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Receives Razorpay webhook events.
    - No JWT authentication (Razorpay calls this, not a user).
    - Verifies HMAC-SHA256 using RAZORPAY_WEBHOOK_SECRET.
    - Idempotent: duplicate events are safely ignored.
    - Raw request body is used for signature verification (never parsed JSON).
    """
    raw_body: bytes = await request.body()
    signature: str = request.headers.get("X-Razorpay-Signature", "")
    event_id: str = request.headers.get("X-Razorpay-Event-Id", "")

    result = payment_service.process_webhook(
        db=db,
        raw_body=raw_body,
        razorpay_signature=signature,
        request_event_id=event_id,
    )
    return result
