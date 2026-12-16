"""M3 tests: custom domains — plan gate, DNS verify (stubbed), host serving."""
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services import domains as domains_svc


def _register(client, application):
    email = f"dom-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Dom User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}, email


def _site(client, h):
    sub = f"dom-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Dom Site", "subdomain": sub, "template": "business",
        "title": "Dom Site", "hero_text": "Hello domain"})
    assert r.status_code == 200, r.text
    return r.json()["id"], sub


def _upgrade_to_pro(application, email):
    from datetime import timedelta

    from app.models import Plan, Subscription, User, utcnow

    db = application.state.session_factory()
    user = db.query(User).filter(User.email == email).first()
    pro = db.query(Plan).filter(Plan.name == "Pro").first()
    user.plan_id = pro.id
    sub = db.query(Subscription).filter(Subscription.user_id == user.id).first()
    if sub is None:
        sub = Subscription(
            user_id=user.id, plan_id=pro.id, gateway="manual",
            status="active", period="monthly",
            current_period_start=utcnow(),
            current_period_end=utcnow() + timedelta(days=30),
        )
        db.add(sub)
    else:
        sub.plan_id = pro.id
        sub.status = "active"
        sub.current_period_end = utcnow() + timedelta(days=30)
    db.commit(); db.close()


def test_custom_domain_plan_gate_and_verify_flow(make_client, monkeypatch):
    client, application = make_client()
    h, email = _register(client, application)
    sid, sub = _site(client, h)

    # Free plan: blocked.
    assert client.post(f"/api/sites/{sid}/domains", headers=h,
                       json={"domain": "shop.example.com"}).status_code == 403

    _upgrade_to_pro(application, email)
    # platform subdomain as custom domain rejected
    assert client.post(f"/api/sites/{sid}/domains", headers=h,
                       json={"domain": f"{sub}.localhost:8000"}).status_code == 422

    r = client.post(f"/api/sites/{sid}/domains", headers=h,
                    json={"domain": "https://Shop.Example.com/path"})
    assert r.status_code == 200, r.text
    dom = r.json()
    assert dom["domain"] == "shop.example.com" and dom["status"] == "pending"
    assert dom["verify_host"] == "_oxy-verify.shop.example.com" and dom["token"]

    # duplicate domain (even on same site) conflicts
    assert client.post(f"/api/sites/{sid}/domains", headers=h,
                       json={"domain": "shop.example.com"}).status_code == 409

    # wrong TXT -> failed; Caddy ask -> 404
    monkeypatch.setattr(domains_svc, "dns_txt_values", lambda host: ["not-the-token"])
    v = client.post(f"/api/sites/{sid}/domains/{dom['id']}/verify", headers=h)
    assert v.json()["status"] == "failed"
    assert client.get("/api/domains/check?domain=shop.example.com").status_code == 404

    # right TXT -> active; ask -> 200; site served on the custom host
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    monkeypatch.setattr(domains_svc, "dns_txt_values", lambda host: [dom["token"]])
    v2 = client.post(f"/api/sites/{sid}/domains/{dom['id']}/verify", headers=h)
    assert v2.json()["status"] == "active"
    assert client.get("/api/domains/check?domain=shop.example.com").status_code == 200

    served = client.get("/", headers={"Host": "shop.example.com"})
    assert served.status_code == 200 and "Dom Site" in served.text

    # site_out URL prefers the custom domain
    mine = [s for s in client.get("/api/sites", headers=h).json() if s["id"] == sid][0]
    assert mine["url"].startswith("http://shop.example.com/") or "shop.example.com" in mine["url"]

    # delete removes routing (host falls back to the platform landing page)
    assert client.delete(f"/api/sites/{sid}/domains/{dom['id']}", headers=h).status_code == 200
    assert client.get("/api/domains/check?domain=shop.example.com").status_code == 404
    served_after = client.get("/", headers={"Host": "shop.example.com"})
    assert "Dom Site" not in served_after.text


def test_custom_domain_owner_only_management(make_client):
    client, application = make_client()
    owner_h, owner_email = _register(client, application)
    _upgrade_to_pro(application, owner_email)
    sid, _sub = _site(client, owner_h)

    ed_h, ed_email = _register(client, application)
    inv = client.post(f"/api/sites/{sid}/members", headers=owner_h,
                      json={"email": ed_email, "role": "editor"}).json()
    assert client.post(f"/api/sites/{sid}/members/accept", headers=ed_h,
                       json={"token": inv["invite_token"]}).status_code == 200
    # editor member can list but cannot add domains (owner-only)
    assert client.get(f"/api/sites/{sid}/domains", headers=ed_h).status_code == 200
    assert client.post(f"/api/sites/{sid}/domains", headers=ed_h,
                       json={"domain": "ed.example.com"}).status_code == 403
