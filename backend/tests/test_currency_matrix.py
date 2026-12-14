import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only")
os.environ.setdefault("SSLCOMMERZ_STORE_ID", "test_store")
os.environ.setdefault("SSLCOMMERZ_STORE_PASSWORD", "test_pass")
os.environ.setdefault("SSLCOMMERZ_SANDBOX", "true")
os.environ.setdefault("STRIPE_SECRET_KEY", "sk_test_fake")
os.environ.setdefault("STRIPE_WEBHOOK_SECRET", "whsec_fake")

from app.main import app, format_amount, init_db  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

init_db()
client = TestClient(app)
from conftest import verify_registered_user


def auth():
    email = f"matrix-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Matrix User", "email": email, "password": "Password123!"})
    verify_registered_user(client, app, email)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def pro_id():
    return [p for p in client.get("/api/plans").json() if p["name"] == "Pro"][0]["id"]


def test_stripe_usd_payload_amount_is_cents(monkeypatch):
    import stripe

    captured = {}

    class MockSession:
        id = "cs_matrix_1"
        url = "https://checkout.stripe.com/test"

    def mock_create(*args, **kwargs):
        captured.update(kwargs)
        return MockSession()

    monkeypatch.setattr(stripe.checkout.Session, "create", mock_create)
    r = client.post("/api/payments/checkout", headers=auth(),
                    json={"plan_id": pro_id(), "gateway": "stripe", "currency": "USD"})
    assert r.status_code == 200, r.text
    price_data = captured["line_items"][0]["price_data"]
    assert price_data["currency"] == "usd"
    assert price_data["unit_amount"] == 900  # $9.00 in cents, not 499


def test_sslcommerz_bdt_payload_amount_is_major_units(monkeypatch):
    import httpx

    captured = {}

    class MockResponse:
        status_code = 200
        text = '{"status":"SUCCESS"}'

        def json(self):
            return {"status": "SUCCESS", "GatewayPageURL": "https://sandbox.sslcommerz.com/pay/x"}

    def mock_post(url, data=None, **kwargs):
        captured.update(data or {})
        return MockResponse()

    monkeypatch.setattr(httpx, "post", mock_post)
    r = client.post("/api/payments/checkout", headers=auth(),
                    json={"plan_id": pro_id(), "gateway": "sslcommerz", "currency": "BDT"})
    assert r.status_code == 200, r.text
    assert captured["total_amount"] == 499.0  # ৳499 major units, not 4.99
    assert captured["currency"] == "BDT"


def test_stripe_bdt_is_rejected():
    r = client.post("/api/payments/checkout", headers=auth(),
                    json={"plan_id": pro_id(), "gateway": "stripe", "currency": "BDT"})
    assert r.status_code == 400, r.text
    assert "USD" in r.text


def test_sslcommerz_usd_is_rejected():
    r = client.post("/api/payments/checkout", headers=auth(),
                    json={"plan_id": pro_id(), "gateway": "sslcommerz", "currency": "USD"})
    assert r.status_code == 400, r.text
    assert "BDT" in r.text


def test_format_amount_by_currency():
    assert format_amount(499, "BDT") == "৳499"
    assert format_amount(1499, "BDT") == "৳1,499"
    assert format_amount(900, "USD") == "$9.00"
    assert format_amount(2500, "USD") == "$25.00"


def test_invoice_list_includes_plan_name_and_display(monkeypatch):
    import stripe

    h = auth()
    user_id = client.get("/api/auth/me", headers=h).json()["id"]
    session_id = f"cs_inv_{uuid.uuid4().hex[:12]}"

    class MockSession:
        id = session_id
        url = "https://checkout.stripe.com/test"

    class MockObj:
        id = session_id
        metadata = {"user_id": str(user_id), "plan_id": str(pro_id())}

    class MockData:
        object = MockObj()

    MockEvent = type("MockEvent", (), {"id": f"evt_inv_{uuid.uuid4().hex[:8]}",
                                       "type": "checkout.session.completed", "data": MockData()})

    monkeypatch.setattr(stripe.checkout.Session, "create", lambda *a, **k: MockSession())
    monkeypatch.setattr(stripe.Webhook, "construct_event", lambda *a, **k: MockEvent)

    r = client.post("/api/payments/checkout", headers=h,
                    json={"plan_id": pro_id(), "gateway": "stripe", "currency": "USD"})
    assert r.status_code == 200, r.text
    client.post("/api/payments/webhook/stripe", headers={"stripe-signature": "sig"}, content=b"{}")

    inv = client.get("/api/payments/invoices", headers=h).json()
    assert len(inv) == 1
    assert inv[0]["plan_name"] == "Pro"
    assert inv[0]["amount"] == 900
    assert inv[0]["amount_display"] == "$9.00"


def test_site_url_uses_served_route():
    h = auth()
    sub = f"urltest-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={"name": "URL Test", "subdomain": sub})
    assert r.status_code == 200, r.text
    assert r.json()["url"].endswith(f"/site/{sub}/")
    assert sub + "." not in r.json()["url"].split("/site/")[0] or "/site/" in r.json()["url"]
