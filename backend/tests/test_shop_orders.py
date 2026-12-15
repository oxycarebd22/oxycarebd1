"""Shop-2/3 tests: variants, collections, orders lifecycle + stock rules."""
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.orders import DELIVERY_CHARGE_BDT


def _register(client, application):
    email = f"so-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Shop Owner", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _shop(client, h):
    sub = f"so-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Order Shop", "subdomain": sub, "template": "shop",
        "title": "Order Shop", "hero_text": "Buy here"})
    assert r.status_code == 200, r.text
    return r.json()["id"], sub


def _product(client, h, sid, **kw):
    body = {"name": "Panjabi", "price_bdt": 1200, "status": "active"}
    body.update(kw)
    r = client.post(f"/api/sites/{sid}/products", headers=h, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_variants_crud_and_effective_pricing(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, _sub = _shop(client, h)
    p = _product(client, h, sid)

    r = client.post(f"/api/sites/{sid}/products/{p['id']}/variants", headers=h,
                    json={"name": "Size L", "price_bdt": 1300, "stock_qty": 4})
    assert r.status_code == 200, r.text
    v1 = r.json()
    # duplicate name rejected
    assert client.post(f"/api/sites/{sid}/products/{p['id']}/variants", headers=h,
                       json={"name": "Size L"}).status_code == 409
    r2 = client.post(f"/api/sites/{sid}/products/{p['id']}/variants", headers=h,
                     json={"name": "Size M", "stock_qty": 0})
    assert r2.status_code == 200

    got = client.get(f"/api/sites/{sid}/products/{p['id']}", headers=h).json()
    assert got["price_from_bdt"] == 1200  # Size M inherits product price (cheaper)
    assert got["in_stock"] is True        # Size L still stocked
    assert len(got["variants"]) == 2

    # Make every variant out of stock -> product reads out of stock.
    client.put(f"/api/sites/{sid}/products/{p['id']}/variants/{v1['id']}", headers=h, json={"stock_qty": 0})
    got = client.get(f"/api/sites/{sid}/products/{p['id']}", headers=h).json()
    assert got["in_stock"] is False

    assert client.delete(f"/api/sites/{sid}/products/{p['id']}/variants/{v1['id']}", headers=h).status_code == 200
    rows = client.get(f"/api/sites/{sid}/products/{p['id']}/variants", headers=h).json()
    assert len(rows) == 1


def test_collections_assign_and_public_list(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _shop(client, h)
    p = _product(client, h, sid)

    r = client.post(f"/api/sites/{sid}/collections", headers=h, json={"name": "Eid Collection"})
    assert r.status_code == 200, r.text
    col = r.json()
    assert col["slug"] == "eid-collection"

    r2 = client.post(f"/api/sites/{sid}/collections/{col['id']}/products", headers=h,
                     json={"product_id": p["id"]})
    assert r2.status_code == 200 and p["id"] in r2.json()["product_ids"]
    # idempotent assign
    assert client.post(f"/api/sites/{sid}/collections/{col['id']}/products", headers=h,
                       json={"product_id": p["id"]}).status_code == 200

    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    pub = client.get(f"/api/public/sites/{sub}/collections").json()
    assert len(pub) == 1 and pub[0]["products"][0]["name"] == "Panjabi"

    # ownership: another user sees nothing
    other = _register(client, application)
    assert client.get(f"/api/sites/{sid}/collections", headers=other).status_code == 404

    # unassign + delete cascade
    client.delete(f"/api/sites/{sid}/collections/{col['id']}/products/{p['id']}", headers=h)
    assert client.get(f"/api/sites/{sid}/collections", headers=h).json()[0]["product_ids"] == []
    assert client.delete(f"/api/sites/{sid}/collections/{col['id']}", headers=h).status_code == 200


def test_storefront_renders_variants_and_price_range(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _shop(client, h)
    p = _product(client, h, sid)
    client.post(f"/api/sites/{sid}/products/{p['id']}/variants", headers=h,
                json={"name": "Size L", "price_bdt": 1500, "stock_qty": 2})
    client.post(f"/api/sites/{sid}/products/{p['id']}/variants", headers=h,
                json={"name": "Size M", "stock_qty": 1})  # no price -> product price ৳1,200
    init = client.post(f"/api/sites/{sid}/content/initialize", headers=h)
    assert init.status_code == 200, init.text
    assert init.json()["draft"]["content"]["pages"][0]["sections"][2]["type"] == "shop_grid", init.text[:600]
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    _now = [s for s in client.get("/api/sites", headers=h).json() if s["id"] == sid][0]
    assert _now["content"] and _now["content"]["pages"], f"live content missing: {str(_now.get('content'))[:200]} draft={str(_now.get('draft'))[:200]}"
    page = client.get(f"/site/{sub}/").text
    assert 'data-content-model="v1"' in page, page[:400]
    assert "1,200" in page and "1,500" in page  # range ৳1,200 – ৳1,500
    assert 'class="shop-variant"' in page and "Size L" in page
    assert "shop-cart.js" in page and sub in page


def test_order_lifecycle_and_stock_rules(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _shop(client, h)
    p = _product(client, h, sid, stock_qty=5)
    v = client.post(f"/api/sites/{sid}/products/{p['id']}/variants", headers=h,
                    json={"name": "Size L", "price_bdt": 1300, "stock_qty": 2}).json()
    client.post(f"/api/sites/{sid}/content/initialize", headers=h)
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200

    # insufficient stock rejected at create
    bad = client.post(f"/api/public/sites/{sub}/orders", json={
        "customer_name": "Buyer One", "customer_phone": "01712345678",
        "customer_address": "House 1, Dhaka", "delivery_type": "delivery",
        "items": [{"product_id": p["id"], "qty": 99}]})
    assert bad.status_code == 422

    r = client.post(f"/api/public/sites/{sub}/orders", json={
        "customer_name": "Buyer One", "customer_phone": "01712345678",
        "customer_address": "House 1, Dhaka", "delivery_type": "delivery",
        "items": [{"product_id": p["id"], "variant_id": v["id"], "qty": 2}]})
    assert r.status_code == 200, r.text
    order = r.json()
    assert order["status"] == "pending"
    assert order["subtotal_bdt"] == 2600
    assert order["delivery_charge_bdt"] == DELIVERY_CHARGE_BDT
    assert order["total_bdt"] == 2600 + DELIVERY_CHARGE_BDT
    assert order["public_code"]

    # stock untouched until confirm
    prod = client.get(f"/api/sites/{sid}/products/{p['id']}", headers=h).json()
    assert [x for x in prod["variants"] if x["id"] == v["id"]][0]["stock_qty"] == 2

    # illegal jump pending -> delivered
    assert client.put(f"/api/sites/{sid}/orders/{order['id']}/status", headers=h,
                      json={"status": "delivered"}).status_code == 409

    conf = client.put(f"/api/sites/{sid}/orders/{order['id']}/status", headers=h,
                      json={"status": "confirmed"})
    assert conf.status_code == 200, conf.text
    prod = client.get(f"/api/sites/{sid}/products/{p['id']}", headers=h).json()
    assert [x for x in prod["variants"] if x["id"] == v["id"]][0]["stock_qty"] == 0

    # cancel after confirm restores stock; cancelled is terminal
    canc = client.put(f"/api/sites/{sid}/orders/{order['id']}/status", headers=h,
                      json={"status": "cancelled"})
    assert canc.status_code == 200
    prod = client.get(f"/api/sites/{sid}/products/{p['id']}", headers=h).json()
    assert [x for x in prod["variants"] if x["id"] == v["id"]][0]["stock_qty"] == 2
    assert client.put(f"/api/sites/{sid}/orders/{order['id']}/status", headers=h,
                      json={"status": "confirmed"}).status_code == 409

    # buyer tracking needs matching phone
    ok = client.get(f"/api/public/sites/{sub}/orders/{order['public_code']}?phone=01712345678")
    assert ok.status_code == 200 and ok.json()["status"] == "cancelled"
    assert client.get(f"/api/public/sites/{sub}/orders/{order['public_code']}?phone=999").status_code == 404

    # owner isolation
    other = _register(client, application)
    assert client.get(f"/api/sites/{sid}/orders", headers=other).status_code == 404


def test_pickup_order_has_no_delivery_charge(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _shop(client, h)
    p = _product(client, h, sid, stock_qty=None)
    # unpublished shop rejects orders
    assert client.post(f"/api/public/sites/{sub}/orders", json={
        "customer_name": "Buyer Two", "customer_phone": "01812345678",
        "delivery_type": "pickup", "items": [{"product_id": p["id"], "qty": 1}]}).status_code == 404
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    r = client.post(f"/api/public/sites/{sub}/orders", json={
        "customer_name": "Buyer Two", "customer_phone": "01812345678",
        "delivery_type": "pickup", "items": [{"product_id": p["id"], "qty": 1}]})
    assert r.status_code == 200, r.text
    assert r.json()["delivery_charge_bdt"] == 0 and r.json()["total_bdt"] == 1200
    # confirm -> delivered happy path
    oid = r.json()["id"]
    assert client.put(f"/api/sites/{sid}/orders/{oid}/status", headers=h,
                      json={"status": "confirmed"}).status_code == 200
    assert client.put(f"/api/sites/{sid}/orders/{oid}/status", headers=h,
                      json={"status": "delivered"}).status_code == 200
