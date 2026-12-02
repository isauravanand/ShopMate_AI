"""add provider razorpay_order_id unique constraint

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-11-29

Adds composite unique constraint on (provider, razorpay_order_id) in payment_attempts
to ensure that a gateway order ID cannot be associated with multiple payment attempts
for the same provider.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "c3d4e5f6a7b8"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_payment_attempts_provider_razorpay_order_id",
        "payment_attempts",
        ["provider", "razorpay_order_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_payment_attempts_provider_razorpay_order_id",
        "payment_attempts",
        type_="unique",
    )
