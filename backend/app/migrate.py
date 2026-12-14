"""Alembic runner: backup -> upgrade head (Wave 1.3).

Existing create_all databases reach head through the idempotent baseline
revision (stamp-equivalent); empty databases get all tables from the
baseline. SQLite files are copied to `<dbdir>/backups/<name>-<ts>.db`
(newest 5 kept) before every upgrade.
"""
import shutil
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _alembic_config(database_url: str | None = None):
    from alembic.config import Config

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    if database_url:
        # attributes (not ini) so '%' in Windows paths cannot break
        # configparser interpolation.
        cfg.attributes["sqlalchemy.url"] = database_url
    return cfg


def sqlite_path_from_url(url: str) -> Path | None:
    if not url.startswith("sqlite:///"):
        return None
    rest = url[len("sqlite:///"):]
    if not rest or rest == ":memory:":
        return None
    if rest.startswith("/"):
        return Path(rest)
    return Path(rest)


def backup_sqlite(database_url: str, keep: int = 5) -> Path | None:
    path = sqlite_path_from_url(database_url)
    if path is None or not path.exists():
        return None
    backups = path.parent / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    dest = backups / f"{path.stem}-{stamp}.db"
    shutil.copy2(path, dest)
    files = sorted(backups.glob(f"{path.stem}-*.db"), key=lambda p: p.stat().st_mtime)
    for old in files[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass
    return dest


def _url_of(engine_or_url) -> str:
    if isinstance(engine_or_url, str):
        return engine_or_url
    url = engine_or_url.url
    if url.get_dialect().name == "sqlite" and url.database and url.database != ":memory:":
        return "sqlite:///" + Path(url.database).as_posix()
    return str(url)


def run_migrations(engine_or_url, database_url: str | None = None) -> None:
    """Backwards-compatible entry (was app.migrations.run_migrations)."""
    from alembic import command

    url = database_url or _url_of(engine_or_url)
    backup_sqlite(url)
    command.upgrade(_alembic_config(url), "head")
    if not isinstance(engine_or_url, str):
        try:
            engine_or_url.dispose()
        except Exception:
            pass


def stamp_head(engine_or_url, database_url: str | None = None) -> None:
    from alembic import command

    url = database_url or _url_of(engine_or_url)
    command.stamp(_alembic_config(url), "head")


def downgrade_to(engine_or_url, revision: str, database_url: str | None = None) -> None:
    from alembic import command

    url = database_url or _url_of(engine_or_url)
    command.downgrade(_alembic_config(url), revision)


def upgrade_head(engine_or_url, database_url: str | None = None) -> None:
    run_migrations(engine_or_url, database_url=database_url)
