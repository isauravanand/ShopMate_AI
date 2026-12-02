"""
PaymentService — Production-Hardened Razorpay Integration for ShopMate AI.

Security & Reliability Principles:
- Financial Precision: Amounts are calculated from server-authoritative Order.final_total
  using Decimal-safe conversion to paise. Client-supplied amounts are never trusted.
- Constant-Time HMAC: HMAC-SHA256 signatures are validated with hmac.compare_digest.
- Immutable on Invalid Signature: Unauthenticated/invalid signature requests NEVER mutate
  database state, never mark attempts FAILED, and never overwrite payment IDs.
- Server Verification: Payments fetched from the Razorpay API are validated for ID,
  Razorpay order ID, amount, currency, and capture status.
- Authorized vs Captured: Authorized but uncaptured payments are never marked PAID.
- Concurrency & Row Locking: Orders and payment attempts use SELECT ... FOR UPDATE
  to strictly serialize concurrent creations, verifications, and cancellations.
- Webhook Hardening: Verified with RAZORPAY_WEBHOOK_SECRET on raw request bytes;
  deduplicated idempotently using unique event_id constraint.
- Race Reconciliation: Payments captured after an order was cancelled enter REFUND_REQUIRED,
  preserving inventory and avoiding reactivation of cancelled orders.
"""

import hashlib
import hmac
import json
import logging
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from typing import Optional

import razorpay
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.config import (
    RAZORPAY_KEY_ID,
    RAZORPAY_KEY_SECRET,
    RAZORPAY_WEBHOOK_SECRET,
    RAZORPAY_CURRENCY,
)
from app.models.sqlalchemy.order import Order
from app.models.sqlalchemy.payment import PaymentAttempt, PaymentWebhookEvent
from app.schemas.payment_schemas import (
    PaymentCreateResponse,
    PaymentVerifyResponse,
    PaymentStatusResponse,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_TERMINAL_PAID_STATUSES = {"PAID", "REFUND_REQUIRED"}
_NON_PAYABLE_ORDER_STATUSES = {"CANCELLED"}


def _get_razorpay_client() -> razorpay.Client:
    """Return a configured Razorpay API client."""
    if not RAZORPAY_KEY_ID or not RAZORPAY_KEY_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Payment gateway is not configured. Contact support.",
        )
    return razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))


def _to_paise(amount: Decimal) -> int:
    """Convert INR Decimal amount to integer paise (1 INR = 100 paise) safely."""
    decimal_amt = Decimal(str(amount))
    paise = (decimal_amt * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(paise)


def _fetch_order(db: Session, order_id: str, user_uuid: str) -> Order:
    """
    Resolve order_id (int pk / UUID / order_number) and verify user ownership.
    Acquires a row-level lock (SELECT ... FOR UPDATE) to serialize concurrent requests.
    """
    from sqlalchemy import select

    # Try integer PK first
    try:
        pk = int(order_id)
        order = db.execute(
            select(Order)
            .where(Order.user_id == user_uuid, Order.id == pk)
            .with_for_update()
        ).scalar_one_or_none()
        if order:
            return order
    except ValueError:
        pass

    # Try order_number
    order = db.execute(
        select(Order)
        .where(Order.user_id == user_uuid, Order.order_number == order_id)
        .with_for_update()
    ).scalar_one_or_none()
    if order:
        return order

    # Try UUID
    try:
        import uuid as _uuid
        parsed_uuid = str(_uuid.UUID(order_id))
        order = db.execute(
            select(Order)
            .where(Order.user_id == user_uuid, Order.order_uuid == parsed_uuid)
            .with_for_update()
        ).scalar_one_or_none()
        if order:
            return order
    except ValueError:
        pass

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Order not found or does not belong to this account.",
    )


# ---------------------------------------------------------------------------
# Public Service Functions
# ---------------------------------------------------------------------------

def create_payment_order(
    db: Session,
    user_uuid: str,
    order_id: str,
) -> PaymentCreateResponse:
    """
    Create a Razorpay payment order for a ShopMate order.

    - Verifies order ownership and blocks CANCELLED and already-PAID orders.
    - Locks the order row with SELECT ... FOR UPDATE to eliminate concurrency races.
    - If an active PENDING PaymentAttempt already exists, returns it without creating
      a duplicate gateway order (idempotent within the active session).
    - If retrying after a previous FAILED attempt, creates a new attempt while
      preserving historical attempts.
    """
    if not order_id or not str(order_id).strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Valid order_id is required.",
        )

    order = _fetch_order(db, str(order_id).strip(), user_uuid)

    if order.order_status in _NON_PAYABLE_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order is {order.order_status} and cannot accept payment.",
        )
    if order.payment_status in _TERMINAL_PAID_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order payment status is already {order.payment_status}.",
        )

    # Check for existing PENDING attempt for this order
    existing = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.order_id == order.id,
            PaymentAttempt.provider == "razorpay",
            PaymentAttempt.status == "PENDING",
        )
        .order_by(PaymentAttempt.created_at.desc())
        .with_for_update()
        .first()
    )
    if existing:
        logger.info(
            "Returning existing PENDING PaymentAttempt %s for order %s",
            existing.payment_uuid,
            order.order_number,
        )
        return PaymentCreateResponse(
            key_id=RAZORPAY_KEY_ID,
            razorpay_order_id=existing.razorpay_order_id,
            amount_in_paise=_to_paise(existing.amount),
            currency=existing.currency,
            order_number=order.order_number,
            payment_uuid=str(existing.payment_uuid),
        )

    # Create new Razorpay order
    client = _get_razorpay_client()
    amount_paise = _to_paise(order.final_total)
    try:
        rzp_order = client.order.create(
            {
                "amount": amount_paise,
                "currency": RAZORPAY_CURRENCY,
                "receipt": order.order_number,
                "payment_capture": 1,
            }
        )
    except Exception as exc:
        logger.exception("Razorpay order creation failed for order %s", order.order_number)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Payment gateway error. Please try again later.",
        ) from exc

    attempt = PaymentAttempt(
        order_id=order.id,
        razorpay_order_id=rzp_order["id"],
        amount=order.final_total,
        currency=RAZORPAY_CURRENCY,
        status="PENDING",
        provider="razorpay",
    )
    db.add(attempt)
    try:
        db.commit()
        db.refresh(attempt)
    except IntegrityError:
        db.rollback()
        # Concurrently created attempt with same gateway order
        existing_attempt = (
            db.query(PaymentAttempt)
            .filter(
                PaymentAttempt.provider == "razorpay",
                PaymentAttempt.razorpay_order_id == rzp_order["id"],
            )
            .first()
        )
        if existing_attempt:
            return PaymentCreateResponse(
                key_id=RAZORPAY_KEY_ID,
                razorpay_order_id=existing_attempt.razorpay_order_id,
                amount_in_paise=_to_paise(existing_attempt.amount),
                currency=existing_attempt.currency,
                order_number=order.order_number,
                payment_uuid=str(existing_attempt.payment_uuid),
            )
        raise

    logger.info(
        "Created PaymentAttempt %s / Razorpay order %s for ShopMate order %s",
        attempt.payment_uuid,
        rzp_order["id"],
        order.order_number,
    )

    return PaymentCreateResponse(
        key_id=RAZORPAY_KEY_ID,
        razorpay_order_id=rzp_order["id"],
        amount_in_paise=amount_paise,
        currency=RAZORPAY_CURRENCY,
        order_number=order.order_number,
        payment_uuid=str(attempt.payment_uuid),
    )


def verify_payment(
    db: Session,
    user_uuid: str,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> PaymentVerifyResponse:
    """
    Verify Razorpay payment signature and update Order/PaymentAttempt statuses.

    Security & Reliability Rules:
    1. HMAC-SHA256 signature is verified BEFORE database lookups.
    2. Invalid signature returns 400 Bad Request WITHOUT mutating any DB records
       (never marks legitimate attempt FAILED, never overwrites payment ID).
    3. Order and PaymentAttempt are locked with SELECT ... FOR UPDATE.
    4. Fetches payment from Razorpay API and validates payment ID, Razorpay order ID,
       amount in paise, currency, and status.
    5. Authorized but uncaptured payments are NOT reported as PAID.
    6. Payments captured on already-cancelled orders transition to REFUND_REQUIRED.
    7. Already-paid orders return idempotent success without duplicate processing.
    """
    if not RAZORPAY_KEY_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Payment gateway is not configured.",
        )

    # 1. Format and length validation
    rzp_order_id = str(razorpay_order_id or "").strip()
    rzp_payment_id = str(razorpay_payment_id or "").strip()
    rzp_sig = str(razorpay_signature or "").strip()

    if not rzp_order_id or len(rzp_order_id) > 64:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid razorpay_order_id.",
        )
    if not rzp_payment_id or len(rzp_payment_id) > 64:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid razorpay_payment_id.",
        )
    if not rzp_sig or len(rzp_sig) > 256:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid razorpay_signature.",
        )

    # 2. HMAC-SHA256 signature verification (Constant-time comparison)
    # CRITICAL: Invalid signature MUST NOT touch the database or mutate payment attempt!
    expected_message = f"{rzp_order_id}|{rzp_payment_id}".encode("utf-8")
    expected_digest = hmac.new(
        RAZORPAY_KEY_SECRET.encode("utf-8"),
        expected_message,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_digest, rzp_sig):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment signature verification failed.",
        )

    # 3. Locate and lock PaymentAttempt
    attempt = (
        db.query(PaymentAttempt)
        .filter(
            PaymentAttempt.razorpay_order_id == rzp_order_id,
            PaymentAttempt.provider == "razorpay",
        )
        .with_for_update()
        .first()
    )
    if not attempt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment attempt not found for this gateway order.",
        )

    # 4. Locate and lock Order with ownership check
    order = (
        db.query(Order)
        .filter(Order.id == attempt.order_id, Order.user_id == user_uuid)
        .with_for_update()
        .first()
    )
    if not order:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Payment attempt does not belong to this account.",
        )

    # 5. Idempotency: already verified
    if attempt.status in _TERMINAL_PAID_STATUSES:
        return PaymentVerifyResponse(
            verified=True,
            payment_status=attempt.status,
            order_status=order.order_status,
            payment_uuid=str(attempt.payment_uuid),
            message="Payment was already verified.",
        )

    # 6. Server-side payment entity cross-check via Razorpay API
    client = _get_razorpay_client()
    try:
        rzp_payment = client.payment.fetch(rzp_payment_id)
    except Exception as exc:
        logger.exception("Failed to fetch payment %s from Razorpay API", rzp_payment_id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to verify payment with gateway. Try again.",
        ) from exc

    # Validate payment entity fields
    if str(rzp_payment.get("id")) != rzp_payment_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment ID mismatch between request and gateway record.",
        )
    if str(rzp_payment.get("order_id")) != rzp_order_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Gateway order ID mismatch between request and payment record.",
        )

    expected_paise = _to_paise(order.final_total)
    if rzp_payment.get("amount") != expected_paise:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment amount does not match order total.",
        )

    if str(rzp_payment.get("currency", "")).upper() != RAZORPAY_CURRENCY.upper():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment currency does not match order currency.",
        )

    # 7. Explicit status and capture verification
    rzp_status = str(rzp_payment.get("status", "")).lower()
    now = datetime.now(timezone.utc)
    attempt.razorpay_payment_id = rzp_payment_id
    attempt.razorpay_signature = rzp_sig

    if rzp_status == "captured":
        attempt.verified_at = now
        attempt.updated_at = now

        if order.order_status == "CANCELLED":
            attempt.status = "REFUND_REQUIRED"
            order.payment_status = "REFUND_REQUIRED"
            order.updated_at = now
            db.commit()
            logger.warning(
                "Payment %s captured for cancelled order %s — marked REFUND_REQUIRED",
                rzp_payment_id,
                order.order_number,
            )
            return PaymentVerifyResponse(
                verified=True,
                payment_status="REFUND_REQUIRED",
                order_status=order.order_status,
                payment_uuid=str(attempt.payment_uuid),
                message="Payment captured but order was cancelled. A refund will be initiated.",
            )
        else:
            attempt.status = "PAID"
            order.payment_status = "PAID"
            order.updated_at = now
            db.commit()
            return PaymentVerifyResponse(
                verified=True,
                payment_status="PAID",
                order_status=order.order_status,
                payment_uuid=str(attempt.payment_uuid),
                message="Payment verified successfully.",
            )

    elif rzp_status == "authorized":
        # Authorized but uncaptured: MUST NOT be reported as PAID
        attempt.status = "AUTHORIZED"
        attempt.updated_at = now
        db.commit()
        logger.info(
            "Payment %s is authorized but uncaptured for order %s",
            rzp_payment_id,
            order.order_number,
        )
        return PaymentVerifyResponse(
            verified=False,
            payment_status="AUTHORIZED",
            order_status=order.order_status,
            payment_uuid=str(attempt.payment_uuid),
            message="Payment is authorized but not yet captured. Capture is required to mark order as paid.",
        )

    elif rzp_status == "failed":
        attempt.status = "FAILED"
        attempt.failure_reason = str(rzp_payment.get("error_description") or "Payment failed at gateway.")
        attempt.updated_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payment failed at gateway: {attempt.failure_reason}",
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payment status is '{rzp_status}' and has not been captured.",
        )


def get_payment_status(
    db: Session,
    user_uuid: str,
    payment_uuid: str,
) -> PaymentStatusResponse:
    """Return status of a single PaymentAttempt owned by the authenticated user."""
    attempt = (
        db.query(PaymentAttempt)
        .filter(PaymentAttempt.payment_uuid == payment_uuid)
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")

    order = db.query(Order).filter(Order.id == attempt.order_id, Order.user_id == user_uuid).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    return PaymentStatusResponse(
        payment_uuid=str(attempt.payment_uuid),
        status=attempt.status,
        order_id=order.id,
        order_number=order.order_number,
        amount=attempt.amount,
        currency=attempt.currency,
        provider=attempt.provider,
        failure_reason=attempt.failure_reason,
        created_at=attempt.created_at,
        verified_at=attempt.verified_at,
    )


def process_webhook(
    db: Session,
    raw_body: bytes,
    razorpay_signature: str,
    request_event_id: Optional[str] = None,
) -> dict:
    """
    Validate and idempotently process an incoming Razorpay webhook event.

    Security & Idempotency Rules:
    1. Signature is verified using RAZORPAY_WEBHOOK_SECRET against exact raw body bytes.
    2. Invalid signature causes NO database mutation.
    3. Event identifier is resolved from header or payload root and validated.
    4. Row-level lock and DB unique constraint prevent concurrent double-execution.
    5. Amount and currency are cross-checked before state transition.
    6. Terminal PAID/REFUND_REQUIRED states are never downgraded by late events.
    7. payment.authorized does NOT mark order PAID.
    8. Failed events do not cancel the ShopMate order.
    9. webhook_event is marked processed ONLY after database changes succeed.
    """
    if not RAZORPAY_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook gateway secret is not configured.",
        )
    if not razorpay_signature or not razorpay_signature.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing webhook signature header.",
        )

    # 1. Constant-time signature comparison on unmodified raw bytes
    expected_digest = hmac.new(
        RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_digest, razorpay_signature.strip()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook signature verification failed.",
        )

    # 2. JSON parsing
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON webhook payload.",
        ) from exc

    # 3. Resolve and validate event_id
    event_id = str(
        request_event_id
        or payload.get("id")
        or payload.get("event_id")
        or ""
    ).strip()

    if not event_id or len(event_id) > 128:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or missing webhook event identifier.",
        )

    event_type: str = str(payload.get("event", "unknown")).strip()

    # 4. Idempotency & Concurrent Delivery Protection
    try:
        existing_event = (
            db.query(PaymentWebhookEvent)
            .filter(PaymentWebhookEvent.event_id == event_id)
            .with_for_update()
            .first()
        )
        if existing_event and existing_event.processed:
            logger.info("Webhook event %s already processed — skipping.", event_id)
            return {"status": "already_processed"}

        if not existing_event:
            webhook_event = PaymentWebhookEvent(
                event_id=event_id,
                event_type=event_type,
                provider="razorpay",
                payload=payload,
                processed=False,
            )
            db.add(webhook_event)
            db.flush()
        else:
            webhook_event = existing_event

        # 5. Extract and cross-check entity data
        now = datetime.now(timezone.utc)
        entity = payload.get("payload", {})
        payment_entity = entity.get("payment", {}).get("entity", {})
        razorpay_payment_id = payment_entity.get("id")
        razorpay_order_id = payment_entity.get("order_id")
        wh_amount = payment_entity.get("amount")
        wh_currency = payment_entity.get("currency")

        if razorpay_order_id:
            attempt = (
                db.query(PaymentAttempt)
                .filter(
                    PaymentAttempt.razorpay_order_id == razorpay_order_id,
                    PaymentAttempt.provider == "razorpay",
                )
                .with_for_update()
                .first()
            )
            if attempt:
                order = (
                    db.query(Order)
                    .filter(Order.id == attempt.order_id)
                    .with_for_update()
                    .first()
                )
                _apply_webhook_event(
                    event_type=event_type,
                    attempt=attempt,
                    order=order,
                    razorpay_payment_id=razorpay_payment_id,
                    wh_amount=wh_amount,
                    wh_currency=wh_currency,
                    now=now,
                )

        # 6. Mark processed ONLY after state transition succeeds
        webhook_event.processed = True
        webhook_event.processed_at = now
        db.commit()
        return {"status": "processed"}

    except IntegrityError:
        db.rollback()
        # Concurrent delivery caught by DB unique constraint
        existing = (
            db.query(PaymentWebhookEvent)
            .filter(PaymentWebhookEvent.event_id == event_id)
            .first()
        )
        if existing and existing.processed:
            return {"status": "already_processed"}
        return {"status": "already_processed"}


def _apply_webhook_event(
    event_type: str,
    attempt: PaymentAttempt,
    order: Optional[Order],
    razorpay_payment_id: Optional[str],
    wh_amount: Optional[int],
    wh_currency: Optional[str],
    now: datetime,
) -> None:
    """Apply state transitions strictly with entity validation."""
    # Never downgrade terminal states
    if attempt.status in _TERMINAL_PAID_STATUSES:
        logger.info(
            "Attempt %s is in terminal status %s — ignoring %s webhook",
            attempt.payment_uuid,
            attempt.status,
            event_type,
        )
        return

    if event_type in ("payment.captured", "order.paid"):
        # Cross-check amount and currency
        if order:
            expected_paise = _to_paise(order.final_total)
            if wh_amount is not None and wh_amount != expected_paise:
                logger.warning(
                    "Webhook amount mismatch for order %s: expected %s, got %s",
                    order.order_number,
                    expected_paise,
                    wh_amount,
                )
                attempt.status = "FAILED"
                attempt.failure_reason = "Webhook amount mismatch"
                attempt.updated_at = now
                return
            if wh_currency is not None and str(wh_currency).upper() != RAZORPAY_CURRENCY.upper():
                logger.warning(
                    "Webhook currency mismatch for order %s: expected %s, got %s",
                    order.order_number,
                    RAZORPAY_CURRENCY,
                    wh_currency,
                )
                attempt.status = "FAILED"
                attempt.failure_reason = "Webhook currency mismatch"
                attempt.updated_at = now
                return

        if razorpay_payment_id:
            attempt.razorpay_payment_id = razorpay_payment_id
        attempt.verified_at = now

        if order and order.order_status == "CANCELLED":
            attempt.status = "REFUND_REQUIRED"
            order.payment_status = "REFUND_REQUIRED"
            order.updated_at = now
            logger.warning(
                "Payment captured for cancelled order %s — marked REFUND_REQUIRED",
                order.order_number,
            )
        else:
            attempt.status = "PAID"
            if order:
                order.payment_status = "PAID"
                order.updated_at = now

    elif event_type == "payment.authorized":
        # Authorized but not captured: does NOT mark order PAID
        if razorpay_payment_id:
            attempt.razorpay_payment_id = razorpay_payment_id
        attempt.status = "AUTHORIZED"

    elif event_type == "payment.failed":
        # FAILED does not cancel the ShopMate order — customer can retry
        attempt.status = "FAILED"
        if razorpay_payment_id:
            attempt.razorpay_payment_id = razorpay_payment_id
        attempt.failure_reason = f"Webhook: {event_type}"

    attempt.updated_at = now
