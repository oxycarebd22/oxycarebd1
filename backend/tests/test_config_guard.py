import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DATABASE_URL", "sqlite:///./oxycarebd.db")
if not os.environ.get("JWT_SECRET"):
    pass

import pytest  # noqa: E402
from app import config  # noqa: E402
from app.config import DEFAULT_ADMIN_PASSWORD, DEFAULT_JWT_SECRET, Settings


def test_production_guard_rejects_default_secrets(monkeypatch):
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "JWT_SECRET", config.DEFAULT_JWT_SECRET)
    monkeypatch.setattr(config, "BOOTSTRAP_ADMIN_PASSWORD", config.DEFAULT_ADMIN_PASSWORD)
    with pytest.raises(RuntimeError, match="production"):
        config.validate_config()


def test_production_guard_rejects_default_admin_password_only(monkeypatch):
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "JWT_SECRET", "a-long-random-production-secret-value")
    monkeypatch.setattr(config, "BOOTSTRAP_ADMIN_PASSWORD", config.DEFAULT_ADMIN_PASSWORD)
    with pytest.raises(RuntimeError):
        config.validate_config()


def test_production_guard_allows_strong_secrets(monkeypatch):
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "JWT_SECRET", "a-long-random-production-secret-value")
    monkeypatch.setattr(config, "BOOTSTRAP_ADMIN_PASSWORD", "a-strong-admin-password")
    config.validate_config()  # must not raise


def test_development_guard_is_noop(monkeypatch):
    monkeypatch.setattr(config, "APP_ENV", "development")
    monkeypatch.setattr(config, "JWT_SECRET", config.DEFAULT_JWT_SECRET)
    monkeypatch.setattr(config, "BOOTSTRAP_ADMIN_PASSWORD", config.DEFAULT_ADMIN_PASSWORD)
    config.validate_config()


def test_relative_sqlite_url_is_normalised_to_absolute():
    url = config._normalize_database_url("sqlite:///./oxycarebd.db")
    assert url.startswith("sqlite:///")
    assert "backend" in url.replace("\\", "/")
    assert "/./" not in url.replace("\\", "/")
    # Absolute URLs are untouched.
    assert config._normalize_database_url("sqlite:////tmp/x.db") == "sqlite:////tmp/x.db"
    assert config._normalize_database_url("sqlite:///C:/tmp/x.db") == "sqlite:///C:/tmp/x.db"


def test_settings_production_guard_rejects_http_scheme(monkeypatch):
    s = Settings(
        app_env="production",
        jwt_secret="a-long-random-production-secret-value",
        bootstrap_admin_password="a-strong-admin-password",
        public_scheme="http",
        scheduler_enabled=True,
    )
    with pytest.raises(RuntimeError, match="PUBLIC_SCHEME"):
        config.validate_config(s)


def test_settings_production_guard_rejects_disabled_scheduler(monkeypatch):
    s = Settings(
        app_env="production",
        jwt_secret="a-long-random-production-secret-value",
        bootstrap_admin_password="a-strong-admin-password",
        public_scheme="https",
        scheduler_enabled=False,
    )
    with pytest.raises(RuntimeError, match="SCHEDULER_ENABLED"):
        config.validate_config(s)


def test_settings_production_guard_allows_strong_config(monkeypatch):
    s = Settings(
        app_env="production",
        jwt_secret="a-long-random-production-secret-value",
        bootstrap_admin_password="a-strong-admin-password",
        public_scheme="https",
        scheduler_enabled=True,
    )
    config.validate_config(s)  # must not raise


def test_settings_development_guard_is_noop(monkeypatch):
    s = Settings(
        app_env="development",
        jwt_secret=DEFAULT_JWT_SECRET,
        bootstrap_admin_password=DEFAULT_ADMIN_PASSWORD,
        public_scheme="http",
        scheduler_enabled=False,
    )
    config.validate_config(s)  # must not raise
