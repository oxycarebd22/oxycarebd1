"""Phase 4.1/4.2 lead forms: appointment + waitlist sections, public POST,
owner inbox list/status/CSV, dedupe, honeypot, wrong-site/kind rejection."""
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _register(client, application, prefix="lead"):
    email = f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Lead User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _make_published(client, h, template, preset):
    sub = f"lead-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Lead Site", "subdomain": sub, "template": template,
        "title": "Lead Title", "hero_text": "Lead hero words"})
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    r = client.post(f"/api/sites/{sid}/content/initialize", headers=h, json={"preset": preset})
    assert r.status_code == 200, r.text
    types = [s["type"] for s in r.json()["draft"]["content"]["pages"][0]["sections"]]
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    return sid, sub, types


def test_clinic_preset_publishes_appointment_form_and_inbox_roundtrip(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub, types = _make_published(client, h, "business", "business-clinic")
    assert "appointment" in types  # clinic preset carries a real booking form

    page = client.get(f"/site/{sub}/")
    assert page.status_code == 200
    assert 'data-section="appointment"' in page.text
    assert 'data-kind="appointment"' in page.text
    assert "/assets/js/site-lead.js" in page.text

    r = client.post(f"/api/public/sites/{sub}/leads", json={
        "kind": "appointment", "name": "Rahim Uddin", "email": "rahim@example.com",
        "phone": "+8801712345678", "preferred_at": "Sat 10am", "message": "Tooth pain checkup"})
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True

    rows = client.get(f"/api/sites/{sid}/messages", headers=h)
    assert rows.status_code == 200, rows.text
    mine = rows.json()
    assert len(mine) == 1
    assert mine[0]["kind"] == "appointment" and mine[0]["status"] == "new"
    assert mine[0]["preferred_at"] == "Sat 10am" and mine[0]["phone"] == "+8801712345678"

    mid = mine[0]["id"]
    patched = client.patch(f"/api/sites/{sid}/messages/{mid}", headers=h, json={"status": "done"})
    assert patched.status_code == 200 and patched.json()["status"] == "done"
    assert client.patch(f"/api/sites/{sid}/messages/{mid}", headers=h,
                        json={"status": "bogus"}).status_code == 422

    csv_r = client.get(f"/api/sites/{sid}/messages/export.csv?kind=appointment", headers=h)
    assert csv_r.status_code == 200
    assert "rahim@example.com" in csv_r.text and "appointment" in csv_r.text


def test_waitlist_dedupe_honeypot_and_rejections(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub, types = _make_published(client, h, "landing", "landing-waitlist")
    assert "waitlist" in types and "cta" not in types  # waitlist preset converts the CTA band

    page = client.get(f"/site/{sub}/")
    assert 'data-section="waitlist"' in page.text

    body = {"kind": "waitlist", "name": "Nusrat", "email": "nusrat@example.com"}
    r1 = client.post(f"/api/public/sites/{sub}/leads", json=body)
    assert r1.status_code == 200 and r1.json().get("already_subscribed") is not True
    r2 = client.post(f"/api/public/sites/{sub}/leads", json=body)
    assert r2.status_code == 200 and r2.json().get("already_subscribed") is True
    rows = client.get(f"/api/sites/{sid}/messages?kind=waitlist", headers=h).json()
    assert len(rows) == 1  # double-submit stored once

    # Honeypot: pretends success, stores nothing.
    honey = client.post(f"/api/public/sites/{sub}/leads", json={
        "kind": "waitlist", "email": "bot@spam.example.com", "website": "http://spam.example"})
    assert honey.status_code == 200 and honey.json()["ok"] is True
    assert len(client.get(f"/api/sites/{sid}/messages", headers=h).json()) == 1

    # Wrong kind for this site (no appointment section) + unknown site + bad email.
    assert client.post(f"/api/public/sites/{sub}/leads", json={
        "kind": "appointment", "name": "A B", "email": "ab@example.com"}).status_code == 404
    assert client.post("/api/public/sites/no-such-site/leads", json=body).status_code == 404
    assert client.post(f"/api/public/sites/{sub}/leads", json={
        "kind": "waitlist", "email": "not-an-email"}).status_code == 422

    # Another user cannot read the owner's inbox (404, existence not leaked).
    stranger = _register(client, application, prefix="stranger")
    assert client.get(f"/api/sites/{sid}/messages", headers=stranger).status_code == 404


def test_lead_validation_rejects_bad_kind_and_short_appointment_name(make_client):
    client, application = make_client()
    h = _register(client, application)
    _sid, sub, _types = _make_published(client, h, "business", "business-clinic")
    assert client.post(f"/api/public/sites/{sub}/leads", json={
        "kind": "contact", "name": "A B", "email": "ab@example.com"}).status_code == 422
    assert client.post(f"/api/public/sites/{sub}/leads", json={
        "kind": "appointment", "name": "A", "email": "ab@example.com"}).status_code == 422
    assert client.post(f"/api/public/sites/{sub}/leads", json={
        "kind": "appointment", "name": "A B", "email": "ab@example.com",
        "phone": "call-me-maybe"}).status_code == 422
