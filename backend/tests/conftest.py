import os
import tempfile

# Legacy shared test DB (existing test modules import app.main directly and
# rely on env being set before first import). New Wave-1+ tests use the
# isolated fixtures below instead of this shared engine.
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only-long-enough-32chars")
# Non-default bootstrap password for the shared legacy test DB, so seeded
# admins are not forced into must_change_password during the suite.
os.environ.setdefault("BOOTSTRAP_ADMIN_PASSWORD", "AdminPass123!")
os.environ.setdefault("SSLCOMMERZ_STORE_ID", "test_store")
os.environ.setdefault("SSLCOMMERZ_STORE_PASSWORD", "test_pass")
os.environ.setdefault("SSLCOMMERZ_SANDBOX", "true")
os.environ.setdefault("STRIPE_SECRET_KEY", "sk_test_fake")
os.environ.setdefault("STRIPE_WEBHOOK_SECRET", "whsec_fake")
os.environ.setdefault("STRIPE_PUBLISHABLE_KEY", "pk_test_fake")

import re  # noqa: E402

import pytest  # noqa: E402


def verify_registered_user(client, application, email):
    """Consume the dev-outbox verification email for `email` (Wave 2)."""
    outbox = getattr(application.state, "dev_outbox", [])
    for entry in reversed(outbox):
        if entry.get("to") == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry.get("body") or "")
            if m:
                r = client.post("/api/auth/verify-email", json={"token": m.group(1)})
                assert r.status_code == 200, r.text
                return
    raise AssertionError(f"no verification email captured for {email}")


@pytest.fixture()
def isolated_settings(tmp_path):
    from app.config import Settings

    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'iso.db').as_posix()}",
        jwt_secret="isolated-test-secret-key-that-is-long-enough-123456",
        publish_dir=tmp_path / "published",
        bootstrap_admin_password="AdminPass123!",
        app_env="development",
        auto_migrate=True,
        scheduler_enabled=False,
    )


@pytest.fixture()
def make_client(isolated_settings):
    """Factory: build a fresh app+engine+DB per call (test isolation)."""
    from app.main import create_app, init_db_for
    from fastapi.testclient import TestClient

    counter = {"n": 0}

    def factory(settings=None):
        s = settings or isolated_settings
        application = create_app(s)
        init_db_for(s, application.state.engine, application.state.session_factory)
        return TestClient(application, raise_server_exceptions=False), application

    factory.counter = counter
    return factory


@pytest.fixture()
def isolated_client(make_client):
    client, _app = make_client()
    return client
