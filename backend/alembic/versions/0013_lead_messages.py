"""Per-site lead messages: site/kind/phone/preferred_at on contact_messages.

Revision ID: 0013_lead_messages
Revises: 0012_discounts

Existing platform contact rows keep site_id NULL / kind "contact" (server
default), so the admin contact inbox is unaffected.
"""
import sqlalchemy as sa
from alembic import op

revision = "0013_lead_messages"
down_revision = "0012_discounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("contact_messages") as b:
        b.add_column(sa.Column("site_id", sa.Integer,
                               sa.ForeignKey("sites.id", name="fk_contact_messages_site"),
                               nullable=True))
        b.add_column(sa.Column("kind", sa.String(30), nullable=False, server_default="contact"))
        b.add_column(sa.Column("phone", sa.String(60), nullable=False, server_default=""))
        b.add_column(sa.Column("preferred_at", sa.String(120), nullable=False, server_default=""))
    op.create_index("ix_contact_messages_site_id", "contact_messages", ["site_id"])


def downgrade() -> None:
    op.drop_index("ix_contact_messages_site_id", table_name="contact_messages")
    with op.batch_alter_table("contact_messages") as b:
        b.drop_column("preferred_at")
        b.drop_column("phone")
        b.drop_column("kind")
        b.drop_column("site_id")
