"""set order idempotency_key to NOT NULL

Revision ID: a1b2c3d4e5f6
Revises: f4a5b6c7d8e9
Create Date: 2026-11-28 23:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1b2c3d4e5f6'
down_revision = 'f4a5b6c7d8e9'
branch_labels = None
depends_on = None


def upgrade():
    # Safely alter column to NOT NULL after confirming no historical NULL values exist
    op.alter_column('orders', 'idempotency_key',
               existing_type=sa.String(length=64),
               nullable=False)


def downgrade():
    op.alter_column('orders', 'idempotency_key',
               existing_type=sa.String(length=64),
               nullable=True)

