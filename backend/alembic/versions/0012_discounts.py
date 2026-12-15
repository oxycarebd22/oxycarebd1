"""Discount codes + shop_orders discount columns.

Revision ID: 0012_discounts
Revises: 0011_blog
"""
import sqlalchemy as sa
from alembic import op

revision = "0012_discounts"
down_revision = "0011_blog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "discount_codes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False, server_default="percent"),
        sa.Column("value", sa.Integer, nullable=False, server_default="0"),
        sa.Column("min_subtotal_bdt", sa.Integer),
        sa.Column("max_uses", sa.Integer),
        sa.Column("used_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("site_id", "code", name="uq_discount_site_code"),
    )
    op.create_index("ix_discount_codes_site_id", "discount_codes", ["site_id"])
    with op.batch_alter_table("shop_orders") as b:
        b.add_column(sa.Column("discount_code_id", sa.Integer,
                               sa.ForeignKey("discount_codes.id", name="fk_shop_orders_discount_code")))
        b.add_column(sa.Column("discount_bdt", sa.Integer, nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("shop_orders") as b:
        b.drop_column("discount_bdt")
        b.drop_column("discount_code_id")
    op.drop_index("ix_discount_codes_site_id", table_name="discount_codes")
    op.drop_table("discount_codes")
