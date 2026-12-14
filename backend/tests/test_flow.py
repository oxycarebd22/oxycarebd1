import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only")

from app.main import app, init_db  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

init_db()
client = TestClient(app)
from conftest import verify_registered_user


def auth(email, password, name="Test User"):
    r = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    verify_registered_user(client, app, email)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_health_and_debug():
    assert client.get("/api/health").json() == {"status": "ok", "database": "ok"}
    # Wave 2.11: debug connections is admin-only now.
    assert client.get("/api/debug/connections").status_code == 401
    login = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    assert login.status_code == 200, login.text
    admin = {"Authorization": f"Bearer {login.json()['token']}"}
    d = client.get("/api/debug/connections", headers=admin).json()
    assert d["database"]["connected"] is True
    assert d["publish_storage"]["connected"] is True


def test_full_flow_register_create_publish_serve():
    h = auth("flow@example.com", "Password123!")
    assert client.get("/api/auth/me", headers=h).json()["role"] == "user"

    r = client.post("/api/sites", headers=h, json={
        "name": "My Shop", "subdomain": "my-shop-test", "title": "My Shop", "hero_text": "Best products"})
    assert r.status_code == 200, r.text
    site_id = r.json()["id"]

    r = client.post(f"/api/sites/{site_id}/publish", headers=h)
    assert r.json()["status"] == "published"

    page = client.get("/site/my-shop-test/")
    assert page.status_code == 200
    assert "My Shop" in page.text


def test_user_cannot_access_admin():
    h = auth("user2@example.com", "Password123!")
    assert client.get("/api/admin/users", headers=h).status_code == 403
    assert client.get("/api/employee/dashboard", headers=h).status_code == 403


def test_bootstrap_admin_can_verify_payment():
    r = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    assert r.status_code == 200, r.text
    admin = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/api/admin/users", headers=admin).status_code == 200

    plans = client.get("/api/plans").json()
    pro = [p for p in plans if p["name"] == "Pro"][0]

    h = auth("buyer@example.com", "Password123!")
    o = client.post("/api/payments/manual-orders", headers=h,
                    json={"plan_id": pro["id"], "txn_id": "BKASH123"})
    assert o.json()["status"] == "pending"
    v = client.post(f"/api/admin/payments/{o.json()['id']}/verify", headers=admin)
    assert v.json()["status"] == "verified"
    assert v.json()["user_plan_id"] == pro["id"]
