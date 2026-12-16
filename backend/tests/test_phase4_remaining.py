"""Phase 4 remainder (professional upgrade): 4.4 yearly billing, 4.5 distinct
preset themes, 4.6 customer-site logo, 4.3 gallery lightbox."""
import os
import re
import sys
import uuid
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
    "0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082")


def _register(client, application):
    email = f"p4-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "P4 User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _admin(client):
    r = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _pro(client):
    return [p for p in client.get("/api/plans").json() if p["name"] == "Pro"][0]


def _make_site(client, h, template="business"):
    sub = f"p4-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "P4 Site", "subdomain": sub, "template": template,
        "title": "P4 Title", "hero_text": "P4 hero words"})
    assert r.status_code == 200, r.text
    return r.json()["id"], sub


def _upload(client, h, name="pic.png"):
    up = client.post("/api/media", headers=h, files={"file": (name, PNG, "image/png")})
    assert up.status_code == 200, up.text
    return up.json()


# --- Phase 4.4 yearly billing ---

def test_plans_list_includes_yearly_prices(make_client):
    client, _app = make_client()
    pro = _pro(client)
    assert pro["price_bdt"] == 499 and pro["price_bdt_yearly"] == 4990
    assert pro["price_usd"] == 900 and pro["price_usd_yearly"] == 9000


def test_yearly_manual_order_verify_invoice_and_period(make_client):
    client, application = make_client()
    h = _register(client, application)
    admin = _admin(client)
    pro = _pro(client)

    o = client.post("/api/payments/manual-orders", headers=h, json={
        "plan_id": pro["id"], "txn_id": "P4YEAR1", "period": "yearly"})
    assert o.status_code == 200, o.text
    assert o.json()["amount_bdt"] == 4990 and o.json()["period"] == "yearly"

    v = client.post(f"/api/admin/payments/{o.json()['id']}/verify", headers=admin)
    assert v.status_code == 200, v.text

    invs = client.get("/api/invoices", headers=h).json()
    assert len(invs) == 1
    assert invs[0]["amount"] == 4990 and invs[0]["amount_minor"] == 499000
    assert invs[0]["period"] == "yearly"
    assert invs[0]["printable"]["period"] == "yearly"

    from app.models import Subscription

    db = application.state.session_factory()
    try:
        sub = db.query(Subscription).one()
        assert sub.period == "yearly"
        days = (sub.current_period_end - sub.current_period_start).days
        assert days == 365
    finally:
        db.close()


def test_entitlement_source_is_subscription_and_admin_update_syncs(make_client):
    client, application = make_client()
    _register(client, application)
    admin = _admin(client)
    plans = client.get("/api/plans").json()
    pro = next(p for p in plans if p["name"] == "Pro")
    business = next(p for p in plans if p["name"] == "Business")
    free = next(p for p in plans if p["name"] == "Free")

    from app.models import Subscription, User, utcnow
    from app.services.plans import effective_plan

    db = application.state.session_factory()
    try:
        user = db.query(User).filter(User.email != "admin@oxycarebd.local").first()
        assert user is not None
        user_id = user.id
        user.plan_id = free["id"]
        sub = Subscription(
            user_id=user.id,
            plan_id=business["id"],
            gateway="manual",
            status="active",
            current_period_end=utcnow() + timedelta(days=30),
        )
        db.add(sub)
        db.commit()
        db.refresh(user)
        assert effective_plan(db, user).name == "Business"
    finally:
        db.close()

    response = client.patch(
        f"/api/admin/users/{user_id}",
        headers=admin,
        json={"plan_id": pro["id"]},
    )
    assert response.status_code == 200, response.text

    db = application.state.session_factory()
    try:
        user = db.get(User, user_id)
        sub = db.query(Subscription).filter(Subscription.user_id == user_id).one()
        assert user.plan_id == pro["id"]
        assert sub.plan_id == pro["id"]
        assert sub.status == "active"
    finally:
        db.close()


def test_monthly_is_default_period(make_client):
    client, application = make_client()
    h = _register(client, application)
    admin = _admin(client)
    pro = _pro(client)
    o = client.post("/api/payments/manual-orders", headers=h, json={
        "plan_id": pro["id"], "txn_id": "P4MON1"})
    assert o.json()["amount_bdt"] == 499 and o.json()["period"] == "monthly"
    assert client.post(f"/api/admin/payments/{o.json()['id']}/verify", headers=admin).status_code == 200
    from app.models import Subscription

    db = application.state.session_factory()
    try:
        sub = db.query(Subscription).one()
        assert sub.period == "monthly"
        assert (sub.current_period_end - sub.current_period_start).days == 30
    finally:
        db.close()


def test_invalid_period_rejected(make_client):
    client, application = make_client()
    h = _register(client, application)
    pro = _pro(client)
    r = client.post("/api/payments/manual-orders", headers=h, json={
        "plan_id": pro["id"], "txn_id": "P4BAD1", "period": "weekly"})
    assert r.status_code == 400, r.text
    r = client.post("/api/payments/checkout", headers=h, json={
        "plan_id": pro["id"], "gateway": "stripe", "currency": "USD", "period": "weekly"})
    assert r.status_code == 400, r.text


def test_yearly_stripe_checkout_amount_and_metadata(make_client, monkeypatch):
    client, application = make_client()
    h = _register(client, application)
    pro = _pro(client)
    captured = {}

    class MockSession:
        id = "cs_p4_yearly"
        url = "https://checkout.stripe.com/test"

    def mock_create(*args, **kwargs):
        captured.update(kwargs)
        return MockSession()

    import app.config as config
    import stripe

    monkeypatch.setattr(config, "STRIPE_SECRET_KEY", "sk_test_fake")
    monkeypatch.setattr(stripe.checkout.Session, "create", mock_create)
    r = client.post("/api/payments/checkout", headers=h, json={
        "plan_id": pro["id"], "gateway": "stripe", "currency": "USD", "period": "yearly"})
    assert r.status_code == 200, r.text
    assert r.json()["period"] == "yearly"
    price_data = captured["line_items"][0]["price_data"]
    assert price_data["unit_amount"] == 9000  # $90.00 yearly, not $9.00
    assert "Yearly" in price_data["product_data"]["name"]
    assert captured["metadata"]["period"] == "yearly"


def test_yearly_sslcommerz_amount_is_major_units(make_client, monkeypatch):
    client, application = make_client()
    h = _register(client, application)
    pro = _pro(client)
    captured = {}

    class MockResponse:
        status_code = 200
        text = '{"status":"SUCCESS"}'

        def json(self):
            return {"status": "SUCCESS", "GatewayPageURL": "https://sandbox.sslcommerz.com/pay/x"}

    def mock_post(url, data=None, **kwargs):
        captured.update(data or {})
        return MockResponse()

    # Isolated app: gateway keys come from env like the shared suite.
    monkeypatch.setenv("SSLCOMMERZ_STORE_ID", "test_store")
    monkeypatch.setenv("SSLCOMMERZ_STORE_PASSWORD", "test_pass")
    import app.config as config

    monkeypatch.setattr(config, "SSLCOMMERZ_STORE_ID", "test_store")
    monkeypatch.setattr(config, "SSLCOMMERZ_STORE_PASSWORD", "test_pass")
    import httpx

    monkeypatch.setattr(httpx, "post", mock_post)
    r = client.post("/api/payments/checkout", headers=h, json={
        "plan_id": pro["id"], "gateway": "sslcommerz", "currency": "BDT", "period": "yearly"})
    assert r.status_code == 200, r.text
    assert captured["total_amount"] == 4990.0
    assert "Yearly" in captured["product_name"]


# --- Phase 4.5 distinct preset themes ---

def test_variant_presets_have_distinct_themes(make_client):
    client, application = make_client()
    themes = {}
    for preset, tpl in [("business-clinic", "business"), ("portfolio-bold", "portfolio"),
                        ("shop-fashion", "shop"), ("landing-waitlist", "landing")]:
        h = _register(client, application)  # fresh user: Free plan allows 1 site
        sid, _sub = _make_site(client, h, template=tpl)
        r = client.post(f"/api/sites/{sid}/content/initialize", headers=h, json={"preset": preset})
        assert r.status_code == 200, r.text
        themes[preset] = r.json()["draft"]["content"]["theme"]
    assert themes["business-clinic"]["hero_style"] == "left"
    assert themes["business-clinic"]["brand"] == "#0284c7"
    assert themes["portfolio-bold"]["hero_style"] == "dark"
    assert themes["portfolio-bold"]["brand"] == "#7c3aed"
    assert themes["shop-fashion"]["hero_style"] == "minimal"
    assert themes["shop-fashion"]["brand"] == "#be185d"
    assert themes["landing-waitlist"]["hero_style"] == "dark"
    assert themes["landing-waitlist"]["brand"] == "#0f766e"
    # All four variant signatures differ from each other.
    sigs = {(t["brand"], t.get("hero_style"), t.get("radius")) for t in themes.values()}
    assert len(sigs) == 4


def test_hero_style_validation_and_render(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, _sub = _make_site(client, h)

    def put(content):
        return client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": content})

    bad = put({"theme": {"hero_style": "sparkly"}, "pages": [
        {"slug": "home", "title": "H", "sections": []}]})
    assert bad.status_code == 422, bad.text

    ok = put({"theme": {"hero_style": "dark"}, "pages": [
        {"slug": "home", "title": "H", "sections": [
            {"type": "hero", "visible": True, "props": {"title": "T", "text": "x"}}]}]})
    assert ok.status_code == 200, ok.text
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    _sid, sub = sid, client.get("/api/sites", headers=h).json()[0]["subdomain"]
    page = client.get(f"/site/{sub}/").text
    assert "#0f172a" in page  # dark hero band


# --- Phase 4.6 customer-site logo ---

def test_theme_logo_renders_with_alt_and_ownership(make_client):
    client, application = make_client()
    h = _register(client, application)
    other = _register(client, application)
    sid, sub = _make_site(client, h)
    logo = _upload(client, h, "logo.png")
    foreign = _upload(client, other, "foreign.png")

    draft = client.post(f"/api/sites/{sid}/content/initialize", headers=h).json()["draft"]["content"]
    # Another user's media as logo -> 404.
    draft["theme"]["logo_image_id"] = foreign["id"]
    assert client.put(f"/api/sites/{sid}/draft", headers=h,
                    json={"content": draft}).status_code == 404
    # Own logo accepted, published with enforced alt text (site title).
    draft["theme"]["logo_image_id"] = logo["id"]
    assert client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": draft}).status_code == 200
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    page = client.get(f"/site/{sub}/").text
    assert 'class="site-logo"' in page
    assert f'src="/media/{logo["public_id"]}"' in page
    assert 'alt="P4 Title"' in page


def test_legacy_logo_field_renders(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h, template="business")
    logo = _upload(client, h, "logo.png")

    r = client.put(f"/api/sites/{sid}", headers=h, json={"logo_image_id": logo["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["logo_image_id"] == logo["id"]
    # Foreign logo rejected on the legacy update path too.
    other = _register(client, application)
    foreign = _upload(client, other, "foreign.png")
    assert client.put(f"/api/sites/{sid}", headers=h,
                    json={"logo_image_id": foreign["id"]}).status_code == 404
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    page = client.get(f"/site/{sub}/").text
    assert 'class="site-logo"' in page
    assert f'/media/{logo["public_id"]}' in page


# --- Phase 4.3 remainder: gallery lightbox ---

def test_gallery_lightbox_markup(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h, template="portfolio")
    img = _upload(client, h, "shot.png")

    draft = client.post(f"/api/sites/{sid}/content/initialize", headers=h,
                        json={"preset": "portfolio-bold"}).json()["draft"]["content"]
    for sec in draft["pages"][0]["sections"]:
        if sec["type"] == "gallery":
            sec["props"]["items"] = [
                {"title": "My Work", "text": "Shot", "image_id": img["id"]}]
    assert client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": draft}).status_code == 200
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    page = client.get(f"/site/{sub}/").text
    assert 'class="gal-open"' in page
    assert f'data-full="/media/{img["public_id"]}"' in page
    assert 'class="gal-dialog"' in page
    assert "/assets/js/gallery-lightbox.js" in page
    # The lightbox script itself is a static asset.
    js = client.get("/assets/js/gallery-lightbox.js")
    assert js.status_code == 200 and "showModal" in js.text
