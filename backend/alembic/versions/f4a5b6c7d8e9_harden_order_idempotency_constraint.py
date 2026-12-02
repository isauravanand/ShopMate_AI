"""harden order idempotency constraint to composite user_id and idempotency_key

Revision ID: f4a5b6c7d8e9
Revises: e3f4a5b6c7d8
Create Date: 2026-11-28 22:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'f4a5b6c7d8e9'
down_revision = 'e3f4a5b6c7d8'
branch_labels = None
depends_on = None


def upgrade():
    # 1. Drop existing single-column unique constraint and index on idempotency_key
    try:
        op.drop_constraint('uq_orders_idempotency_key', 'orders', type_='unique')
    except Exception:
        pass

    try:
        op.drop_index('ix_orders_idempotency_key', table_name='orders')
    except Exception:
        pass

    # 2. Create composite unique constraint on (user_id, idempotency_key)
    # This allows different users to independently use the same client-generated key
    # while guaranteeing strict idempotency per user.
    op.create_unique_constraint(
        'uq_orders_user_id_idempotency_key',
        'orders',
        ['user_id', 'idempotency_key']
    )
    op.create_index(
        'ix_orders_user_id_idempotency_key',
        'orders',
        ['user_id', 'idempotency_key']
    )


def downgrade():
    op.drop_index('ix_orders_user_id_idempotency_key', table_name='orders')
    op.drop_constraint('uq_orders_user_id_idempotency_key', 'orders', type_='unique')

    op.create_unique_constraint(
        'uq_orders_idempotency_key',
        'orders',
        ['idempotency_key']
    )
    op.create_index(
        'ix_orders_idempotency_key',
        'orders',
        ['idempotency_key']
    )
