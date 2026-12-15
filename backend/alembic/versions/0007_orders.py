"""Shop-3: shop_orders + shop_order_items (guest checkout orders).

Revision ID: 0007_orders
Revises: 0006_shop2
"""
import sqlalchemy as sa
from alembic import op

revision = "0007_orders"
down_revision = "0006_shop2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "shop_orders",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("public_code", sa.String(16), nullable=False),
        sa.Column("customer_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("customer_phone", sa.String(40), nullable=False, server_default=""),
        sa.Column("customer_address", sa.Text, server_default=""),
        sa.Column("delivery_type", sa.String(20), nullable=False, server_default="delivery"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("subtotal_bdt", sa.Integer, nullable=False, server_default="0"),
        sa.Column("delivery_charge_bdt", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_bdt", sa.Integer, nullable=False, default=0),
        sa.Column("note", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("public_code", name="uq_shop_order_code"),
    )
    op.create_index("ix_shop_orders_site_id", "shop_orders", ["site_id"])
    op.create_index("ix_shop_orders_status", "shop_orders", ["status"])
    op.create_index("ix_shop_orders_public_code", "shop_orders", ["public_code"], unique=True)
    op.create_table(
        "shop_order_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("shop_orders.id"), nullable=False),
        sa.Column("product_id", sa.Integer, sa.ForeignKey("products.id")),
        sa.Column("variant_id", sa.Integer, sa.ForeignKey("product_variants.id")),
        sa.Column("name_snapshot", sa.String(200), nullable=False, server_default=""),
        sa.Column("variant_name_snapshot", sa.String(120), server_default=""),
        sa.Column("unit_price_bdt", sa.Integer, nullable=False, server_default="0"),
        sa.Column("qty", sa.Integer, nullable=False, server_default="1"),
        sa.Column("line_total_bdt", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_index("ix_shop_order_items_order_id", "shop_order_items", ["order_id"])


def downgrade() -> None:
    op.drop_index("ix_shop_order_items_order_id", table_name="shop_order_items")
    op.drop_table("shop_order_items")
    op.drop_index("ix_shop_orders_public_code", table_name="shop_orders")
    op.drop_index("ix_shop_orders_status", table_name="shop_orders")
    op.drop_index("ix_shop_orders_site_id", table_name="shop_orders")
    op.drop_table("shop_orders")
