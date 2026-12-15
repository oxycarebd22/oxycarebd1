"""M7 tests: site members, invites, role enforcement."""
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _register(client, application, email=None):
    email = email or f"m7-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "M7 User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}, email


def _make_site(client, h):
    sub = f"m7-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Team Site", "subdomain": sub, "template": "business",
        "title": "Team Site", "hero_text": "Hello"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_invite_accept_and_editor_flow(make_client):
    client, application = make_client()
    owner_h, _owner_email = _register(client, application)
    sid = _make_site(client, owner_h)
    ed_h, ed_email = _register(client, application)

    inv = client.post(f"/api/sites/{sid}/members", headers=owner_h,
                      json={"email": ed_email, "role": "editor"})
    assert inv.status_code == 200, inv.text
    assert inv.json()["status"] == "pending"

    # duplicate invite rejected
    assert client.post(f"/api/sites/{sid}/members", headers=owner_h,
                       json={"email": ed_email, "role": "viewer"}).status_code == 409

    # wrong-email accept rejected (owner tries to accept editor's invite)
    assert client.post(f"/api/sites/{sid}/members/accept", headers=owner_h,
                       json={"token": inv.json()["invite_token"]}).status_code == 403

    acc = client.post(f"/api/sites/{sid}/members/accept", headers=ed_h,
                      json={"token": inv.json()["invite_token"]})
    assert acc.status_code == 200, acc.text
    assert acc.json()["status"] == "active" and acc.json()["my_role"] == "editor"

    # shared site appears in member's list with role
    mine = [s for s in client.get("/api/sites", headers=ed_h).json() if s["id"] == sid]
    assert len(mine) == 1 and mine[0]["my_role"] == "editor"

    # editor can draft + publish
    assert client.put(f"/api/sites/{sid}/draft", headers=ed_h,
                      json={"title": "Edited By Editor"}).status_code == 200
    assert client.post(f"/api/sites/{sid}/publish", headers=ed_h).status_code == 200

    # editor cannot manage members (owner-only)
    assert client.post(f"/api/sites/{sid}/members", headers=ed_h,
                       json={"email": "third@example.com", "role": "viewer"}).status_code == 403

    # owner removes member -> access gone
    members = client.get(f"/api/sites/{sid}/members", headers=owner_h).json()
    mid = members[0]["id"]
    assert client.delete(f"/api/sites/{sid}/members/{mid}", headers=owner_h).status_code == 200
    assert client.put(f"/api/sites/{sid}/draft", headers=ed_h, json={"title": "X"}).status_code == 404


def test_viewer_and_content_role_limits(make_client):
    client, application = make_client()
    owner_h, _ = _register(client, application)
    sid = _make_site(client, owner_h)

    viewer_h, viewer_email = _register(client, application)
    inv = client.post(f"/api/sites/{sid}/members", headers=owner_h,
                      json={"email": viewer_email, "role": "viewer"}).json()
    assert client.post(f"/api/sites/{sid}/members/accept", headers=viewer_h,
                       json={"token": inv["invite_token"]}).status_code == 200
    assert client.put(f"/api/sites/{sid}/draft", headers=viewer_h,
                      json={"title": "Nope"}).status_code == 403
    assert client.post(f"/api/sites/{sid}/publish", headers=viewer_h).status_code == 403
    assert client.get(f"/api/sites/{sid}/versions", headers=viewer_h).status_code == 200

    content_h, content_email = _register(client, application)
    inv2 = client.post(f"/api/sites/{sid}/members", headers=owner_h,
                       json={"email": content_email, "role": "content"}).json()
    assert client.post(f"/api/sites/{sid}/members/accept", headers=content_h,
                       json={"token": inv2["invite_token"]}).status_code == 200
    # content can edit title + sections...
    assert client.put(f"/api/sites/{sid}/draft", headers=content_h,
                      json={"title": "Content Title"}).status_code == 200
    init = client.post(f"/api/sites/{sid}/content/initialize", headers=content_h)
    assert init.status_code == 200, init.text
    # ...but cannot change template/color or publish
    assert client.put(f"/api/sites/{sid}/draft", headers=content_h,
                      json={"template": "shop"}).status_code == 403
    assert client.put(f"/api/sites/{sid}/draft", headers=content_h,
                      json={"color": "#ff0000"}).status_code == 403
    assert client.post(f"/api/sites/{sid}/publish", headers=content_h).status_code == 403

    # non-member sees nothing
    outsider_h, _ = _register(client, application)
    assert client.put(f"/api/sites/{sid}/draft", headers=outsider_h, json={"title": "X"}).status_code == 404
    assert [s for s in client.get("/api/sites", headers=outsider_h).json() if s["id"] == sid] == []


def test_expired_invite_rejected(make_client):
    client, application = make_client()
    owner_h, _ = _register(client, application)
    sid = _make_site(client, owner_h)
    member_h, member_email = _register(client, application)
    inv = client.post(f"/api/sites/{sid}/members", headers=owner_h,
                      json={"email": member_email, "role": "viewer"}).json()

    from datetime import datetime, timedelta, timezone

    from app.models import SiteMember

    db = application.state.session_factory()
    row = db.query(SiteMember).filter(SiteMember.id == inv["id"]).first()
    row.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit(); db.close()

    assert client.post(f"/api/sites/{sid}/members/accept", headers=member_h,
                       json={"token": inv["invite_token"]}).status_code == 410
