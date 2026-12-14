import os
import sys
import tempfile
import uuid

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

MARKERS = {
    "business": ('data-template="business"', 'id="services"'),
    "portfolio": ('data-template="portfolio"', 'id="projects"'),
    "shop": ('data-template="shop"', 'id="cta"'),
    "landing": ('data-template="landing"', "Get started"),
}


def auth():
    email = f"tpl-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Tpl User", "email": email, "password": "Password123!"})
    verify_registered_user(client, app, email)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_four_templates_render_distinct_markup():
    pages = {}
    for template in MARKERS:
        h = auth()  # fresh user per site: Free plan allows 1 site (Wave 2)
        sub = f"{template}-{uuid.uuid4().hex[:8]}"
        r = client.post("/api/sites", headers=h, json={
            "name": f"{template} site", "subdomain": sub, "template": template,
            "title": f"{template} Title", "hero_text": f"{template} hero text"})
        assert r.status_code == 200, r.text
        sid = r.json()["id"]
        assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
        page = client.get(f"/site/{sub}/")
        assert page.status_code == 200, page.text
        pages[template] = page.text
        for marker in MARKERS[template]:
            if template == "landing" and marker == "Get started":
                continue  # default lang is bn-mix; CTA label is Banglish
            assert marker in page.text, (template, marker)
        # common generated-page requirements
        assert '<meta name="viewport"' in page.text
        assert 'property="og:title"' in page.text
        assert 'property="og:description"' in page.text
        assert "Powered by" in page.text or "দিয়ে তৈরি" in page.text
    # visibly different documents
    assert len(set(pages.values())) == 4
    assert 'id="services"' not in pages["portfolio"]
    assert 'id="projects"' not in pages["shop"]
    assert 'id="cta"' not in pages["business"]


def test_template_switch_changes_live_page():
    h = auth()
    sub = f"switch-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Switch", "subdomain": sub, "template": "business",
        "title": "Switch Me", "hero_text": "hello"})
    sid = r.json()["id"]
    client.post(f"/api/sites/{sid}/publish", headers=h)
    assert 'id="services"' in client.get(f"/site/{sub}/").text
    r = client.put(f"/api/sites/{sid}", headers=h, json={"template": "shop"})
    assert r.status_code == 200 and r.json()["republished"] is True
    page = client.get(f"/site/{sub}/").text
    assert 'id="cta"' in page and 'id="services"' not in page
