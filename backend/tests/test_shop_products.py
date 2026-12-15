"""Shop-1 tests: product catalog CRUD, slugs, ownership, public list.

Storefront rendering of products + cart/checkout/orders are later Shop steps;
here the public API must already serve only active products of a published
shop site.
"""
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _register(client, application):
    email = f"shop-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Shop User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _make_site(client, h, template="shop"):
    sub = f"shop-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Shop Site", "subdomain": sub, "template": template,
        "title": "Shop Site", "hero_text": "Buy things"})
    assert r.status_code == 200, r.text
    return r.json()["id"], sub


def test_product_crud_slug_uniqueness_and_archive(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, _sub = _make_site(client, h)

    r = client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Cotton Panjabi!", "price_bdt": 1200, "compare_at_bdt": 1500,
        "stock_qty": 5, "status": "active"})
    assert r.status_code == 200, r.text
    p1 = r.json()
    assert p1["slug"] == "cotton-panjabi" and p1["in_stock"] is True

    r2 = client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Cotton Panjabi!", "price_bdt": 999, "status": "draft"})
    assert r2.json()["slug"] == "cotton-panjabi-2"

    rows = client.get(f"/api/sites/{sid}/products", headers=h).json()
    assert [p["slug"] for p in rows] == ["cotton-panjabi", "cotton-panjabi-2"]
    assert len(client.get(f"/api/sites/{sid}/products?status=active", headers=h).json()) == 1

    # Out-of-stock is a computed flag, not a status change.
    r3 = client.put(f"/api/sites/{sid}/products/{p1['id']}", headers=h, json={"stock_qty": 0})
    assert r3.status_code == 200, r3.text
    assert r3.json()["in_stock"] is False and r3.json()["status"] == "active"

    # DELETE archives (soft); PUT can restore.
    rd = client.delete(f"/api/sites/{sid}/products/{p1['id']}", headers=h)
    assert rd.json()["status"] == "archived"
    rr = client.put(f"/api/sites/{sid}/products/{p1['id']}", headers=h, json={"status": "draft"})
    assert rr.json()["status"] == "draft"


def test_product_validation_and_shop_only_gate(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, _sub = _make_site(client, h)
    assert client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Bad Deal", "price_bdt": 100, "compare_at_bdt": 50}).status_code == 422
    assert client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Bad Status", "price_bdt": 100, "status": "live"}).status_code == 422

    h2 = _register(client, application)
    biz_id, _ = _make_site(client, h2, template="business")
    assert client.post(f"/api/sites/{biz_id}/products", headers=h2, json={
        "name": "Nope", "price_bdt": 10}).status_code == 422


def test_product_ownership_isolation(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, _sub = _make_site(client, h)
    p = client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Mine", "price_bdt": 10}).json()
    other = _register(client, application)
    assert client.get(f"/api/sites/{sid}/products", headers=other).status_code == 404
    assert client.get(f"/api/sites/{sid}/products/{p['id']}", headers=other).status_code == 404
    assert client.put(f"/api/sites/{sid}/products/{p['id']}", headers=other,
                      json={"price_bdt": 1}).status_code == 404


def test_public_products_only_active_from_published_shop(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h)
    client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Live One", "price_bdt": 100, "status": "active"})
    client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Draft One", "price_bdt": 100, "status": "draft"})

    # Unpublished shop: nothing public.
    assert client.get(f"/api/public/sites/{sub}/products").status_code == 404

    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    rows = client.get(f"/api/public/sites/{sub}/products").json()
    assert [p["name"] for p in rows] == ["Live One"]
    assert client.get("/api/public/sites/no-such-shop/products").status_code == 404
