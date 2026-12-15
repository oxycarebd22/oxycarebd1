"""Shop-2: product variants + collections.

Revision ID: 0006_shop2
Revises: 0005_content
"""
import sqlalchemy as sa
from alembic import op

revision = "0006_shop2"
down_revision = "0005_content"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "product_variants",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("product_id", sa.Integer, sa.ForeignKey("products.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("sku", sa.String(64), server_default=""),
        sa.Column("price_bdt", sa.Integer),
        sa.Column("stock_qty", sa.Integer),
        sa.Column("sort_order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("product_id", "name", name="uq_variant_product_name"),
    )
    op.create_index("ix_product_variants_product_id", "product_variants", ["product_id"])
    op.create_table(
        "collections",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False, server_default=""),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("sort_order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("site_id", "slug", name="uq_collection_site_slug"),
    )
    op.create_index("ix_collections_site_id", "collections", ["site_id"])
    op.create_table(
        "product_collections",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("product_id", sa.Integer, sa.ForeignKey("products.id"), nullable=False),
        sa.Column("collection_id", sa.Integer, sa.ForeignKey("collections.id"), nullable=False),
        sa.UniqueConstraint("product_id", "collection_id", name="uq_product_collection"),
    )
    op.create_index("ix_product_collections_product_id", "product_collections", ["product_id"])
    op.create_index("ix_product_collections_collection_id", "product_collections", ["collection_id"])


def downgrade() -> None:
    op.drop_index("ix_product_collections_collection_id", table_name="product_collections")
    op.drop_index("ix_product_collections_product_id", table_name="product_collections")
    op.drop_table("product_collections")
    op.drop_index("ix_collections_site_id", table_name="collections")
    op.drop_table("collections")
    op.drop_index("ix_product_variants_product_id", table_name="product_variants")
    op.drop_table("product_variants")
