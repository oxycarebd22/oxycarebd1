"""Wave 5.11 permission matrix + demo seed + exports.

Enumerates every OpenAPI operation of a fresh app and asserts:
- allow-listed public routes (docs/SECURITY.md) may respond without a token;
- every other route returns 401 without a token;
- role-restricted routes return 403 with a plain user token.
"""
import dataclasses
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.models import User

PUBLIC = {
    ("get", "/"), ("get", "/landing"), ("get", "/templates"), ("get", "/app"), ("get", "/about"),
    ("get", "/contact"), ("get", "/terms"), ("get", "/privacy"), ("get", "/refund"),
    ("get", "/cookies"), ("get", "/_styleguide"), ("get", "/api/health"),
    ("get", "/api/plans"), ("get", "/api/announcements/active"), ("get", "/api/templates"),
    ("get", "/api/domains/check"),
    ("post", "/api/contact"),
    ("post", "/api/auth/register"), ("post", "/api/auth/login"),
    ("post", "/api/auth/forgot-password"), ("post", "/api/auth/reset-password"),
    ("post", "/api/auth/verify-email"), ("post", "/api/auth/mfa"),
    ("post", "/api/auth/refresh"), ("post", "/api/auth/logout"),
    ("post", "/api/payments/webhook/sslcommerz"), ("post", "/api/payments/webhook/stripe"),
    ("get", "/site/{subdomain}/"), ("get", "/site/{subdomain}"), ("get", "/site/{subdomain}/{page}"),
    ("get", "/site/{subdomain}/sitemap.xml"), ("get", "/site/{subdomain}/robots.txt"),
    ("post", "/api/public/sites/{subdomain}/orders"), ("get", "/api/public/sites/{subdomain}/orders/{code}"),
    ("post", "/api/public/sites/{subdomain}/leads"),
    ("get", "/api/public/sites/{subdomain}/posts"), ("get", "/api/public/sites/{subdomain}/posts/{slug}"),
    ("get", "/api/public/sites/{subdomain}/discounts/{code}"),
    ("get", "/api/public/sites/{subdomain}/products"), ("get", "/api/public/sites/{subdomain}/collections"),
    ("get", "/media/{public_id}"), ("get", "/templates/{template}/preview"),
    ("get", "/sitemap.xml"), ("get", "/robots.txt"),
    ("get", "/api/dev/outbox"),  # dev-only test hook; 404 in production (asserted below)
}

ADMIN_PREFIXES = ("/api/admin/", "/api/employee/")
STAFF_ONLY = {
    ("get", "/api/canned-replies"),
    ("post", "/api/tickets/{ticket_id}/assign"),
    ("post", "/api/tickets/{ticket_id}/resolve"),
}


def _fill(path):
    out = path
    for a, b in (("{subdomain}", "x"), ("{public_id}", "x"),
                 ("{template}", "business"), ("{token}", "x")):
        out = out.replace(a, b)
    return re.sub(r"\{[^}]+\}", "1", out)


def _operations(application):
    for path, ops in sorted(application.openapi()["paths"].items()):
        for method in sorted(ops):
            yield method.lower(), path


def test_permission_matrix(make_client):
    client, application = make_client()
    failures = []
    for method, path in _operations(application):
        if (method, path) in PUBLIC:
            continue
        url = _fill(path)
        if method in ("post", "put", "patch"):
            r = client.request(method.upper(), url, json={})
        elif method == "delete":
            r = client.request("DELETE", url)
        else:
            r = client.request(method.upper(), url)
        if r.status_code != 401:
            failures.append(f"{method.upper()} {path} unauthenticated -> {r.status_code} (expected 401)")
    assert failures == [], "\n".join(failures)


def test_wrong_role_matrix(make_client):
    client, application = make_client()
    email = f"matrix-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Matrix User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    failures = []
    for method, path in _operations(application):
        restricted = path.startswith(ADMIN_PREFIXES) or (method, path) in STAFF_ONLY
        if not restricted or (method, path) in PUBLIC:
            continue
        url = _fill(path)
        if method in ("post", "put", "patch"):
            r = client.request(method.upper(), url, json={}, headers=h)
        elif method == "delete":
            r = client.request("DELETE", url, headers=h)
        else:
            r = client.request(method.upper(), url, headers=h)
        if r.status_code != 403:
            failures.append(f"{method.upper()} {path} wrong-role -> {r.status_code} (expected 403)")
    assert failures == [], "\n".join(failures)


def test_production_hides_api_docs(make_client, isolated_settings):
    prod = dataclasses.replace(
        isolated_settings, app_env="production",
        jwt_secret="prod-secret-key-long-enough-1234567890",
        database_url=isolated_settings.database_url.replace("iso.db", "prod2.db"),
        publish_dir=isolated_settings.publish_dir / "prod2",
        public_scheme="https", scheduler_enabled=True)
    client, _app = make_client(prod)
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/api/dev/outbox").status_code == 404


def test_seed_demo_populates_and_is_idempotent(make_client):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "scripts"))
    from seed_demo import seed_demo_data

    client, application = make_client()
    db = application.state.session_factory()
    try:
        first = seed_demo_data(db, application.state.settings)
        second = seed_demo_data(db, application.state.settings)
    finally:
        db.close()
    assert first["users"] == 2 and first["invoices"] == 1
    assert second == {"users": 0, "sites": 0, "invoices": 0, "stat_rows": 0}
    admin = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    ah = {"Authorization": f"Bearer {admin.json()['token']}"}
    ov = client.get("/api/admin/analytics/overview?range=7d", headers=ah).json()
    assert ov["revenue"]["BDT"]["value_minor"] > 0
    assert ov["mrr"]["BDT"]["value"] >= 499


def test_redesign_role_connections(make_client):
    client, application = make_client()
    db = application.state.session_factory()
    try:
        regional = db.query(User).filter(User.email == "admin@oxycarebd.local").first()
        regional.role = "regional_manager"
        db.commit()

        regional_login = client.post("/api/auth/login", json={
            "email": "admin@oxycarebd.local",
            "password": "AdminPass123!",
        })
        assert regional_login.status_code == 200, regional_login.text
        rh = {"Authorization": f"Bearer {regional_login.json()['token']}"}
        assert client.get("/api/admin/dashboard", headers=rh).status_code == 200
        assert client.get("/api/admin/payments", headers=rh).status_code == 200
        assert client.get("/api/admin/audit", headers=rh).status_code == 200

        registered = client.post("/api/auth/register", json={
            "name": "Content Editor",
            "email": "content@example.com",
            "password": "Password123!",
        })
        assert registered.status_code == 200, registered.text
        editor = db.query(User).filter(User.email == "content@example.com").first()
        editor.role = "content_editor"
        db.commit()
        editor_login = client.post("/api/auth/login", json={
            "email": "content@example.com",
            "password": "Password123!",
        })
        assert editor_login.status_code == 200, editor_login.text
        eh = {"Authorization": f"Bearer {editor_login.json()['token']}"}
        assert client.get("/api/admin/contact-messages", headers=eh).status_code == 200
        assert client.get("/api/admin/dashboard", headers=eh).status_code == 403
    finally:
        db.close()


def test_csv_exports_guarded_and_audited(make_client):
    client, application = make_client()
    admin = client.post("/api/auth/login", json={"email": "admin@oxycarebd.local", "password": "AdminPass123!"})
    ah = {"Authorization": f"Bearer {admin.json()['token']}"}
    # A user whose name starts with '=' exercises the injection guard.
    client.post("/api/auth/register", json={"name": "=cmd", "email": "evilcsv@example.com", "password": "Password123!"})
    users_csv = client.get("/api/admin/exports/users.csv", headers=ah)
    assert users_csv.status_code == 200
    assert "'=cmd" in users_csv.text
    assert ",=cmd" not in users_csv.text
    inv_csv = client.get("/api/admin/exports/invoices.csv", headers=ah)
    assert inv_csv.status_code == 200 and "number" in inv_csv.text
    audit = client.get("/api/admin/audit?action=export.users_csv", headers=ah).json()
    assert audit["total"] >= 1
