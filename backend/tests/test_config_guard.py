import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DATABASE_URL", "sqlite:///./oxycarebd.db")
if not os.environ.get("JWT_SECRET"):
    pass

import pytest  # noqa: E402

from app import config  # noqa: E402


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
