"""Wave 3 data backbone: invoices, notifications, analytics, versions,
jobs, tickets v2 columns, drafts/soft-delete.

Revision ID: 0003_data
Revises: 0002_security
"""
import sqlalchemy as sa
from alembic import op

revision = "0003_data"
down_revision = "0002_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sites") as b:
        b.add_column(sa.Column("draft", sa.Text, server_default="{}"))
        b.add_column(sa.Column("has_unpublished_changes", sa.Boolean, server_default=sa.false(), nullable=False))
        b.add_column(sa.Column("deleted_at", sa.DateTime(timezone=True)))
    with op.batch_alter_table("payment_orders") as b:
        b.add_column(sa.Column("reject_reason", sa.Text, server_default=""))
        b.add_column(sa.Column("verified_at", sa.DateTime(timezone=True)))
        b.add_column(sa.Column("rejected_at", sa.DateTime(timezone=True)))
    with op.batch_alter_table("tickets") as b:
        b.add_column(sa.Column("category", sa.String(30), server_default="other"))
        b.add_column(sa.Column("priority", sa.String(30), server_default="normal"))
        # Plain column in migration (SQLite batch FK adds need named
        # constraints); models.py declares the FK for create_all parity.
        b.add_column(sa.Column("assignee_id", sa.Integer))
        b.add_column(sa.Column("first_response_at", sa.DateTime(timezone=True)))
        b.add_column(sa.Column("resolved_at", sa.DateTime(timezone=True)))
    with op.batch_alter_table("ticket_replies") as b:
        b.add_column(sa.Column("is_internal", sa.Boolean, server_default=sa.false(), nullable=False))

    op.create_table(
        "invoices",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("number", sa.String(20), unique=True, nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("plan_id", sa.Integer, sa.ForeignKey("plans.id"), nullable=False),
        sa.Column("amount_minor", sa.Integer, nullable=False),
        sa.Column("currency", sa.String(3), server_default="BDT"),
        sa.Column("method", sa.String(40), server_default="manual"),
        sa.Column("gateway", sa.String(20), server_default=""),
        sa.Column("status", sa.String(30), server_default="paid"),
        sa.Column("issued_at", sa.DateTime(timezone=True)),
        sa.Column("source_type", sa.String(40), server_default=""),
        sa.Column("source_id", sa.Integer),
        sa.Column("company_snapshot", sa.Text, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("source_type", "source_id", name="uq_invoice_source"),
    )
    op.create_index("ix_invoices_number", "invoices", ["number"], unique=True)
    op.create_index("ix_invoices_user_id", "invoices", ["user_id"])
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("type", sa.String(60), nullable=False),
        sa.Column("params", sa.Text, server_default="{}"),
        sa.Column("dedupe_key", sa.String(200), unique=True),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"])
    op.create_table(
        "site_stats_daily",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("views", sa.Integer, server_default="0"),
        sa.Column("uniques", sa.Integer, server_default="0"),
        sa.Column("bots", sa.Integer, server_default="0"),
        sa.Column("referrers", sa.Text, server_default="{}"),
        sa.Column("devices", sa.Text, server_default="{}"),
        sa.UniqueConstraint("site_id", "day", name="uq_site_stat_day"),
    )
    op.create_index("ix_site_stats_daily_site_id", "site_stats_daily", ["site_id"])
    op.create_table(
        "visitor_hashes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("site_id", "day", "hash", name="uq_visitor"),
    )
    op.create_index("ix_visitor_hashes_site_id", "visitor_hashes", ["site_id"])
    op.create_table(
        "site_versions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("site_id", sa.Integer, sa.ForeignKey("sites.id"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("snapshot", sa.Text, server_default="{}"),
        sa.Column("created_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_site_versions_site_id", "site_versions", ["site_id"])
    op.create_table(
        "job_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("job_name", sa.String(80)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(30), server_default="running"),
        sa.Column("counts", sa.Text, server_default="{}"),
        sa.Column("error", sa.Text, server_default=""),
    )
    op.create_index("ix_job_runs_job_name", "job_runs", ["job_name"])
    op.create_table(
        "job_locks",
        sa.Column("name", sa.String(80), primary_key=True),
        sa.Column("locked_by", sa.String(120), server_default=""),
        sa.Column("locked_until", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "activity_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("type", sa.String(60), nullable=False),
        sa.Column("meta", sa.Text, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_activity_events_user_id", "activity_events", ["user_id"])
    op.create_index("ix_activity_events_created_at", "activity_events", ["created_at"])
    op.create_table(
        "announcements",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("text", sa.Text, server_default=""),
        sa.Column("severity", sa.String(20), server_default="info"),
        sa.Column("start_at", sa.DateTime(timezone=True)),
        sa.Column("end_at", sa.DateTime(timezone=True)),
        sa.Column("is_active", sa.Boolean, server_default=sa.true(), nullable=False),
        sa.Column("created_by", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "canned_replies",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String(160), server_default=""),
        sa.Column("body", sa.Text, server_default=""),
        sa.Column("is_active", sa.Boolean, server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )

    # Backfill unified invoices from paid sessions + verified manual orders.
    bind = op.get_bind()
    seq: dict[int, int] = {}

    def next_number(year: int) -> str:
        seq[year] = seq.get(year, 0) + 1
        return f"OXY-{year}-{seq[year]:06d}"

    snapshot = "{}"
    try:
        import json as _json

        from app.services.invoices import company_snapshot as _snap

        snapshot = _json.dumps(_snap())
    except Exception:
        pass
    sess = bind.execute(sa.text(
        "SELECT id, user_id, plan_id, amount, currency, gateway, paid_at FROM payment_sessions WHERE status='paid' ORDER BY id"
    )).fetchall()
    for sid, uid, pid, amount, currency, gateway, paid_at in sess:
        year = paid_at.year if paid_at is not None and hasattr(paid_at, "year") else 2026
        minor = int(amount) if (currency or "BDT").upper() == "USD" else int(amount) * 100
        bind.execute(sa.text(
            "INSERT INTO invoices (number,user_id,plan_id,amount_minor,currency,method,gateway,status,issued_at,source_type,source_id,company_snapshot) "
            "VALUES (:n,:u,:p,:a,:c,:m,:g,'paid',:iat,'payment_session',:sid,:snap)"),
            {"n": next_number(year), "u": uid, "p": pid, "a": minor, "c": (currency or "BDT").upper(),
             "m": gateway or "", "g": gateway or "", "iat": paid_at, "sid": sid, "snap": snapshot})
    ords = bind.execute(sa.text(
        "SELECT id, user_id, plan_id, amount_bdt, method, created_at FROM payment_orders WHERE status='verified' ORDER BY id"
    )).fetchall()
    for oid, uid, pid, amt, method, created in ords:
        year = created.year if created is not None and hasattr(created, "year") else 2026
        bind.execute(sa.text(
            "INSERT INTO invoices (number,user_id,plan_id,amount_minor,currency,method,gateway,status,issued_at,source_type,source_id,company_snapshot) "
            "VALUES (:n,:u,:p,:a,'BDT',:m,'manual','paid',:iat,'payment_order',:oid,:snap)"),
            {"n": next_number(year), "u": uid, "p": pid, "a": int(amt) * 100,
             "m": method or "manual", "iat": created, "oid": oid, "snap": snapshot})


def downgrade() -> None:
    op.drop_table("canned_replies")
    op.drop_table("announcements")
    op.drop_table("activity_events")
    op.drop_table("job_locks")
    op.drop_table("job_runs")
    op.drop_table("site_versions")
    op.drop_table("visitor_hashes")
    op.drop_table("site_stats_daily")
    op.drop_table("notifications")
    op.drop_table("invoices")
    with op.batch_alter_table("ticket_replies") as b:
        b.drop_column("is_internal")
    with op.batch_alter_table("tickets") as b:
        b.drop_column("resolved_at")
        b.drop_column("first_response_at")
        b.drop_column("assignee_id")
        b.drop_column("priority")
        b.drop_column("category")
    with op.batch_alter_table("payment_orders") as b:
        b.drop_column("rejected_at")
        b.drop_column("verified_at")
        b.drop_column("reject_reason")
    with op.batch_alter_table("sites") as b:
        b.drop_column("deleted_at")
        b.drop_column("has_unpublished_changes")
        b.drop_column("draft")
