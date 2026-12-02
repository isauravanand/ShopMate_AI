"""add payment tables

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-11-29

Adds:
  - payment_attempts: one record per Razorpay payment attempt for a ShopMate order.
  - payment_webhook_events: idempotent log of incoming Razorpay webhook events.

Monetary amounts use NUMERIC(12, 2) — no floating-point arithmetic.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "b2c3d4e5f6a7"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # payment_attempts
    # ------------------------------------------------------------------
    op.create_table(
        "payment_attempts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "payment_uuid",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("razorpay_order_id", sa.String(length=64), nullable=False),
        sa.Column("razorpay_payment_id", sa.String(length=64), nullable=True),
        sa.Column("razorpay_signature", sa.String(length=256), nullable=True),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="INR"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("provider", sa.String(length=32), nullable=False, server_default="razorpay"),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "razorpay_payment_id",
            name="uq_payment_attempts_razorpay_payment_id",
        ),
    )
    op.create_index(
        "ix_payment_attempts_id",
        "payment_attempts",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_payment_attempts_payment_uuid",
        "payment_attempts",
        ["payment_uuid"],
        unique=True,
    )
    op.create_index(
        "ix_payment_attempts_order_id",
        "payment_attempts",
        ["order_id"],
        unique=False,
    )
    op.create_index(
        "ix_payment_attempts_razorpay_order_id",
        "payment_attempts",
        ["razorpay_order_id"],
        unique=False,
    )
    op.create_index(
        "ix_payment_attempts_razorpay_payment_id",
        "payment_attempts",
        ["razorpay_payment_id"],
        unique=True,
    )
    op.create_index(
        "ix_payment_attempts_status",
        "payment_attempts",
        ["status"],
        unique=False,
    )

    # ------------------------------------------------------------------
    # payment_webhook_events
    # ------------------------------------------------------------------
    op.create_table(
        "payment_webhook_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False, server_default="razorpay"),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("processed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", name="uq_payment_webhook_events_event_id"),
    )
    op.create_index(
        "ix_payment_webhook_events_id",
        "payment_webhook_events",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_payment_webhook_events_event_id",
        "payment_webhook_events",
        ["event_id"],
        unique=True,
    )
    op.create_index(
        "ix_payment_webhook_events_event_type",
        "payment_webhook_events",
        ["event_type"],
        unique=False,
    )


def downgrade() -> None:
    # Drop in reverse dependency order
    op.drop_index("ix_payment_webhook_events_event_type", table_name="payment_webhook_events")
    op.drop_index("ix_payment_webhook_events_event_id", table_name="payment_webhook_events")
    op.drop_index("ix_payment_webhook_events_id", table_name="payment_webhook_events")
    op.drop_table("payment_webhook_events")

    op.drop_index("ix_payment_attempts_status", table_name="payment_attempts")
    op.drop_index("ix_payment_attempts_razorpay_payment_id", table_name="payment_attempts")
    op.drop_index("ix_payment_attempts_razorpay_order_id", table_name="payment_attempts")
    op.drop_index("ix_payment_attempts_order_id", table_name="payment_attempts")
    op.drop_index("ix_payment_attempts_payment_uuid", table_name="payment_attempts")
    op.drop_index("ix_payment_attempts_id", table_name="payment_attempts")
    op.drop_table("payment_attempts")
