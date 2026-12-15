"""M1 Content Model v2: sites.content (pages+sections+theme JSON, "{}" = legacy).

Revision ID: 0005_content
Revises: 0004_shop
"""
import sqlalchemy as sa
from alembic import op

revision = "0005_content"
down_revision = "0004_shop"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sites") as b:
        b.add_column(sa.Column("content", sa.Text, server_default="{}"))


def downgrade() -> None:
    with op.batch_alter_table("sites") as b:
        b.drop_column("content")
