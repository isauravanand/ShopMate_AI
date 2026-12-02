"""create order management tables and extend orders and order items

Revision ID: e3f4a5b6c7d8
Revises: d2e3f4a5b6c7
Create Date: 2026-11-28 21:20:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'e3f4a5b6c7d8'
down_revision = 'd2e3f4a5b6c7'
branch_labels = None
depends_on = None


def upgrade():
    # 1. Create shipping_addresses table
    op.create_table(
        'shipping_addresses',
        sa.Column('id', sa.Integer(), primary_key=True, index=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.uuid', ondelete='CASCADE'), nullable=False),
        sa.Column('full_name', sa.String(length=100), nullable=False),
        sa.Column('address_line1', sa.String(length=255), nullable=False),
        sa.Column('address_line2', sa.String(length=255), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=False),
        sa.Column('state', sa.String(length=100), nullable=False),
        sa.Column('postal_code', sa.String(length=20), nullable=False),
        sa.Column('country', sa.String(length=100), server_default='India', nullable=False),
        sa.Column('phone', sa.String(length=20), nullable=False),
        sa.Column('is_default', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_shipping_addresses_user_id', 'shipping_addresses', ['user_id'])

    # 2. Extend orders table
    op.add_column('orders', sa.Column('order_uuid', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False))
    op.create_unique_constraint('uq_orders_order_uuid', 'orders', ['order_uuid'])
    op.create_index('ix_orders_order_uuid', 'orders', ['order_uuid'])

    op.add_column('orders', sa.Column('order_number', sa.String(length=64), server_default='', nullable=False))
    op.create_unique_constraint('uq_orders_order_number', 'orders', ['order_number'])
    op.create_index('ix_orders_order_number', 'orders', ['order_number'])

    op.add_column('orders', sa.Column('subtotal', sa.Numeric(precision=10, scale=2), server_default='0.00', nullable=False))
    op.add_column('orders', sa.Column('discount_amount', sa.Numeric(precision=10, scale=2), server_default='0.00', nullable=False))
    op.add_column('orders', sa.Column('shipping_charge', sa.Numeric(precision=10, scale=2), server_default='0.00', nullable=False))
    op.add_column('orders', sa.Column('tax_amount', sa.Numeric(precision=10, scale=2), server_default='0.00', nullable=False))
    op.add_column('orders', sa.Column('final_total', sa.Numeric(precision=10, scale=2), server_default='0.00', nullable=False))

    op.add_column('orders', sa.Column('shipping_address_id', sa.Integer(), sa.ForeignKey('shipping_addresses.id', ondelete='SET NULL'), nullable=True))
    op.add_column('orders', sa.Column('shipping_address_snapshot', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False))

    op.add_column('orders', sa.Column('order_status', sa.String(length=32), server_default='PENDING', nullable=False))
    op.create_index('ix_orders_order_status', 'orders', ['order_status'])

    op.add_column('orders', sa.Column('payment_status', sa.String(length=32), server_default='PENDING', nullable=False))
    op.create_index('ix_orders_payment_status', 'orders', ['payment_status'])

    op.add_column('orders', sa.Column('idempotency_key', sa.String(length=64), nullable=True))
    op.create_unique_constraint('uq_orders_idempotency_key', 'orders', ['idempotency_key'])
    op.create_index('ix_orders_idempotency_key', 'orders', ['idempotency_key'])

    op.add_column('orders', sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))

    # 3. Extend order_items table
    op.add_column('order_items', sa.Column('product_size_id', sa.Integer(), sa.ForeignKey('product_sizes.id', ondelete='SET NULL'), nullable=True))
    op.add_column('order_items', sa.Column('product_name_snapshot', sa.String(length=255), server_default='', nullable=False))
    op.add_column('order_items', sa.Column('product_image_snapshot', sa.String(length=512), nullable=True))
    op.add_column('order_items', sa.Column('selected_size_or_variant', sa.String(length=100), nullable=True))
    op.add_column('order_items', sa.Column('unit_price', sa.Numeric(precision=10, scale=2), server_default='0.00', nullable=False))
    op.add_column('order_items', sa.Column('line_total', sa.Numeric(precision=10, scale=2), server_default='0.00', nullable=False))
    op.add_column('order_items', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index('ix_order_items_order_id', 'order_items', ['order_id'])
    op.create_index('ix_order_items_product_id', 'order_items', ['product_id'])


def downgrade():
    op.drop_index('ix_order_items_product_id', table_name='order_items')
    op.drop_index('ix_order_items_order_id', table_name='order_items')
    op.drop_column('order_items', 'created_at')
    op.drop_column('order_items', 'line_total')
    op.drop_column('order_items', 'unit_price')
    op.drop_column('order_items', 'selected_size_or_variant')
    op.drop_column('order_items', 'product_image_snapshot')
    op.drop_column('order_items', 'product_name_snapshot')
    op.drop_column('order_items', 'product_size_id')

    op.drop_index('ix_orders_idempotency_key', table_name='orders')
    op.drop_constraint('uq_orders_idempotency_key', 'orders', type_='unique')
    op.drop_column('orders', 'updated_at')
    op.drop_column('orders', 'idempotency_key')
    op.drop_index('ix_orders_payment_status', table_name='orders')
    op.drop_column('orders', 'payment_status')
    op.drop_index('ix_orders_order_status', table_name='orders')
    op.drop_column('orders', 'order_status')
    op.drop_column('orders', 'shipping_address_snapshot')
    op.drop_column('orders', 'shipping_address_id')
    op.drop_column('orders', 'final_total')
    op.drop_column('orders', 'tax_amount')
    op.drop_column('orders', 'shipping_charge')
    op.drop_column('orders', 'discount_amount')
    op.drop_column('orders', 'subtotal')
    op.drop_index('ix_orders_order_number', table_name='orders')
    op.drop_constraint('uq_orders_order_number', 'orders', type_='unique')
    op.drop_column('orders', 'order_number')
    op.drop_index('ix_orders_order_uuid', table_name='orders')
    op.drop_constraint('uq_orders_order_uuid', 'orders', type_='unique')
    op.drop_column('orders', 'order_uuid')

    op.drop_index('ix_shipping_addresses_user_id', table_name='shipping_addresses')
    op.drop_table('shipping_addresses')
