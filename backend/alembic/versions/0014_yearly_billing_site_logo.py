"""Phase 4.4/4.6: billing period columns + customer-site logo.

Revision ID: 0014_yearly_billing_site_logo
Revises: 0013_lead_messages

Adds `period` (monthly|yearly, server default monthly) to payment_orders,
payment_sessions, subscriptions and invoices, plus `logo_image_id` on
sites. Existing rows keep monthly semantics, so downgrade/expiry jobs
behave exactly as before.
"""
import sqlalchemy as sa
from alembic import op

revision = "0014_yearly_billing_site_logo"
down_revision = "0013_lead_messages"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("payment_orders", "payment_sessions", "subscriptions", "invoices"):
        with op.batch_alter_table(table) as b:
            b.add_column(sa.Column("period", sa.String(20), nullable=False, server_default="monthly"))
    with op.batch_alter_table("sites") as b:
        b.add_column(sa.Column("logo_image_id", sa.Integer,
                               sa.ForeignKey("media.id", name="fk_sites_logo_image"),
                               nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("sites") as b:
        b.drop_column("logo_image_id")
    for table in ("invoices", "subscriptions", "payment_sessions", "payment_orders"):
        with op.batch_alter_table(table) as b:
            b.drop_column("period")
