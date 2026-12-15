"""Blog/CMS-lite: blog_posts table.

Revision ID: 0011_blog
Revises: 0010_domains
"""
import sqlalchemy as sa
from alembic import op

revision = "0011_blog"
down_revision = "0010_domains"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "blog_posts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False, server_default=""),
        sa.Column("title", sa.String(200), nullable=False, server_default=""),
        sa.Column("body", sa.Text, server_default=""),
        sa.Column("cover_media_id", sa.Integer, sa.ForeignKey("media.id")),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("site_id", "slug", name="uq_blog_site_slug"),
    )
    op.create_index("ix_blog_posts_site_id", "blog_posts", ["site_id"])
    op.create_index("ix_blog_posts_status", "blog_posts", ["status"])


def downgrade() -> None:
    op.drop_index("ix_blog_posts_status", table_name="blog_posts")
    op.drop_index("ix_blog_posts_site_id", table_name="blog_posts")
    op.drop_table("blog_posts")
