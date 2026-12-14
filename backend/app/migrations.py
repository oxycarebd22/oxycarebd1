"""Tiny idempotent schema migrations (no Alembic, by design for this task).

`run_migrations(engine)` adds missing columns on existing tables for both
SQLite and PostgreSQL using `sqlalchemy.inspect`, backfills plan USD prices,
and ensures the Phase 3/4 tables exist. Safe to run on every startup.
"""
from sqlalchemy import inspect, text

# (table, column, ColumnType spec) — DDL type fragment works on SQLite + Postgres.
_ADD_COLUMNS = [
    ("plans", "price_usd", "INTEGER DEFAULT 0"),
    ("sites", "source_lang", "VARCHAR(5) DEFAULT 'en'"),
    ("sites", "translations", "TEXT DEFAULT '{}'"),
]

# Backfill USD prices (cents) where a pre-existing database has 0.
# Never touches Free (and never overwrites a non-zero price).
_PRICE_BACKFILL = [
    ("Pro", 900),
    ("Business", 2500),
]


def _add_missing_columns(engine, insp, table_names):
    dialect = engine.dialect.name
    for table, column, type_spec in _ADD_COLUMNS:
        if table not in table_names:
            continue
        existing = {c["name"] for c in insp.get_columns(table)}
        if column in existing:
            continue
        ddl = f"ALTER TABLE {table} ADD COLUMN {column} {type_spec}"
        # SQLite rejects NOT NULL without a non-null default; our specs all
        # carry defaults, so the same DDL is valid on both dialects.
        with engine.begin() as conn:
            conn.execute(text(ddl))
        _ = dialect  # same DDL for both; kept for clarity/debugging


def _backfill_plan_prices(engine, table_names):
    if "plans" not in table_names:
        return
    insp = inspect(engine)
    cols = {c["name"] for c in insp.get_columns("plans")}
    if "price_usd" not in cols:
        return
    with engine.begin() as conn:
        for name, cents in _PRICE_BACKFILL:
            conn.execute(
                text(
                    "UPDATE plans SET price_usd = :cents "
                    "WHERE name = :name AND (price_usd IS NULL OR price_usd = 0)"
                ),
                {"cents": cents, "name": name},
            )


def _ensure_phase_tables(engine):
    """Create translations / contact_messages if missing (checkfirst)."""
    from .database import Base
    from . import models  # noqa: F401  (registers the tables on Base)

    tables = [
        Base.metadata.tables["translations"],
        Base.metadata.tables["contact_messages"],
    ]
    Base.metadata.create_all(bind=engine, tables=tables, checkfirst=True)


def run_migrations(engine) -> None:
    insp = inspect(engine)
    table_names = set(insp.get_table_names())
    _add_missing_columns(engine, insp, table_names)
    _backfill_plan_prices(engine, insp.get_table_names())
    _ensure_phase_tables(engine)
