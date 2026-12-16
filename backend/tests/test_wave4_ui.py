"""Wave 4/5 UI + dashboard endpoint tests."""
import dataclasses
import gzip
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

ROOT = Path(__file__).resolve().parents[2]
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
    "0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082")


def _register(client, application, email=None):
    email = email or f"w4-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "W4 User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}, email


def _admin(client):
    r = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_panel_shell_and_routes_json(isolated_client):
    r = isolated_client.get("/app")
    assert r.status_code == 200
    assert 'id="panel-shell"' in r.text and 'id="view-root"' in r.text
    assert "/assets/js/panel/app.js" in r.text
    routes = isolated_client.get("/assets/js/panel/routes.json")
    assert routes.status_code == 200
    import json as _json

    data = _json.loads(routes.text)
    paths = {x["path"] for x in data}
    for expected in ("#/overview", "#/sites/:id/editor", "#/billing", "#/security", "#/admin/users", "#/staff"):
        assert expected in paths


def test_styleguide_dev_only(make_client, isolated_settings):
    client, _app = make_client()
    assert client.get("/_styleguide").status_code == 200
    prod = dataclasses.replace(isolated_settings, app_env="production",
                                jwt_secret="prod-secret-key-long-enough-1234567890",
                                database_url=isolated_settings.database_url.replace("iso.db", "prod.db"),
                                publish_dir=isolated_settings.publish_dir / "prod",
                                public_scheme="https", scheduler_enabled=True)
    client2, _ = make_client(prod)
    assert client2.get("/_styleguide").status_code == 404


def test_sitemap_and_robots(isolated_client):
    sm = isolated_client.get("/sitemap.xml")
    assert sm.status_code == 200 and "<urlset" in sm.text and "/privacy" in sm.text
    rb = isolated_client.get("/robots.txt")
    assert rb.status_code == 200 and "Sitemap:" in rb.text


def test_template_previews_rendered(isolated_client):
    for tpl in ("business", "portfolio", "shop", "landing"):
        r = isolated_client.get(f"/templates/{tpl}/preview")
        assert r.status_code == 200, tpl
        assert "<html" in r.text.lower()
        assert r.headers["content-security-policy"].startswith("default-src 'none'")
    assert isolated_client.get("/templates/nope/preview").status_code == 404
    landing = isolated_client.get("/")
    # Phase 3.1: hero/gallery are poster facades now (0 preview iframes on
    # initial load); the preview URL is only set by landing.js into the modal.
    assert "/assets/img/templates/business-desktop.webp" in landing.text
    assert 'data-tpl="business"' in landing.text
    assert '<iframe class="hero-frame"' not in landing.text
    assert "application/ld+json" in landing.text
    assert '"FAQPage"' in landing.text and '"SoftwareApplication"' in landing.text


def test_editor_preview_token_flow(make_client):
    client, application = make_client()
    h, _ = _register(client, application)
    r = client.post("/api/sites", headers=h, json={"name": "PV Shop", "subdomain": "pv-shop", "title": "PV Shop", "hero_text": "hello"})
    sid = r.json()["id"]
    prev = client.post(f"/api/sites/{sid}/preview", headers=h, json={"title": "Unsaved Title"})
    assert prev.status_code == 200, prev.text
    assert "Unsaved Title" in prev.json()["html"] and prev.json()["preview_url"]
    frame = client.get(prev.json()["preview_url"], headers=h)
    assert frame.status_code == 200 and "Unsaved Title" in frame.text
    assert frame.headers["content-security-policy"].startswith("default-src 'none'")
    assert client.get(prev.json()["preview_url"]).status_code == 401


def test_admin_analytics_definitions(make_client):
    client, application = make_client()
    h, _ = _register(client, application)
    _h2, _ = _register(client, application)  # second user, never pays
    admin = _admin(client)
    plans = client.get("/api/plans").json()
    pro = [p for p in plans if p["name"] == "Pro"][0]
    o = client.post("/api/payments/manual-orders", headers=h,
                    json={"plan_id": pro["id"], "txn_id": "W4TXN1"})
    assert client.post(f"/api/admin/payments/{o.json()['id']}/verify", headers=admin).status_code == 200
    ov = client.get("/api/admin/analytics/overview?range=30d", headers=admin)
    assert ov.status_code == 200, ov.text
    d = ov.json()
    assert d["mrr"]["BDT"]["value"] == 499  # one active Pro subscription
    assert d["mrr"]["USD"]["value"] == 900
    assert d["revenue"]["BDT"]["value_minor"] == 49900
    assert d["conversion"] == {"paid_users": 1, "total_users": 3, "value": 33.3}  # +1 bootstrap admin
    assert d["funnel"]["paid"] == 1
    assert d["pending_manual_payments"] == 0
    # Non-admins are refused.
    assert client.get("/api/admin/analytics/overview", headers=h).status_code == 403


def test_admin_users_filters_detail_and_plans(make_client):
    client, application = make_client()
    h, email = _register(client, application)
    admin = _admin(client)
    filtered = client.get(f"/api/admin/users?q={email}", headers=admin).json()
    assert len(filtered) == 1 and filtered[0]["email"] == email
    uid = filtered[0]["id"]
    detail = client.get(f"/api/admin/users/{uid}", headers=admin)
    assert detail.status_code == 200 and detail.json()["profile"]["email"] == email
    # Price edit does not alter an already-issued invoice amount.
    plans = client.get("/api/plans").json()
    pro = [p for p in plans if p["name"] == "Pro"][0]
    o = client.post("/api/payments/manual-orders", headers=h, json={"plan_id": pro["id"], "txn_id": "W4TXN2"})
    client.post(f"/api/admin/payments/{o.json()['id']}/verify", headers=admin)
    before = client.get("/api/invoices", headers=h).json()[0]["amount_minor"]
    assert client.put(f"/api/admin/plans/{pro['id']}", headers=admin, json={"price_bdt": 999}).status_code == 200
    after = client.get("/api/invoices", headers=h).json()[0]["amount_minor"]
    assert before == after == 49900
    # Archive hides the plan from the public list.
    assert client.post(f"/api/admin/plans/{pro['id']}/archive", headers=admin).status_code == 200
    names = [p["name"] for p in client.get("/api/plans").json()]
    assert "Pro" not in names


def test_reconciliation_and_system_no_secrets(make_client):
    client, application = make_client()
    admin = _admin(client)
    rec = client.get("/api/admin/reconciliation", headers=admin)
    assert rec.status_code == 200
    for key in ("stale_initiated_sessions", "paid_without_subscription", "subscriptions_without_invoice", "webhook_problems"):
        assert key in rec.json()
    sysinfo = client.get("/api/admin/system", headers=admin)
    assert sysinfo.status_code == 200, sysinfo.text
    body = sysinfo.text
    assert application.state.settings.jwt_secret not in body
    assert "AdminPass123!" not in body
    assert sysinfo.json()["gateways_configured"]["stripe"] in (True, False)
    assert client.post("/api/admin/system/test-email", headers=admin).status_code == 200


def test_media_alt_text_update(make_client):
    client, application = make_client()
    h, _ = _register(client, application)
    up = client.post("/api/media", headers=h, files={"file": ("pic.png", PNG, "image/png")})
    assert up.status_code == 200, up.text
    mid = up.json()["id"]
    r = client.put(f"/api/media/{mid}", headers=h, json={"alt_text": "Red pixel"})
    assert r.status_code == 200 and r.json()["alt_text"] == "Red pixel"


def test_performance_budget():
    js_files = ["store.js", "api.js", "router.js", "components.js", "charts.js", "app.js"]
    total = 0
    for name in js_files:
        data = (ROOT / "frontend/assets/js/panel" / name).read_bytes()
        total += len(gzip.compress(data))
    assert total <= 120 * 1024, f"panel initial JS gzip {total} bytes over 120KB budget"
    css_total = 0
    for name in ("theme.css", "panel.css", "fonts.css"):
        data = (ROOT / "frontend/assets/css" / name).read_bytes()
        css_total += len(gzip.compress(data))
    assert css_total <= 40 * 1024, f"panel CSS gzip {css_total} bytes over 40KB budget"


def test_contrast_script_passes():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/check_contrast.py")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "contrast ok" in r.stdout
