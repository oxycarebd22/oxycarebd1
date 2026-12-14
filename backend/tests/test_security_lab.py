"""Security Lab regression tests (Wave 2.13) + Wave-2 control tests.

Each lab item in docs/SECURITY_LAB.md has a matching test here, run only
against local in-process test instances with throwaway databases.
"""
import dataclasses
import os
import re
import sys
import uuid
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from app.config import DEFAULT_JWT_SECRET, Settings
from app.services.security_ops import RateLimiter, totp_code

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
    "0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082")


def _verify(client, application, email):
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                r = client.post("/api/auth/verify-email", json={"token": m.group(1)})
                assert r.status_code == 200, r.text
                return
    raise AssertionError("no verification email")


def _register(client, application, email=None, password="Password123!", verify=True):
    email = email or f"sec-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Sec User", "email": email, "password": password})
    assert r.status_code == 200, r.text
    if verify:
        _verify(client, application, email)
    return r.json(), email


def _auth(data):
    return {"Authorization": f"Bearer {data['token']}"}


def test_lab1_default_secret_forgery_rejected(make_client):
    client, application = make_client()
    data, _ = _register(client, application)
    uid = data["user"]["id"]
    import jwt as pyjwt

    forged = pyjwt.encode({"sub": str(uid), "email": data["user"]["email"], "role": "super_admin"},
                          DEFAULT_JWT_SECRET, algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    assert client.get("/api/auth/me", headers=_auth(data)).status_code == 200


def test_lab2_media_idor_numeric_ids_not_served(make_client):
    client, application = make_client()
    data_a, _ = _register(client, application)
    data_b, _ = _register(client, application)
    up = client.post("/api/media", headers=_auth(data_a), files={"file": ("pic.png", PNG, "image/png")})
    assert up.status_code == 200, up.text
    body = up.json()
    assert body["public_id"] and len(body["public_id"]) == 12
    assert client.get(f"/media/{body['id']}").status_code == 404  # numeric enumeration dead
    assert client.get(body["url"]).status_code == 200
    # Another user cannot delete it by numeric id.
    assert client.delete(f"/api/media/{body['id']}", headers=_auth(data_b)).status_code == 404


def test_lab3_upload_validation_bypass_blocked(make_client):
    client, application = make_client()
    data, _ = _register(client, application)
    h = _auth(data)
    fake = client.post("/api/media", headers=h, files={"file": ("pic.png", b"not an image", "image/png")})
    assert fake.status_code == 422 and fake.json()["code"] == "invalid_image"
    wrong_ext = client.post("/api/media", headers=h, files={"file": ("pic.txt", PNG, "text/plain")})
    assert wrong_ext.status_code == 422
    mismatch = client.post("/api/media", headers=h, files={"file": ("pic.jpg", PNG, "image/jpeg")})
    assert mismatch.status_code == 422 and mismatch.json()["code"] == "invalid_image"


def test_lab4_lockout_after_five_failures(make_client):
    client, application = make_client()
    _data, email = _register(client, application)
    for _ in range(5):
        r = client.post("/api/auth/login", json={"email": email, "password": "WrongPass123!"})
        assert r.status_code == 401 and r.json()["code"] == "invalid_credentials"
    # Correct password is still refused while locked (generic message).
    r = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert r.status_code == 401 and r.json()["code"] == "invalid_credentials"
    # Simulate lock expiry passing.
    from app.models import User

    db = application.state.session_factory()
    u = db.query(User).filter(User.email == email).first()
    u.locked_until = None
    db.commit(); db.close()
    assert client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).status_code == 200


def test_ratelimiter_unit():
    lim = RateLimiter()
    assert lim.hit("k", 2, 60) and lim.hit("k", 2, 60)
    assert not lim.hit("k", 2, 60)


def test_lab5_refresh_reuse_revokes_family(make_client):
    client, application = make_client()
    data, _ = _register(client, application)
    old_raw = client.cookies.get("oxy_rt")
    assert old_raw
    r1 = client.post("/api/auth/refresh")
    assert r1.status_code == 200, r1.text
    new_raw = client.cookies.get("oxy_rt")
    assert new_raw and new_raw != old_raw
    # Replay the rotated-out token: whole family must be revoked.
    client.cookies.set("oxy_rt", old_raw)
    assert client.post("/api/auth/refresh").status_code == 401
    client.cookies.set("oxy_rt", new_raw)
    assert client.post("/api/auth/refresh").status_code == 401
    # Origin validation on refresh.
    data2, _ = _register(client, application)
    assert client.post("/api/auth/refresh", headers={"Origin": "https://evil.example.com"}).status_code == 403


def test_sessions_list_revoke_logout(make_client):
    client, application = make_client()
    data, _ = _register(client, application)
    h = _auth(data)
    sessions = client.get("/api/auth/sessions", headers=h)
    assert sessions.status_code == 200 and len(sessions.json()) >= 1
    sid = sessions.json()[0]["id"]
    assert client.delete(f"/api/auth/sessions/{sid}", headers=h).status_code == 200
    # Logout revokes the current refresh token too.
    assert client.post("/api/auth/logout", headers=h).status_code == 200
    assert client.post("/api/auth/refresh").status_code == 401


def test_lab6_stored_xss_escaped_and_csv_guard(make_client):
    client, application = make_client()
    data, _ = _register(client, application)
    h = _auth(data)
    sub = f"xss-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Shop", "subdomain": sub, "title": "<script>alert(1)</script>",
        "hero_text": "<img src=x onerror=alert(1)>"})
    assert r.status_code == 200, r.text
    assert client.post(f"/api/sites/{r.json()['id']}/publish", headers=h).status_code == 200
    page = client.get(f"/site/{sub}/").text
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page
    assert "<img src=x onerror" not in page
    from app.routers.admin import csv_safe

    assert csv_safe("=cmd") == "'=cmd"
    assert csv_safe("+cmd") == "'+cmd"
    assert csv_safe("-cmd") == "'-cmd"
    assert csv_safe("@cmd") == "'@cmd"
    assert csv_safe("normal") == "normal"


def test_lab7_forgot_password_no_enumeration(make_client):
    client, application = make_client()
    _data, email = _register(client, application)
    a = client.post("/api/auth/forgot-password", json={"email": email})
    b = client.post("/api/auth/forgot-password", json={"email": f"no-{uuid.uuid4().hex[:8]}@example.com"})
    assert a.status_code == b.status_code == 200
    assert a.json() == b.json()


def test_lab8_security_headers(make_client):
    client, application = make_client()
    data, _ = _register(client, application)
    h = _auth(data)
    sub = f"hdr-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={"name": "Header Site", "subdomain": sub, "title": "Header", "hero_text": "x"})
    client.post(f"/api/sites/{r.json()['id']}/publish", headers=h)
    for path in ("/", "/app", "/api/health", f"/site/{sub}/"):
        resp = client.get(path)
        assert resp.headers.get("content-security-policy"), path
        assert resp.headers.get("x-content-type-options") == "nosniff"
        assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert client.get(f"/site/{sub}/").headers["content-security-policy"].startswith("default-src 'none'")
    assert "frame-ancestors 'none'" in client.get("/app").headers["content-security-policy"]
    assert client.get("/api/nope").headers.get("content-security-policy")


def test_email_verify_gates_publish_and_reset_flow(make_client):
    client, application = make_client()
    data, email = _register(client, application, verify=False)
    h = _auth(data)
    sub = f"gate-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={"name": "Gate Site", "subdomain": sub, "title": "Gate", "hero_text": "x"})
    assert r.status_code == 200
    pub = client.post(f"/api/sites/{r.json()['id']}/publish", headers=h)
    assert pub.status_code == 403 and pub.json()["code"] == "email_not_verified"
    _verify(client, application, email)
    # Access token is stateless; force refresh for a clean session then publish.
    assert client.post(f"/api/sites/{r.json()['id']}/publish", headers=h).status_code == 200
    # Reset flow: token from dev outbox, old sessions revoked.
    assert client.post("/api/auth/forgot-password", json={"email": email}).status_code == 200
    token = None
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email and "Password" in entry["subject"]:
            token = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"]).group(1)
            break
    assert token
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "NewPassword123!"}).status_code == 200
    assert client.post("/api/auth/refresh").status_code == 401  # all sessions revoked
    assert client.post("/api/auth/login", json={"email": email, "password": "NewPassword123!"}).status_code == 200


def test_2fa_enroll_login_recovery(make_client):
    client, application = make_client()
    data, email = _register(client, application)
    h = _auth(data)
    enr = client.post("/api/auth/2fa/enroll", headers=h)
    assert enr.status_code == 200, enr.text
    assert enr.json()["qr_svg"] and enr.json()["otpauth_uri"].startswith("otpauth://totp/")
    code = totp_code(enr.json()["secret"])
    ver = client.post("/api/auth/2fa/verify", headers=h, json={"code": code})
    assert ver.status_code == 200 and len(ver.json()["recovery_codes"]) == 10
    recovery = ver.json()["recovery_codes"][0]
    client.post("/api/auth/logout", headers=h)
    login = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert login.json()["mfa_required"] is True and login.json()["mfa_token"]
    bad = client.post("/api/auth/mfa", json={"code": "000000", "mfa_token": login.json()["mfa_token"]})
    assert bad.status_code == 401
    ok = client.post("/api/auth/mfa", json={"recovery_code": recovery, "mfa_token": login.json()["mfa_token"]})
    assert ok.status_code == 200 and ok.json()["token"]
    # Recovery code is single-use.
    login2 = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    again = client.post("/api/auth/mfa", json={"recovery_code": recovery, "mfa_token": login2.json()["mfa_token"]})
    assert again.status_code == 401


def test_admin_2fa_required_limited_token(make_client, isolated_settings):
    settings = dataclasses.replace(isolated_settings, require_admin_2fa=True)
    client, _app = make_client(settings)
    login = client.post("/api/auth/login", json={"email": settings.bootstrap_admin_email, "password": "AdminPass123!"})
    assert login.status_code == 200, login.text
    assert login.json().get("mfa_enroll_required") is True
    limited = {"Authorization": f"Bearer {login.json()['token']}"}
    assert client.get("/api/auth/me", headers=limited).status_code == 403
    assert client.post("/api/auth/2fa/enroll", headers=limited).status_code == 200


def test_bootstrap_must_change_password(make_client, isolated_settings):
    settings = dataclasses.replace(isolated_settings, bootstrap_admin_password="admin12345")
    client, _app = make_client(settings)
    login = client.post("/api/auth/login", json={"email": settings.bootstrap_admin_email, "password": "admin12345"})
    assert login.status_code == 200, login.text
    h = _auth(login.json())
    assert client.get("/api/auth/me", headers=h).json()["must_change_password"] is True
    blocked = client.get("/api/admin/users", headers=h)
    assert blocked.status_code == 403 and blocked.json()["code"] == "password_change_required"
    # Policy also rejects the default/common password as the new one.
    weak = client.post("/api/auth/change-password", headers=h,
                       json={"current_password": "admin12345", "new_password": "admin12345"})
    assert weak.status_code in (401, 422)
    ok = client.post("/api/auth/change-password", headers=h,
                     json={"current_password": "admin12345", "new_password": "ChangedPass123!"})
    assert ok.status_code == 200, ok.text
    assert client.get("/api/admin/users", headers=h).status_code == 200


def test_password_policy_register(make_client):
    client, _app = make_client()
    common = client.post("/api/auth/register", json={"name": "Weak User", "email": "weak1@example.com", "password": "password123"})
    assert common.status_code == 422 and common.json()["code"] == "weak_password"
    local = client.post("/api/auth/register", json={"name": "Weak User", "email": "zebra9@example.com", "password": "zebra9Pass!!"})
    assert local.status_code == 422


def test_fresh_auth_and_self_protection_and_last_super(make_client):
    client, application = make_client()
    admin_login = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    ah = _auth(admin_login.json())
    admin_id = admin_login.json()["user"]["id"]
    # Self-suspend blocked.
    r = client.patch(f"/api/admin/users/{admin_id}", headers=ah, json={"status": "suspended"})
    assert r.status_code == 403 and r.json()["code"] == "cannot_suspend_self"
    # Employee creation works fresh, then fails after auth goes stale.
    emp = client.post("/api/admin/employees", headers=ah,
                      json={"name": "Eve", "email": "eve1@example.com", "password": "Employee123!"})
    assert emp.status_code == 200, emp.text
    from app.models import User

    db = application.state.session_factory()
    adm = db.get(User, admin_id)
    adm.last_auth_at = adm.last_auth_at - timedelta(minutes=30)
    db.commit(); db.close()
    stale = client.post("/api/admin/employees", headers=ah,
                        json={"name": "Eve", "email": "eve2@example.com", "password": "Employee123!"})
    assert stale.status_code == 403 and stale.json()["code"] == "fresh_auth_required"
    # A plain admin cannot suspend the last super admin.
    db = application.state.session_factory()
    plain = db.query(User).filter(User.email == "eve1@example.com").first()
    plain.role = "admin"
    from app.models import utcnow

    plain.last_auth_at = utcnow()
    db.commit(); db.close()
    plain_login = client.post("/api/auth/login", json={"email": "eve1@example.com", "password": "Employee123!"})
    ph = _auth(plain_login.json())
    blocked = client.patch(f"/api/admin/users/{admin_id}", headers=ph, json={"status": "suspended"})
    assert blocked.status_code == 400 and blocked.json()["code"] == "last_super_admin"


def test_plan_limits_and_usage(make_client, application=None):
    client, application = make_client()
    data, _ = _register(client, application)
    h = _auth(data)
    usage = client.get("/api/me/usage", headers=h).json()
    assert usage["sites"] == {"used": 0, "limit": 1} and usage["plan"] == "Free"
    r = client.post("/api/sites", headers=h, json={"name": "One", "subdomain": "one-sec", "title": "One", "hero_text": "x"})
    assert r.status_code == 200, r.text
    second = client.post("/api/sites", headers=h, json={"name": "Two", "subdomain": "two-sec", "title": "Two", "hero_text": "x"})
    assert second.status_code == 403 and second.json()["code"] == "plan_limit_sites"
    # Storage limit: shrink the Free plan quota in the DB, then upload must fail.
    from app.models import Plan

    db = application.state.session_factory()
    free = db.query(Plan).filter(Plan.name == "Free").first()
    free.storage_mb = 0
    db.commit(); db.close()
    up = client.post("/api/media", headers=h, files={"file": ("pic.png", PNG, "image/png")})
    assert up.status_code == 403 and up.json()["code"] == "plan_limit_storage"


def test_audit_log_and_export(make_client):
    client, application = make_client()
    data, _ = _register(client, application)
    h = _auth(data)
    sub = f"aud-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={"name": "Audit Site", "subdomain": sub, "title": "Audit", "hero_text": "x"})
    sid = r.json()["id"]
    admin_login = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    ah = _auth(admin_login.json())
    assert client.post(f"/api/admin/sites/{sid}/suspend", headers=ah).status_code == 200
    audit = client.get("/api/admin/audit?action=site.suspended", headers=ah)
    assert audit.status_code == 200 and audit.json()["total"] >= 1
    assert audit.json()["items"][0]["action"] == "site.suspended"
    export = client.get("/api/admin/audit/export.csv", headers=ah)
    assert export.status_code == 200 and "site.suspended" in export.text
    # Second user cannot read the audit log.
    assert client.get("/api/admin/audit", headers=h).status_code == 403
