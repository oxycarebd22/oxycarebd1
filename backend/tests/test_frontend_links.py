import importlib.util
import json
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only")

from app.main import app, init_db  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

init_db()
client = TestClient(app)

_spec = importlib.util.spec_from_file_location(
    "check_links", os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "check_links.py"))
check_links = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_links)


def fetch(path):
    r = client.get(path)
    return r.status_code, r.text


def test_zero_dead_controls_audit():
    failures = check_links.audit(fetch)
    assert failures == [], "\n".join(failures)


def test_html_routes_in_both_languages():
    for route in check_links.ROUTES:
        assert client.get(route).status_code == 200, route
        sep = "&" if "?" in route else "?"
        assert client.get(f"{route}{sep}lang=en").status_code == 200, route


def test_landing_admin_links_match_panel_routes():
    root = Path(__file__).resolve().parents[2]
    landing = (root / "frontend" / "landing.html").read_text(encoding="utf-8")
    routes = json.loads((root / "frontend" / "assets" / "js" / "panel" / "routes.json").read_text(encoding="utf-8"))
    registered_routes = {route["path"] for route in routes}
    linked_routes = set(re.findall(r'href="/app(#[^"]+)"', landing))

    assert "#/admin" in linked_routes
    assert landing.count('href="/app#/admin"') >= 2
    assert linked_routes.issubset(registered_routes)


def test_contact_form_validation_and_store():
    bad = client.post("/api/contact", json={"name": "A", "email": "not-an-email", "message": "short"})
    assert bad.status_code == 422

    email = f"contact-{uuid.uuid4().hex[:8]}@example.com"
    ok = client.post("/api/contact", json={
        "name": "Test Person", "email": email, "subject": "Hello",
        "message": "This is a sufficiently long test message."})
    assert ok.status_code == 200, ok.text
    assert ok.json()["ok"] is True

    login = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    assert login.status_code == 200, login.text
    admin = {"Authorization": f"Bearer {login.json()['token']}"}
    msgs = client.get("/api/admin/contact-messages", headers=admin)
    assert msgs.status_code == 200
    assert any(m["email"] == email for m in msgs.json())


def test_contact_honeypot_stores_nothing():
    bot_email = f"bot-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/contact", json={
        "name": "Bot", "email": bot_email, "message": "spam spam spam spam",
        "website": "http://spam.example"})
    assert r.status_code == 200  # pretend success
    login = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    admin = {"Authorization": f"Bearer {login.json()['token']}"}
    msgs = client.get("/api/admin/contact-messages", headers=admin).json()
    assert not any(m["email"] == bot_email for m in msgs)


def test_contact_rate_limit_eventually_triggers():
    got_429 = False
    for _ in range(8):
        r = client.post("/api/contact", json={
            "name": "Rate Tester", "email": "rate@example.com",
            "message": "Another sufficiently long message for rate limiting."})
        if r.status_code == 429:
            got_429 = True
            break
    assert got_429
