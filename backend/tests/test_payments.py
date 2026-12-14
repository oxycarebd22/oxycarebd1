import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test_pay.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published_pay")
os.environ.setdefault("JWT_SECRET", "test-secret-for-payment-pytest")
os.environ.setdefault("SSLCOMMERZ_STORE_ID", "test_store")
os.environ.setdefault("SSLCOMMERZ_STORE_PASSWORD", "test_pass")
os.environ.setdefault("SSLCOMMERZ_SANDBOX", "true")
os.environ.setdefault("STRIPE_SECRET_KEY", "sk_test_fake")
os.environ.setdefault("STRIPE_WEBHOOK_SECRET", "whsec_fake")
os.environ.setdefault("STRIPE_PUBLISHABLE_KEY", "pk_test_fake")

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


def login(email, pw="AdminPass123!"):
    r = client.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_plans_include_usd():
    plans = client.get("/api/plans").json()
    assert len(plans) == 3
    free = [p for p in plans if p["name"] == "Free"][0]
    pro = [p for p in plans if p["name"] == "Pro"][0]
    biz = [p for p in plans if p["name"] == "Business"][0]
    assert free["price_bdt"] == 0 and free["price_usd"] == 0
    assert pro["price_bdt"] == 499 and pro["price_usd"] == 900
    assert biz["price_bdt"] == 1499 and biz["price_usd"] == 2500


def test_checkout_requires_login():
    r = client.post("/api/payments/checkout", json={"plan_id": 2, "gateway": "stripe", "currency": "USD"})
    assert r.status_code == 401


def test_checkout_free_plan_rejected():
    h = auth("pay1@example.com", "Password123!")
    r = client.post("/api/payments/checkout", headers=h, json={"plan_id": 1, "gateway": "stripe", "currency": "USD"})
    assert r.status_code == 400


def test_checkout_invalid_gateway():
    h = auth("pay2@example.com", "Password123!")
    r = client.post("/api/payments/checkout", headers=h, json={"plan_id": 2, "gateway": "unknown", "currency": "USD"})
    assert r.status_code == 400


def test_checkout_stripe_configured(monkeypatch):
    """Test Stripe checkout creates session (mocked)."""
    import stripe
    
    class MockSession:
        id = "cs_test_123"
        url = "https://checkout.stripe.com/test"
    
    def mock_create(*args, **kwargs):
        return MockSession()
    
    monkeypatch.setattr(stripe.checkout.Session, "create", mock_create)
    
    h = auth("pay3@example.com", "Password123!")
    r = client.post("/api/payments/checkout", headers=h, json={"plan_id": 2, "gateway": "stripe", "currency": "USD"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["gateway"] == "stripe"
    assert "session_url" in data
    assert "session_id" in data


def test_checkout_sslcommerz_configured(monkeypatch):
    """Test SSLCommerz checkout creates session (mocked)."""
    import httpx
    
    class MockResponse:
        status_code = 200
        def json(self):
            return {"status": "SUCCESS", "GatewayPageURL": "https://sandbox.sslcommerz.com/pay/abc123"}
        text = '{"status": "SUCCESS"}'
    
    def mock_post(*args, **kwargs):
        return MockResponse()
    
    monkeypatch.setattr(httpx, "post", mock_post)
    
    h = auth("pay4@example.com", "Password123!")
    r = client.post("/api/payments/checkout", headers=h, json={"plan_id": 2, "gateway": "sslcommerz", "currency": "BDT"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["gateway"] == "sslcommerz"
    assert "session_url" in data
    assert "session_id" in data


def test_stripe_webhook_idempotent(monkeypatch):
    import uuid

    import stripe
    
    h = auth("pay5@example.com", "Password123!")
    user = client.get("/api/auth/me", headers=h).json()
    user_id = user["id"]
    session_id = f"cs_test_{uuid.uuid4().hex[:12]}"
    
    class MockSessionObj:
        id = session_id
        metadata = {"user_id": str(user_id), "plan_id": "2"}
    
    class MockData:
        object = MockSessionObj()
    
    MockEvent = type("MockEvent", (), {
        "id": f"evt_test_{uuid.uuid4().hex[:8]}",
        "type": "checkout.session.completed",
        "data": MockData()
    })
    
    def mock_construct_event(*args, **kwargs):
        return MockEvent
    
    monkeypatch.setattr(stripe.Webhook, "construct_event", mock_construct_event)
    
    # Create a payment session first (matching the mock session ID)
    from app.database import SessionLocal
    from app.models import PaymentSession
    db = SessionLocal()
    ps = PaymentSession(
        user_id=user_id, plan_id=2, gateway="stripe",
        session_id=session_id, amount=900, currency="USD", status="initiated"
    )
    db.add(ps); db.commit(); db.close()
    
    # First webhook call
    r1 = client.post("/api/payments/webhook/stripe", 
                     headers={"stripe-signature": "sig"}, 
                     content=b"{}")
    assert r1.status_code == 200
    
    # Second webhook call (should be idempotent)
    r2 = client.post("/api/payments/webhook/stripe", 
                     headers={"stripe-signature": "sig"}, 
                     content=b"{}")
    assert r2.status_code == 200
    assert r2.json()["status"] == "already_processed"
    
    # Verify user plan was upgraded
    me = client.get("/api/auth/me", headers=h).json()
    assert me["plan_id"] == 2


def test_sslcommerz_webhook_idempotent(monkeypatch):
    import httpx
    
    class MockVerifyResponse:
        def json(self):
            return {"status": "VALID", "tran_id": "OXC_1_2_abc123"}
    
    def mock_post(*args, **kwargs):
        return MockVerifyResponse()
    
    monkeypatch.setattr(httpx, "post", mock_post)
    
    h = auth("pay6@example.com", "Password123!")
    user = client.get("/api/auth/me", headers=h).json()
    user_id = user["id"]
    
    # Create a payment session first
    from app.database import SessionLocal
    from app.models import PaymentSession
    db = SessionLocal()
    ps = PaymentSession(
        user_id=user_id, plan_id=2, gateway="sslcommerz",
        session_id="OXC_1_2_abc123", amount=499, currency="BDT", status="initiated"
    )
    db.add(ps); db.commit(); db.close()
    
    # First webhook call
    r1 = client.post("/api/payments/webhook/sslcommerz", 
                     data={"tran_id": "OXC_1_2_abc123", "val_id": "VAL_123", "status": "VALID"})
    assert r1.status_code == 200
    
    # Second webhook call (should be idempotent)
    r2 = client.post("/api/payments/webhook/sslcommerz", 
                     data={"tran_id": "OXC_1_2_abc123", "val_id": "VAL_123", "status": "VALID"})
    assert r2.status_code == 200
    assert r2.json()["status"] == "already_processed"
    
    # Verify user plan was upgraded
    me = client.get("/api/auth/me", headers=h).json()
    assert me["plan_id"] == 2


def test_invoice_list_after_payment(monkeypatch):
    import uuid

    import stripe
    
    h = auth("pay7@example.com", "Password123!")
    user = client.get("/api/auth/me", headers=h).json()
    user_id = user["id"]
    session_id = f"cs_test_{uuid.uuid4().hex[:12]}"
    
    class MockSession:
        id = session_id
        url = "https://checkout.stripe.com/test"
    
    class MockSessionObj:
        id = session_id
        metadata = {"user_id": str(user_id), "plan_id": "2"}
    
    class MockData:
        object = MockSessionObj()
    
    MockEvent = type("MockEvent", (), {
        "id": f"evt_test_{uuid.uuid4().hex[:8]}",
        "type": "checkout.session.completed",
        "data": MockData()
    })
    
    def mock_create(*args, **kwargs):
        return MockSession()
    
    def mock_construct_event(*args, **kwargs):
        return MockEvent
    
    monkeypatch.setattr(stripe.checkout.Session, "create", mock_create)
    monkeypatch.setattr(stripe.Webhook, "construct_event", mock_construct_event)
    
    # Create checkout (this will create the PaymentSession)
    r = client.post("/api/payments/checkout", headers=h, json={"plan_id": 2, "gateway": "stripe", "currency": "USD"})
    assert r.status_code == 200
    
    # Trigger webhook
    client.post("/api/payments/webhook/stripe", headers={"stripe-signature": "sig"}, content=b"{}")
    
    # List invoices
    inv = client.get("/api/payments/invoices", headers=h).json()
    assert len(inv) == 1
    assert inv[0]["plan_id"] == 2
    assert inv[0]["status"] == "paid"
    assert inv[0]["currency"] == "USD"


def test_expire_check_downgrades():
    from datetime import timedelta

    from app.database import SessionLocal
    from app.main import utcnow
    from app.models import Plan, Subscription, User
    
    h = auth("pay8@example.com", "Password123!")
    user = client.get("/api/auth/me", headers=h).json()
    
    # Create expired subscription
    db = SessionLocal()
    pro = db.query(Plan).filter(Plan.name == "Pro").first()
    free = db.query(Plan).filter(Plan.name == "Free").first()
    pro_id = pro.id
    free_id = free.id
    sub = Subscription(
        user_id=user["id"], plan_id=pro_id, gateway="stripe",
        status="active",
        current_period_start=utcnow() - timedelta(days=40),
        current_period_end=utcnow() - timedelta(days=10),
    )
    db.add(sub)
    # Also set user plan to Pro
    u = db.get(User, user["id"])
    u.plan_id = pro_id
    db.commit()
    db.close()
    
    # Verify user is on Pro
    me = client.get("/api/auth/me", headers=h).json()
    assert me["plan_id"] == pro_id
    
    # Run expire check (admin)
    admin = login("admin@oxycarebd.local")
    r = client.post("/api/admin/subscriptions/expire-check", headers=admin)
    assert r.status_code == 200
    assert r.json()["downgraded"] == 1
    
    # Verify user downgraded to Free
    me = client.get("/api/auth/me", headers=h).json()
    assert me["plan_id"] == free_id
