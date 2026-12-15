"""Wave 2 security: sessions, auth tokens, audit, media public ids, user hardening.

Revision ID: 0002_security
Revises: 0001_baseline
"""
import hashlib
import hmac
import secrets
import string

import sqlalchemy as sa
from alembic import op

revision = "0002_security"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def _pub_id() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(12))


def _verify_default(stored: str) -> bool:
    """True if `stored` is a hash of the built-in default admin password."""
    try:
        parts = (stored or "").split("$")
        if parts[0] == "pbkdf2_sha256" and len(parts) == 4:
            dk = hashlib.pbkdf2_hmac("sha256", b"admin12345", bytes.fromhex(parts[2]), int(parts[1]))
            return hmac.compare_digest(dk.hex(), parts[3])
        if parts[0] == "pbkdf2" and len(parts) == 3:
            dk = hashlib.pbkdf2_hmac("sha256", b"admin12345", bytes.fromhex(parts[1]), 200_000)
            return hmac.compare_digest(dk.hex(), parts[2])
    except Exception:
        return False
    return False


def upgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("must_change_password", sa.Boolean, server_default=sa.false(), nullable=False))
        b.add_column(sa.Column("email_verified_at", sa.DateTime(timezone=True)))
        b.add_column(sa.Column("last_login_at", sa.DateTime(timezone=True)))
        b.add_column(sa.Column("last_auth_at", sa.DateTime(timezone=True)))
        b.add_column(sa.Column("failed_login_count", sa.Integer, server_default="0", nullable=False))
        b.add_column(sa.Column("locked_until", sa.DateTime(timezone=True)))
        b.add_column(sa.Column("totp_secret_enc", sa.String(512)))
        b.add_column(sa.Column("totp_enabled", sa.Boolean, server_default=sa.false(), nullable=False))
        b.add_column(sa.Column("totp_recovery_hashes", sa.Text, server_default="[]"))
        b.add_column(sa.Column("email_notifications", sa.Boolean, server_default=sa.true(), nullable=False))
    with op.batch_alter_table("plans") as b:
        b.add_column(sa.Column("is_active", sa.Boolean, server_default=sa.true(), nullable=False))
    with op.batch_alter_table("media") as b:
        b.add_column(sa.Column("public_id", sa.String(12)))
        b.add_column(sa.Column("alt_text", sa.Text, server_default=""))
        b.add_column(sa.Column("thumb_name", sa.String(255), server_default=""))
    op.create_index("ix_media_public_id", "media", ["public_id"], unique=True)

    op.create_table(
        "refresh_sessions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("family_id", sa.String(64), nullable=False),
        sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("last_used_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("ip_prefix", sa.String(32), server_default=""),
        sa.Column("user_agent", sa.String(200), server_default=""),
    )
    op.create_index("ix_refresh_sessions_user_id", "refresh_sessions", ["user_id"])
    op.create_index("ix_refresh_sessions_family_id", "refresh_sessions", ["family_id"])
    op.create_index("ix_refresh_sessions_token_hash", "refresh_sessions", ["token_hash"], unique=True)
    op.create_table(
        "auth_tokens",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("purpose", sa.String(30), nullable=False),
        sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_auth_tokens_user_id", "auth_tokens", ["user_id"])
    op.create_index("ix_auth_tokens_token_hash", "auth_tokens", ["token_hash"], unique=True)
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("actor_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("action", sa.String(120), nullable=False),
        sa.Column("target_type", sa.String(60), server_default=""),
        sa.Column("target_id", sa.String(120), server_default=""),
        sa.Column("ip_prefix", sa.String(32), server_default=""),
        sa.Column("meta", sa.Text, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_table(
        "security_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("event_type", sa.String(120), nullable=False),
        sa.Column("ip_prefix", sa.String(32), server_default=""),
        sa.Column("meta", sa.Text, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_security_events_user_id", "security_events", ["user_id"])
    op.create_index("ix_security_events_event_type", "security_events", ["event_type"])
    op.create_index("ix_security_events_created_at", "security_events", ["created_at"])

    # Backfill: media public ids + forced password change for default-password admins.
    bind = op.get_bind()
    used = set()
    rows = bind.execute(sa.text("SELECT id, public_id FROM media")).fetchall()
    for mid, pub in rows:
        if not pub:
            cand = _pub_id()
            while cand in used:
                cand = _pub_id()
            used.add(cand)
            bind.execute(sa.text("UPDATE media SET public_id=:p WHERE id=:i"), {"p": cand, "i": mid})
        else:
            used.add(pub)
    urows = bind.execute(
        sa.text("SELECT id, hashed_password, role FROM users WHERE role IN ('admin','super_admin')")
    ).fetchall()
    for uid, hashed, _role in urows:
        if _verify_default(hashed or ""):
            bind.execute(sa.text("UPDATE users SET must_change_password=1 WHERE id=:i"), {"i": uid})


def downgrade() -> None:
    op.drop_index("ix_media_public_id", table_name="media")
    op.drop_table("security_events")
    op.drop_table("audit_logs")
    op.drop_table("auth_tokens")
    op.drop_table("refresh_sessions")
    with op.batch_alter_table("media") as b:
        b.drop_column("thumb_name")
        b.drop_column("alt_text")
        b.drop_column("public_id")
    with op.batch_alter_table("plans") as b:
        b.drop_column("is_active")
    with op.batch_alter_table("users") as b:
        b.drop_column("email_notifications")
        b.drop_column("totp_recovery_hashes")
        b.drop_column("totp_enabled")
        b.drop_column("totp_secret_enc")
        b.drop_column("locked_until")
        b.drop_column("failed_login_count")
        b.drop_column("last_auth_at")
        b.drop_column("last_login_at")
        b.drop_column("email_verified_at")
        b.drop_column("must_change_password")
