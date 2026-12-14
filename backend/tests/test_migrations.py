import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Ensure app imports do not touch the real database (conftest may already
# have set these; setdefault keeps the shared test engine consistent).
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/shared.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only")

from app.migrate import run_migrations  # noqa: E402  (Wave 1: Alembic replaces migrations.py)
from sqlalchemy import create_engine, inspect, text  # noqa: E402


def _old_engine(with_usd_column: bool):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}")
    usd = ", price_usd INTEGER DEFAULT 0" if with_usd_column else ""
    with engine.begin() as conn:
        conn.execute(text(f"CREATE TABLE plans (id INTEGER PRIMARY KEY, name VARCHAR(80), price_bdt INTEGER{usd})"))
        conn.execute(text("INSERT INTO plans VALUES (1, 'Free', 0" + (", 0" if with_usd_column else "") + ")"))
        conn.execute(text("INSERT INTO plans VALUES (2, 'Pro', 499" + (", 0" if with_usd_column else "") + ")"))
        conn.execute(text("INSERT INTO plans VALUES (3, 'Business', 1499" + (", 0" if with_usd_column else "") + ")"))
        conn.execute(text("CREATE TABLE sites (id INTEGER PRIMARY KEY, name VARCHAR(160), subdomain VARCHAR(120))"))
    return engine


def test_migration_adds_price_usd_and_backfills():
    engine = _old_engine(with_usd_column=False)
    run_migrations(engine)
    insp = inspect(engine)
    cols = {c["name"] for c in insp.get_columns("plans")}
    assert "price_usd" in cols
    with engine.connect() as conn:
        rows = {r[0]: r[1] for r in conn.execute(text("SELECT name, price_usd FROM plans"))}
    assert rows == {"Free": 0, "Pro": 900, "Business": 2500}


def test_migration_backfills_zero_prices_without_touching_free():
    engine = _old_engine(with_usd_column=True)
    run_migrations(engine)
    with engine.connect() as conn:
        rows = {r[0]: r[1] for r in conn.execute(text("SELECT name, price_usd FROM plans"))}
    assert rows == {"Free": 0, "Pro": 900, "Business": 2500}
    # Idempotent: second run keeps values.
    run_migrations(engine)
    with engine.connect() as conn:
        rows2 = {r[0]: r[1] for r in conn.execute(text("SELECT name, price_usd FROM plans"))}
    assert rows2 == rows


def test_migration_adds_phase3_columns_and_tables():
    engine = _old_engine(with_usd_column=True)
    run_migrations(engine)
    insp = inspect(engine)
    site_cols = {c["name"] for c in insp.get_columns("sites")}
    assert {"source_lang", "translations"} <= site_cols
    assert {"translations", "contact_messages"} <= set(insp.get_table_names())
