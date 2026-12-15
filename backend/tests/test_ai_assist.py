"""M8b tests: AI assist flag gating, stub provider, role checks."""
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _register(client, application):
    email = f"ai-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "AI User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _site(client, h):
    sub = f"ai-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "AI Site", "subdomain": sub, "template": "business",
        "title": "AI Site", "hero_text": "Old hero"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_ai_disabled_by_default(make_client, monkeypatch):
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    client, application = make_client()
    h = _register(client, application)
    sid = _site(client, h)
    r = client.post(f"/api/sites/{sid}/ai/suggest", headers=h, json={"kind": "hero_text"})
    assert r.status_code == 503, r.text
    assert r.json()["code"] == "ai_disabled"
    site = [s for s in client.get("/api/sites", headers=h).json() if s["id"] == sid][0]
    assert site["ai_enabled"] is False


def test_ai_suggest_with_stub_provider(make_client, monkeypatch):
    from app.services import ai_assist

    monkeypatch.setenv("AI_PROVIDER", "stub")
    monkeypatch.setattr(ai_assist, "_complete", lambda prompt: '"A Cleaner Headline For You"\n')
    client, application = make_client()
    h = _register(client, application)
    sid = _site(client, h)

    r = client.post(f"/api/sites/{sid}/ai/suggest", headers=h,
                    json={"kind": "hero_text", "current": "Old hero"})
    assert r.status_code == 200, r.text
    assert r.json()["suggestion"] == "A Cleaner Headline For You"

    site = [s for s in client.get("/api/sites", headers=h).json() if s["id"] == sid][0]
    assert site["ai_enabled"] is True

    # unknown kind rejected before provider call
    assert client.post(f"/api/sites/{sid}/ai/suggest", headers=h,
                       json={"kind": "nope"}).status_code == 422


def test_ai_suggest_seo_meta_split(make_client, monkeypatch):
    from app.services import ai_assist

    monkeypatch.setenv("AI_PROVIDER", "stub")
    monkeypatch.setattr(ai_assist, "_complete", lambda prompt: "My SEO Title\nMy meta description here.")
    client, application = make_client()
    h = _register(client, application)
    sid = _site(client, h)
    r = client.post(f"/api/sites/{sid}/ai/suggest", headers=h,
                    json={"kind": "seo_meta", "heading": "Home"})
    assert r.status_code == 200, r.text
    assert r.json()["title"] == "My SEO Title"
    assert r.json()["description"] == "My meta description here."
