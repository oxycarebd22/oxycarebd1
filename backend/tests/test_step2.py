import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test2.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published2")
os.environ.setdefault("JWT_SECRET", "test-secret-for-step2-pytest")

from app.main import app, init_db  # noqa: E402,P401
from fastapi.testclient import TestClient  # noqa: E402

init_db()
client = TestClient(app)
from conftest import verify_registered_user

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
    "0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082")


def reg(email, name="T User"):
    r = client.post("/api/auth/register", json={"name": name, "email": email, "password": "Password123!"})
    verify_registered_user(client, app, email)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]


def login(email, pw="AdminPass123!"):
    r = client.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def make_site(h, sub="editor-shop"):
    r = client.post("/api/sites", headers=h, json={
        "name": "Editor Shop", "subdomain": sub, "title": "Old Title", "hero_text": "Old hero"})
    assert r.status_code == 200, r.text
    return r.json()


def test_editor_edit_and_republish_live():
    h, _ = reg("editor@example.com")
    s = make_site(h)
    assert client.post(f"/api/sites/{s['id']}/publish", headers=h).json()["status"] == "published"

    r = client.put(f"/api/sites/{s['id']}", headers=h, json={
        "title": "New Title", "hero_text": "New hero", "color": "#16a34a", "template": "portfolio"})
    assert r.status_code == 200, r.text
    assert r.json()["republished"] is True

    page = client.get("/site/editor-shop/")
    assert "New Title" in page.text and "New hero" in page.text and "#16a34a" in page.text


def test_editor_validation_and_ownership():
    h, _ = reg("owner1@example.com")
    h2, _ = reg("owner2@example.com")
    s = make_site(h, "owned-shop")
    assert client.put(f"/api/sites/{s['id']}", headers=h2, json={"title": "Hacked"}).status_code == 404
    assert client.put(f"/api/sites/{s['id']}", headers=h, json={"color": "red"}).status_code == 422
    assert client.put(f"/api/sites/{s['id']}", headers=h, json={"template": "nope"}).status_code == 422


def test_media_upload_serve_delete_and_type_check():
    h, _ = reg("media@example.com")
    r = client.post("/api/media", headers=h,
                    files={"file": ("pic.png", PNG, "image/png")})
    assert r.status_code == 200, r.text
    mid = r.json()["id"]
    pub = r.json()["public_id"]  # Wave 2: public URL is the random id, not numeric
    img = client.get(r.json()["url"])
    assert img.status_code == 200 and img.content[:4] == b"\x89PNG"

    bad = client.post("/api/media", headers=h,
                      files={"file": ("evil.exe", b"MZ", "application/octet-stream")})
    assert bad.status_code == 422

    # use as hero image, publish, page must reference it
    s = make_site(h, "media-shop")
    client.put(f"/api/sites/{s['id']}", headers=h, json={"hero_image_id": mid})
    client.post(f"/api/sites/{s['id']}/publish", headers=h)
    assert f"/media/{pub}" in client.get("/site/media-shop/").text

    assert client.delete(f"/api/media/{mid}", headers=h).status_code == 200
    assert client.get(f"/media/{pub}").status_code == 404
    assert client.get(f"/media/{mid}").status_code == 404  # numeric route removed
    assert f"/media/{pub}" not in client.get("/site/media-shop/").text


def test_admin_panel_suspend_and_employee_ticket_flow():
    admin = login("admin@oxycarebd.local")
    h, user = reg("buyer2@example.com")

    # employee created by admin, cannot be created by normal user
    assert client.post("/api/admin/employees", headers=h, json={
        "name": "Eve", "email": "eve@example.com", "password": "employee123"}).status_code == 403
    r = client.post("/api/admin/employees", headers=admin, json={
        "name": "Eve", "email": "eve@example.com", "password": "employee123"})
    assert r.status_code == 200 and r.json()["role"] == "employee", r.text
    emp = login("eve@example.com", "employee123")

    # admin dashboard + suspend site blocks serving
    d = client.get("/api/admin/dashboard", headers=admin).json()
    assert d["users"] >= 3 and "verified_revenue_bdt" in d
    s = make_site(h, "admin-shop")
    client.post(f"/api/sites/{s['id']}/publish", headers=h)
    assert client.get("/site/admin-shop/").status_code == 200
    client.post(f"/api/admin/sites/{s['id']}/suspend", headers=admin)
    assert client.get("/site/admin-shop/").status_code == 404
    client.post(f"/api/admin/sites/{s['id']}/unsuspend", headers=admin)

    # ticket: user opens, user may reply since Wave 3 (tickets v2), employee replies as staff
    t = client.post("/api/tickets", headers=h, json={"subject": "Help", "message": "Site down"})
    tid = t.json()["id"]
    assert client.post(f"/api/tickets/{tid}/replies", headers=h,
                       json={"message": "me too"}).status_code == 200
    rep = client.post(f"/api/tickets/{tid}/replies", headers=emp,
                      json={"message": "We are fixing it"})
    assert rep.status_code == 200 and rep.json()["author_role"] == "employee"
    reps = client.get(f"/api/tickets/{tid}/replies", headers=h).json()
    assert len(reps) == 2
    assert client.post(f"/api/tickets/{tid}/close", headers=emp).json()["status"] == "closed"

    # employee users list works, employee cannot admin-suspend users
    assert client.get("/api/employee/users", headers=emp).status_code == 200
    assert client.get("/api/admin/users", headers=emp).status_code == 403
