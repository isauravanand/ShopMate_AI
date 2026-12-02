import uuid
from decimal import Decimal
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import (
    Column,
    String,
    Integer,
    ForeignKey,
    DateTime,
    Numeric,
    Boolean,
    JSON,
    UniqueConstraint,
    func
)
from sqlalchemy.orm import relationship, Mapped
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.db import Base

if TYPE_CHECKING:
    from .user import User
    from .product import Product, ProductSize
    from .payment import PaymentAttempt


class ShippingAddress(Base):
    """Reusable customer shipping address."""
    __tablename__ = 'shipping_addresses'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.uuid', ondelete='CASCADE'), nullable=False, index=True)
    full_name = Column(String(100), nullable=False)
    address_line1 = Column(String(255), nullable=False)
    address_line2 = Column(String(255), nullable=True)
    city = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    postal_code = Column(String(20), nullable=False)
    country = Column(String(100), nullable=False, default="India")
    phone = Column(String(20), nullable=False)
    is_default = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="shipping_addresses")
    orders: Mapped[List["Order"]] = relationship("Order", back_populates="shipping_address")


class Order(Base):
    """Customer purchase order with server-authoritative monetary snapshots and status."""
    __tablename__ = 'orders'
    __table_args__ = (
        UniqueConstraint('user_id', 'idempotency_key', name='uq_orders_user_id_idempotency_key'),
        {'extend_existing': True}
    )

    id = Column(Integer, primary_key=True, index=True)
    order_uuid = Column(UUID(as_uuid=True), default=uuid.uuid4, unique=True, index=True, nullable=False)
    order_number = Column(String(64), unique=True, index=True, nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.uuid', ondelete='CASCADE'), nullable=False, index=True)

    # Monetary values using Decimal / NUMERIC(10, 2)
    subtotal = Column(Numeric(10, 2), nullable=False)
    discount_amount = Column(Numeric(10, 2), nullable=False, default=Decimal('0.00'))
    shipping_charge = Column(Numeric(10, 2), nullable=False, default=Decimal('0.00'))
    tax_amount = Column(Numeric(10, 2), nullable=False, default=Decimal('0.00'))
    final_total = Column(Numeric(10, 2), nullable=False)

    # Address snapshot and optional foreign key
    shipping_address_id = Column(Integer, ForeignKey('shipping_addresses.id', ondelete='SET NULL'), nullable=True)
    shipping_address_snapshot = Column(JSON, nullable=False)

    # Order Lifecycle and Payment Tracking
    order_status = Column(String(32), nullable=False, default="PENDING", index=True)
    payment_status = Column(String(32), nullable=False, default="PENDING", index=True)
    idempotency_key = Column(String(64), nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="orders", foreign_keys=[user_id])
    shipping_address: Mapped[Optional["ShippingAddress"]] = relationship("ShippingAddress", back_populates="orders")
    items: Mapped[List["OrderItem"]] = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin"
    )
    payments: Mapped[List["PaymentAttempt"]] = relationship(
        "PaymentAttempt",
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="PaymentAttempt.created_at.desc()",
    )


class OrderItem(Base):
    """Line item in an order preserving historical product details, price, and variant at purchase."""
    __tablename__ = 'order_items'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey('orders.id', ondelete='CASCADE'), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='SET NULL'), nullable=True, index=True)
    product_size_id = Column(Integer, ForeignKey('product_sizes.id', ondelete='SET NULL'), nullable=True)

    # Immutable historical snapshots
    product_name_snapshot = Column(String(255), nullable=False)
    product_image_snapshot = Column(String(512), nullable=True)
    selected_size_or_variant = Column(String(100), nullable=True)

    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Numeric(10, 2), nullable=False)
    line_total = Column(Numeric(10, 2), nullable=False)

    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, server_default=func.now(), nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="items")
    product: Mapped[Optional["Product"]] = relationship("Product")
    product_size: Mapped[Optional["ProductSize"]] = relationship("ProductSize")
