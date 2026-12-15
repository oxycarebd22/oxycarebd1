"""M7: site_members (per-site team roles + invites).

Revision ID: 0008_members
Revises: 0007_orders
"""
import sqlalchemy as sa
from alembic import op

revision = "0008_members"
down_revision = "0007_orders"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "site_members",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="content"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("token_hash", sa.String(64)),
        sa.Column("invited_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("site_id", "user_id", name="uq_site_member_user"),
        sa.UniqueConstraint("site_id", "email", name="uq_site_member_email"),
    )
    op.create_index("ix_site_members_site_id", "site_members", ["site_id"])
    op.create_index("ix_site_members_user_id", "site_members", ["user_id"])
    op.create_index("ix_site_members_email", "site_members", ["email"])
    op.create_index("ix_site_members_status", "site_members", ["status"])


def downgrade() -> None:
    op.drop_index("ix_site_members_status", table_name="site_members")
    op.drop_index("ix_site_members_email", table_name="site_members")
    op.drop_index("ix_site_members_user_id", table_name="site_members")
    op.drop_index("ix_site_members_site_id", table_name="site_members")
    op.drop_table("site_members")
