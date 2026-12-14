"""Baseline revision matching the pre-Alembic models.

Idempotent by design: creates missing tables, adds missing columns to
pre-existing (create_all / legacy partial) tables, and backfills plan USD
prices. This lets existing databases reach head via `upgrade head`
(the stamp-equivalent path) and lets the old partial-DB migration test
run against Alembic.

Revision ID: 0001_baseline
Revises:
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def _tables():
    meta = sa.MetaData()
    return [
        sa.Table(
            "plans", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("name", sa.String(80), unique=True, nullable=False),
            sa.Column("price_bdt", sa.Integer, server_default="0"),
            sa.Column("price_usd", sa.Integer, server_default="0"),
            sa.Column("max_sites", sa.Integer, server_default="1"),
            sa.Column("storage_mb", sa.Integer, server_default="100"),
            sa.Column("custom_domain", sa.String(10), server_default="no"),
        ),
        sa.Table(
            "users", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("email", sa.String(255), unique=True, nullable=False),
            sa.Column("hashed_password", sa.String(512), nullable=False),
            sa.Column("role", sa.String(30), server_default="user", nullable=False),
            sa.Column("status", sa.String(30), server_default="active", nullable=False),
            sa.Column("plan_id", sa.Integer, sa.ForeignKey("plans.id")),
            sa.Column("created_at", sa.DateTime(timezone=True)),
        ),
        sa.Table(
            "sites", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
            sa.Column("name", sa.String(160), nullable=False),
            sa.Column("subdomain", sa.String(120), unique=True, nullable=False),
            sa.Column("template", sa.String(60), server_default="business"),
            sa.Column("title", sa.String(200), server_default=""),
            sa.Column("hero_text", sa.Text, server_default=""),
            sa.Column("color", sa.String(20), server_default="#2563eb"),
            sa.Column("hero_image_id", sa.Integer, sa.ForeignKey("media.id")),
            sa.Column("status", sa.String(30), server_default="draft", nullable=False),
            sa.Column("source_lang", sa.String(5), server_default="en"),
            sa.Column("translations", sa.Text, server_default="{}"),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.Column("published_at", sa.DateTime(timezone=True)),
        ),
        sa.Table(
            "payment_orders", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
            sa.Column("plan_id", sa.Integer, sa.ForeignKey("plans.id"), nullable=False),
            sa.Column("amount_bdt", sa.Integer, nullable=False),
            sa.Column("method", sa.String(40), server_default="manual_bkash"),
            sa.Column("txn_id", sa.String(120), server_default=""),
            sa.Column("status", sa.String(30), server_default="pending", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True)),
        ),
        sa.Table(
            "tickets", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
            sa.Column("subject", sa.String(200), nullable=False),
            sa.Column("message", sa.Text, server_default=""),
            sa.Column("status", sa.String(30), server_default="open", nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True)),
        ),
        sa.Table(
            "media", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("owner_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
            sa.Column("stored_name", sa.String(255), nullable=False),
            sa.Column("original_name", sa.String(255), server_default=""),
            sa.Column("content_type", sa.String(80), server_default="application/octet-stream"),
            sa.Column("size_bytes", sa.Integer, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True)),
        ),
        sa.Table(
            "ticket_replies", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("ticket_id", sa.Integer, sa.ForeignKey("tickets.id"), nullable=False),
            sa.Column("author_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
            sa.Column("author_role", sa.String(30), server_default="user"),
            sa.Column("message", sa.Text, nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True)),
        ),
        sa.Table(
            "payment_sessions", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
            sa.Column("plan_id", sa.Integer, sa.ForeignKey("plans.id"), nullable=False),
            sa.Column("gateway", sa.String(20), nullable=False),
            sa.Column("session_id", sa.String(120), unique=True, nullable=False),
            sa.Column("amount", sa.Integer, nullable=False),
            sa.Column("currency", sa.String(3), server_default="BDT"),
            sa.Column("status", sa.String(30), server_default="initiated", nullable=False),
            sa.Column("gateway_response", sa.Text, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.Column("paid_at", sa.DateTime(timezone=True)),
            sa.Column("expires_at", sa.DateTime(timezone=True)),
        ),
        sa.Table(
            "webhook_events", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("gateway", sa.String(20), nullable=False),
            sa.Column("event_id", sa.String(120), unique=True, nullable=False),
            sa.Column("event_type", sa.String(50), nullable=False),
            sa.Column("payload", sa.Text, nullable=False),
            sa.Column("processed", sa.Boolean, server_default=sa.false()),
            sa.Column("error", sa.Text, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.Column("processed_at", sa.DateTime(timezone=True)),
        ),
        sa.Table(
            "subscriptions", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False, unique=True),
            sa.Column("plan_id", sa.Integer, sa.ForeignKey("plans.id"), nullable=False),
            sa.Column("gateway", sa.String(20), nullable=False),
            sa.Column("gateway_subscription_id", sa.String(120), unique=True),
            sa.Column("status", sa.String(30), server_default="active", nullable=False),
            sa.Column("current_period_start", sa.DateTime(timezone=True)),
            sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=False),
            sa.Column("canceled_at", sa.DateTime(timezone=True)),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.Column("updated_at", sa.DateTime(timezone=True)),
        ),
        sa.Table(
            "translations", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("source_hash", sa.String(64), nullable=False),
            sa.Column("source_lang", sa.String(5), nullable=False),
            sa.Column("target_lang", sa.String(5), nullable=False),
            sa.Column("text", sa.Text, server_default=""),
            sa.Column("provider", sa.String(40), server_default="none"),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.UniqueConstraint("source_hash", "source_lang", "target_lang", name="uq_translation_cache"),
        ),
        sa.Table(
            "contact_messages", meta,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("name", sa.String(200), server_default=""),
            sa.Column("email", sa.String(255), server_default=""),
            sa.Column("subject", sa.String(300), server_default=""),
            sa.Column("message", sa.Text, server_default=""),
            sa.Column("ip_address", sa.String(64), server_default=""),
            sa.Column("status", sa.String(30), server_default="new"),
            sa.Column("created_at", sa.DateTime(timezone=True)),
        ),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = set(insp.get_table_names())
    _order = ["plans", "users", "media", "sites", "payment_orders", "tickets",
              "ticket_replies", "payment_sessions", "webhook_events",
              "subscriptions", "translations", "contact_messages"]
    by_name = {t.name: t for t in _tables()}
    for table in [by_name[n] for n in _order if n in by_name]:
        if table.name not in existing_tables:
            table.create(bind, checkfirst=True)
        else:
            existing_cols = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in existing_cols:
                    new_col = sa.Column(col.name, col.type, nullable=col.nullable and col.default is None)
                    # SQLite needs a server default for added NOT NULL-ish cols; use type default via server_default if present
                    if col.server_default is not None:
                        new_col.server_default = col.server_default
                    op.add_column(table.name, new_col)
    # Data migration: backfill USD plan prices (formerly migrations.py).
    if "plans" in set(inspect(bind).get_table_names()):
        cols = {c["name"] for c in inspect(bind).get_columns("plans")}
        if "price_usd" in cols:
            for name, cents in (("Pro", 900), ("Business", 2500)):
                bind.execute(
                    sa.text("UPDATE plans SET price_usd=:c WHERE name=:n AND (price_usd IS NULL OR price_usd=0)"),
                    {"c": cents, "n": name},
                )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    existing = set(insp.get_table_names())
    for table in reversed(_tables()):
        if table.name in existing:
            op.drop_table(table.name)
