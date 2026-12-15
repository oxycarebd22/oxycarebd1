"""Shop-1: products catalog for shop-template sites.

Revision ID: 0004_shop
Revises: 0003_data
"""
import sqlalchemy as sa
from alembic import op

revision = "0004_shop"
down_revision = "0003_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(200), nullable=False, server_default=""),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("price_bdt", sa.Integer, nullable=False, server_default="0"),
        sa.Column("compare_at_bdt", sa.Integer),
        sa.Column("stock_qty", sa.Integer),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("image_media_id", sa.Integer, sa.ForeignKey("media.id")),
        sa.Column("sort_order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("site_id", "slug", name="uq_product_site_slug"),
    )
    op.create_index("ix_products_site_id", "products", ["site_id"])


def downgrade() -> None:
    op.drop_index("ix_products_site_id", table_name="products")
    op.drop_table("products")
