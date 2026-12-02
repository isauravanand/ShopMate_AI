"""
Payment models for ShopMate AI.

PaymentAttempt: One record per payment attempt for an Order.
                An order may have multiple attempts (e.g., failed then retried).
PaymentWebhookEvent: Idempotent log of incoming Razorpay webhook events.
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Column,
    String,
    Integer,
    ForeignKey,
    DateTime,
    Numeric,
    Boolean,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship, Mapped

from app.db import Base

if TYPE_CHECKING:
    from .order import Order


class PaymentAttempt(Base):
    """
    Tracks a single payment attempt via Razorpay for an Order.

    Monetary fields use NUMERIC(12, 2) — no floating-point.
    razorpay_payment_id is unique so a single Razorpay payment can never
    be associated with more than one attempt row.
    (provider, razorpay_order_id) is unique so a single gateway order can never
    be associated with multiple payment attempts for the same provider.
    """
    __tablename__ = "payment_attempts"
    __table_args__ = (
        UniqueConstraint("razorpay_payment_id", name="uq_payment_attempts_razorpay_payment_id"),
        UniqueConstraint("provider", "razorpay_order_id", name="uq_payment_attempts_provider_razorpay_order_id"),
        {"extend_existing": True},
    )

    id = Column(Integer, primary_key=True, index=True)
    payment_uuid = Column(
        UUID(as_uuid=True),
        default=uuid.uuid4,
        unique=True,
        index=True,
        nullable=False,
    )
    order_id = Column(
        Integer,
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Razorpay identifiers
    razorpay_order_id = Column(String(64), nullable=False, index=True)
    # Nullable until payment completes
    razorpay_payment_id = Column(String(64), nullable=True, unique=True, index=True)
    # Raw HMAC-SHA256 signature; never returned in API responses
    razorpay_signature = Column(String(256), nullable=True)

    # Monetary values in INR (NUMERIC, never float)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(8), nullable=False, default="INR")

    # Status: PENDING | AUTHORIZED | PAID | FAILED | REFUND_REQUIRED
    status = Column(String(32), nullable=False, default="PENDING", index=True)
    provider = Column(String(32), nullable=False, default="razorpay")
    failure_reason = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        server_default=func.now(),
        nullable=False,
    )
    verified_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    order: Mapped["Order"] = relationship("Order", back_populates="payments")


class PaymentWebhookEvent(Base):
    """
    Idempotent store of raw Razorpay webhook events.

    event_id is unique — duplicate deliveries are safely ignored.
    Raw payload is stored for auditability and replay.
    """
    __tablename__ = "payment_webhook_events"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True)
    # Unique string identifier for deduplication (Razorpay event UUID or composed key)
    event_id = Column(String(128), unique=True, nullable=False, index=True)
    event_type = Column(String(64), nullable=False, index=True)
    provider = Column(String(32), nullable=False, default="razorpay")
    # Full raw webhook payload stored as JSONB for auditability
    payload = Column(JSONB, nullable=False)
    processed = Column(Boolean, nullable=False, default=False)

    created_at = Column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        server_default=func.now(),
        nullable=False,
    )
    processed_at = Column(DateTime(timezone=True), nullable=True)

