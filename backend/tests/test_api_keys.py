"""M8a tests: API keys (scopes) + signed webhooks."""
import hashlib
import hmac
import json
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _register(client, application):
    email = f"ak-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "API User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _shop(client, h):
    sub = f"ak-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "API Shop", "subdomain": sub, "template": "shop",
        "title": "API Shop", "hero_text": "Buy"})
    assert r.status_code == 200, r.text
    return r.json()["id"], sub


def test_api_key_scopes_and_revocation(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, _sub = _shop(client, h)

    created = client.post("/api/api-keys", headers=h, json={"name": "reader", "scopes": ["read"]})
    assert created.status_code == 200, created.text
    read_key = created.json()["api_key"]
    assert read_key.startswith("oxk_")
    write_created = client.post("/api/api-keys", headers=h, json={"name": "writer", "scopes": ["read", "write"]})
    write_key = write_created.json()["api_key"]

    # read key: list works, draft write forbidden
    assert client.get("/api/sites", headers={"X-API-Key": read_key}).status_code == 200
    assert client.put(f"/api/sites/{sid}/draft", headers={"X-API-Key": read_key},
                      json={"title": "Nope"}).status_code == 403
    # write key: draft works
    assert client.put(f"/api/sites/{sid}/draft", headers={"X-API-Key": write_key},
                      json={"title": "Via Key"}).status_code == 200
    # garbage key rejected
    assert client.get("/api/sites", headers={"X-API-Key": "oxk_garbage"}).status_code == 401
    # API keys cannot manage API keys (Bearer-only management)
    assert client.post("/api/api-keys", headers={"X-API-Key": write_key},
                       json={"name": "x", "scopes": ["read"]}).status_code == 401

    # revoke stops the key
    kid = write_created.json()["id"]
    assert client.delete(f"/api/api-keys/{kid}", headers=h).status_code == 200
    assert client.get("/api/sites", headers={"X-API-Key": write_key}).status_code == 401


def test_webhook_signed_delivery_on_publish_and_order(make_client, monkeypatch):
    import app.services.webhooks as wh

    sent = []

    def fake_post(url, body, event_type, signature):
        sent.append({"url": url, "body": body, "event": event_type, "sig": signature})
        return "sent", 200, ""

    monkeypatch.setattr(wh, "_post", fake_post)

    client, application = make_client()
    h = _register(client, application)
    sid, sub = _shop(client, h)

    ep = client.post("/api/webhooks", headers=h, json={
        "url": "https://hooks.example.com/in", "events": ["site.published"]}).json()
    secret = ep["secret"]

    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    assert len(sent) == 1 and sent[0]["event"] == "site.published"
    expect = hmac.new(secret.encode(), sent[0]["body"], hashlib.sha256).hexdigest()
    assert sent[0]["sig"] == expect
    payload = json.loads(sent[0]["body"])
    assert payload["subdomain"] == sub

    deliveries = client.get("/api/webhooks/deliveries", headers=h).json()
    assert deliveries and deliveries[0]["status"] == "sent"

    # test ping goes through regardless of subscribed events
    r = client.post(f"/api/webhooks/{ep['id']}/test", headers=h)
    assert r.status_code == 200 and r.json()["event_type"] == "webhook.test"

    # order.created only fires for subscribers of that event
    ep2 = client.post("/api/webhooks", headers=h, json={
        "url": "https://hooks.example.com/orders", "events": ["order.created"]}).json()
    client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Thing", "price_bdt": 100, "status": "active"})
    prod = client.get(f"/api/sites/{sid}/products", headers=h).json()[0]
    r = client.post(f"/api/public/sites/{sub}/orders", json={
        "customer_name": "Buyer", "customer_phone": "01712345678",
        "delivery_type": "pickup", "items": [{"product_id": prod["id"], "qty": 1}]})
    assert r.status_code == 200, r.text
    events = [c["event"] for c in sent]
    assert "order.created" in events and events.count("site.published") == 1
    orders_hit = [c for c in sent if c["event"] == "order.created"]
    assert orders_hit[0]["url"] == "https://hooks.example.com/orders"
    assert ep2["id"]
