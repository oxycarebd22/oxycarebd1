"""Add the missing ticket assignee relationship.

Revision ID: 0015_ticket_assignee_fk
Revises: 0014_yearly_billing_site_logo
"""
from alembic import op

revision = "0015_ticket_assignee_fk"
down_revision = "0014_yearly_billing_site_logo"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("tickets") as batch:
        batch.create_foreign_key(
            "fk_tickets_assignee_id_users",
            "users",
            ["assignee_id"],
            ["id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("tickets") as batch:
        batch.drop_constraint("fk_tickets_assignee_id_users", type_="foreignkey")
