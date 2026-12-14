import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import (
    config,  # noqa: E402
    models,  # noqa: E402,F401
)
from app.database import Base  # noqa: E402

config_file = context.config
if config_file.config_file_name is not None:
    try:
        fileConfig(config_file.config_file_name, disable_existing_loggers=False)
    except Exception:
        pass

target_metadata = Base.metadata
url = (
    config_file.attributes.get("sqlalchemy.url")
    or config_file.get_main_option("sqlalchemy.url")
    or config.DATABASE_URL
)
if url and url.startswith("sqlite") and "check_same_thread" not in url:
    pass  # connect_args handled below for online mode


def run_migrations_offline() -> None:
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    cfg = config_file.get_section(config_file.config_ini_section, {}) or {}
    cfg = dict(cfg)
    cfg["sqlalchemy.url"] = url
    connect_args = {"check_same_thread": False} if str(url).startswith("sqlite") else {}
    connectable = engine_from_config(cfg, prefix="sqlalchemy.", poolclass=pool.NullPool, connect_args=connect_args)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
