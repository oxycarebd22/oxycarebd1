"""M3: custom_domains (DNS-TXT verified site domains).

Revision ID: 0010_domains
Revises: 0009_api
"""
import sqlalchemy as sa
from alembic import op

revision = "0010_domains"
down_revision = "0009_api"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "custom_domains",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("domain", sa.String(253), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("token", sa.String(64), nullable=False, server_default=""),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("domain", name="uq_custom_domain"),
    )
    op.create_index("ix_custom_domains_site_id", "custom_domains", ["site_id"])
    op.create_index("ix_custom_domains_domain", "custom_domains", ["domain"])
    op.create_index("ix_custom_domains_status", "custom_domains", ["status"])


def downgrade() -> None:
    op.drop_index("ix_custom_domains_status", table_name="custom_domains")
    op.drop_index("ix_custom_domains_domain", table_name="custom_domains")
    op.drop_index("ix_custom_domains_site_id", table_name="custom_domains")
    op.drop_table("custom_domains")
