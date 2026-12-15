"""Blog + discounts + JSON-LD tests."""
import json
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.orders import DELIVERY_CHARGE_BDT


def _register(client, application):
    email = f"bd-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "BD User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _site(client, h, template="business"):
    sub = f"bd-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "BD Site", "subdomain": sub, "template": template,
        "title": "BD Site", "hero_text": "Hello"})
    assert r.status_code == 200, r.text
    return r.json()["id"], sub


def _ld_blocks(html_text):
    out = []
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html_text, re.S):
        out.append(json.loads(m.group(1)))
    return out


def test_blog_crud_and_public_flow(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _site(client, h)

    r = client.post(f"/api/sites/{sid}/posts", headers=h, json={
        "title": "First Post!", "body": "Para one.\n\nPara two <script>x</script>."})
    assert r.status_code == 200, r.text
    post = r.json()
    assert post["slug"] == "first-post" and post["status"] == "draft" and post["url"] is None

    dup = client.post(f"/api/sites/{sid}/posts", headers=h, json={"title": "First Post!", "body": "x"})
    assert dup.json()["slug"] == "first-post-2"

    # nothing public while draft/unpublished site
    assert client.get(f"/api/public/sites/{sub}/posts").status_code == 404

    # publish the post (status via PUT sets published_at)
    r2 = client.put(f"/api/sites/{sid}/posts/{post['id']}", headers=h, json={"status": "published"})
    assert r2.json()["status"] == "published" and r2.json()["published_at"]
    assert r2.json()["url"] == "post-first-post.html"

    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    rows = client.get(f"/api/public/sites/{sub}/posts").json()
    assert [p["slug"] for p in rows] == ["first-post"]

    # served post page: escaped, Article JSON-LD
    page = client.get(f"/site/{sub}/post-first-post").text
    assert "Para one." in page and "<script>x</script>" not in page
    assert "&lt;script&gt;" in page
    arts = [b for b in _ld_blocks(page) if b.get("@type") == "Article"]
    assert arts and arts[0]["headline"] == "First Post!"

    # legacy home gained a blog index section linking the post
    home = client.get(f"/site/{sub}/").text
    assert 'data-section="blog_list"' in home and "post-first-post.html" in home

    # sitemap lists the post
    sm = client.get(f"/site/{sub}/sitemap.xml").text
    assert f"/site/{sub}/post-first-post</loc>" in sm

    # unpublish by moving back to draft + republish removes the file
    client.put(f"/api/sites/{sid}/posts/{post['id']}", headers=h, json={"status": "draft"})
    client.post(f"/api/sites/{sid}/publish", headers=h)
    assert client.get(f"/site/{sub}/post-first-post").status_code == 404


def test_blog_list_section_in_content_site(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _site(client, h, template="landing")
    client.post(f"/api/sites/{sid}/posts", headers=h, json={
        "title": "News", "body": "Body text.", "status": "published"})
    draft = client.post(f"/api/sites/{sid}/content/initialize", headers=h).json()["draft"]["content"]
    draft["pages"][0]["sections"].append(
        {"type": "blog_list", "visible": True, "props": {"heading": "Our Blog"}})
    assert client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": draft}).status_code == 200
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    home = client.get(f"/site/{sub}/").text
    assert "Our Blog" in home and "post-news.html" in home
    # JSON-LD WebSite present on content pages
    assert any(b.get("@type") == "WebSite" for b in _ld_blocks(home))


def test_jsonld_business_and_shop(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _site(client, h, template="business")
    client.post(f"/api/sites/{sid}/publish", headers=h)
    blocks = _ld_blocks(client.get(f"/site/{sub}/").text)
    types = [b.get("@type") for b in blocks]
    assert "WebSite" in types and "LocalBusiness" in types

    h2 = _register(client, application)
    sid2, sub2 = _site(client, h2, template="shop")
    client.post(f"/api/sites/{sid2}/products", headers=h2, json={
        "name": "Widget", "price_bdt": 500, "status": "active", "stock_qty": 0})
    client.post(f"/api/sites/{sid2}/content/initialize", headers=h2)
    client.post(f"/api/sites/{sid2}/publish", headers=h2)
    blocks2 = _ld_blocks(client.get(f"/site/{sub2}/").text)
    lists = [b for b in blocks2 if b.get("@type") == "ItemList"]
    assert lists and lists[0]["itemListElement"][0]["offers"]["price"] == 500
    assert lists[0]["itemListElement"][0]["offers"]["availability"].endswith("OutOfStock")


def test_discount_codes_in_orders(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _site(client, h, template="shop")
    prod = client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Thing", "price_bdt": 1000, "status": "active"}).json()
    client.post(f"/api/sites/{sid}/publish", headers=h)

    dc = client.post(f"/api/sites/{sid}/discounts", headers=h, json={
        "code": "eid10", "kind": "percent", "value": 10})
    assert dc.status_code == 200, dc.text
    assert dc.json()["code"] == "EID10"
    assert client.post(f"/api/sites/{sid}/discounts", headers=h, json={
        "code": "EID10", "kind": "fixed", "value": 50}).status_code == 409
    client.post(f"/api/sites/{sid}/discounts", headers=h, json={
        "code": "FLAT200", "kind": "fixed", "value": 200, "min_subtotal_bdt": 1500})

    # public resolve
    res = client.get(f"/api/public/sites/{sub}/discounts/EID10?subtotal_bdt=1000")
    assert res.status_code == 200 and res.json()["discount_bdt"] == 100

    # order with percent code: 1000 - 100 + delivery
    r = client.post(f"/api/public/sites/{sub}/orders", json={
        "customer_name": "Buyer", "customer_phone": "01712345678",
        "customer_address": "House 1, Dhaka", "delivery_type": "delivery",
        "discount_code": "eid10",
        "items": [{"product_id": prod["id"], "qty": 1}]})
    assert r.status_code == 200, r.text
    o = r.json()
    assert o["discount_bdt"] == 100 and o["discount_code"] == "EID10"
    assert o["total_bdt"] == 1000 - 100 + DELIVERY_CHARGE_BDT

    # fixed code below min subtotal rejected; unknown code rejected
    bad = client.post(f"/api/public/sites/{sub}/orders", json={
        "customer_name": "Buyer", "customer_phone": "01712345678",
        "delivery_type": "pickup", "discount_code": "FLAT200",
        "items": [{"product_id": prod["id"], "qty": 1}]})
    assert bad.status_code == 422
    bad2 = client.post(f"/api/public/sites/{sub}/orders", json={
        "customer_name": "Buyer", "customer_phone": "01712345678",
        "delivery_type": "pickup", "discount_code": "NOPE",
        "items": [{"product_id": prod["id"], "qty": 1}]})
    assert bad2.status_code == 422

    # used_count incremented once (only the successful order)
    rows = client.get(f"/api/sites/{sid}/discounts", headers=h).json()
    eid = [d for d in rows if d["code"] == "EID10"][0]
    assert eid["used_count"] == 1
