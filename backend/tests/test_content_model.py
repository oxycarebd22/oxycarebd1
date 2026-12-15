"""M1 Content Model v2 tests: presets, validation, section rendering,
multi-page publish/serve, shop_grid products, rollback, escaping."""
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _register(client, application):
    email = f"m1-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "M1 User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                assert client.post("/api/auth/verify-email", json={"token": m.group(1)}).status_code == 200
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _make_site(client, h, template="business", sub=None):
    sub = sub or f"m1-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "M1 Site", "subdomain": sub, "template": template,
        "title": "M1 Title", "hero_text": "M1 hero words"})
    assert r.status_code == 200, r.text
    return r.json()["id"], sub


def test_labels_starter_parity_with_render():
    """render.py keeps its own copies for the legacy path; presets must match."""
    from app import render
    from app.services import content

    assert render._LABELS == content.LABELS
    assert render._STARTER == content.STARTER


def test_initialize_synthesizes_preset_and_is_draft_only(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h, template="business")

    r = client.post(f"/api/sites/{sid}/content/initialize", headers=h)
    assert r.status_code == 200, r.text
    draft_content = r.json()["draft"]["content"]
    assert draft_content["pages"][0]["slug"] == "home"
    types = [s["type"] for s in draft_content["pages"][0]["sections"]]
    assert types == ["hero", "cards", "chips", "text", "cta"]
    hero = draft_content["pages"][0]["sections"][0]["props"]
    assert hero["title"] == "M1 Title" and hero["text"] == "M1 hero words"

    # Live page still legacy until publish; initialize is idempotent.
    assert r.json()["content"] is None
    client.post(f"/api/sites/{sid}/publish", headers=h)
    page = client.get(f"/site/{sub}/").text
    assert 'data-content-model="v1"' in page
    assert 'data-section="cards"' in page

    r2 = client.post(f"/api/sites/{sid}/content/initialize", headers=h)
    assert r2.json()["content"]["pages"][0]["slug"] == "home"


def test_content_validation_rejects_bad_shapes(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, _sub = _make_site(client, h)

    def put(content):
        return client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": content})

    # unknown section type
    assert put({"pages": [{"slug": "home", "title": "H", "sections": [
        {"type": "nope", "visible": True, "props": {}}]}]}).status_code == 422
    # first page must be home
    assert put({"pages": [{"slug": "about", "title": "A", "sections": []}]}).status_code == 422
    # bad slug
    assert put({"pages": [{"slug": "home", "title": "H", "sections": []},
                          {"slug": "Bad Slug!", "title": "B", "sections": []}]}).status_code == 422
    # duplicate slug
    assert put({"pages": [{"slug": "home", "title": "H", "sections": []},
                          {"slug": "home", "title": "H2", "sections": []}]}).status_code == 422
    # bad brand color
    assert put({"theme": {"brand": "red"}, "pages": [
        {"slug": "home", "title": "H", "sections": []}]}).status_code == 422
    # bad href (javascript: must never render)
    assert put({"pages": [{"slug": "home", "title": "H", "sections": [
        {"type": "cta", "visible": True, "props": {
            "heading": "Go", "text": "x", "button_label": "Click",
            "button_href": "javascript:alert(1)"}}]}]}).status_code == 422
    # image id owned by nobody
    assert put({"pages": [{"slug": "home", "title": "H", "sections": [
        {"type": "hero", "visible": True, "props": {
            "title": "T", "text": "x", "image_id": 999999}}]}]}).status_code == 404


def test_multi_page_publish_and_serve(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h)
    client.post(f"/api/sites/{sid}/content/initialize", headers=h)

    draft = client.post(f"/api/sites/{sid}/content/initialize", headers=h).json()["draft"]["content"]
    draft["pages"].append({
        "slug": "about", "title": "About Us",
        "sections": [{"id": "sec1", "type": "text", "visible": True,
                      "props": {"heading": "Second Page Marker", "body": "Extra page body."}}]})
    r = client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": draft})
    assert r.status_code == 200, r.text
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200

    home = client.get(f"/site/{sub}/")
    assert home.status_code == 200
    assert 'href="about.html"' in home.text  # nav links subpage
    about = client.get(f"/site/{sub}/about")
    assert about.status_code == 200, about.text
    assert "Second Page Marker" in about.text
    assert client.get(f"/site/{sub}/nope").status_code == 404
    assert client.get(f"/site/{sub}/..%2fsecret").status_code in (404, 422)


def test_shop_grid_renders_active_products_only(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h, template="shop")
    client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Visible Widget", "price_bdt": 1200, "status": "active", "stock_qty": 3})
    client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Sold Out Gadget", "price_bdt": 450, "status": "active", "stock_qty": 0})
    client.post(f"/api/sites/{sid}/products", headers=h, json={
        "name": "Hidden Draft", "price_bdt": 10, "status": "draft"})

    init = client.post(f"/api/sites/{sid}/content/initialize", headers=h).json()
    assert init["draft"]["content"]["pages"][0]["sections"][2]["type"] == "shop_grid"
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200

    page = client.get(f"/site/{sub}/").text
    assert "Visible Widget" in page and "৳1,200" in page
    assert "Sold Out Gadget" in page  # shown, flagged out of stock
    assert "Hidden Draft" not in page
    assert "Out of stock" in page or "স্টক শেষ" in page


def test_content_escapes_html_and_rollback_restores(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h)
    draft = client.post(f"/api/sites/{sid}/content/initialize", headers=h).json()["draft"]["content"]
    draft["pages"][0]["sections"][0]["props"]["title"] = '<script>alert("x")</script> Safe Title'
    assert client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": draft}).status_code == 200
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    page = client.get(f"/site/{sub}/").text
    assert '<script>alert("x")</script>' not in page
    assert "&lt;script&gt;" in page and "Safe Title" in page

    # Edit + publish v2, then rollback to v1: content comes back with the version.
    draft2 = draft["pages"]
    draft["pages"][0]["sections"][0]["props"]["title"] = "Version Two Title"
    assert client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": draft}).status_code == 200
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    assert "Version Two Title" in client.get(f"/site/{sub}/").text

    versions = client.get(f"/api/sites/{sid}/versions", headers=h).json()
    assert len(versions) == 2
    assert "content" in versions[0]["snapshot"]
    assert client.post(f"/api/sites/{sid}/rollback/1", headers=h).status_code == 200
    page = client.get(f"/site/{sub}/").text
    assert "Safe Title" in page and "Version Two Title" not in page
    assert draft2  # silence linters; the object above documents the edit path


def test_legacy_site_without_content_is_unchanged(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h, template="landing")
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    page = client.get(f"/site/{sub}/").text
    assert 'data-template="landing"' in page
    assert 'data-content-model' not in page


PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
    "0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082")


def test_page_seo_meta_og_and_sitemap(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h)

    # Nothing public before publish.
    assert client.get(f"/site/{sub}/sitemap.xml").status_code == 404

    up = client.post("/api/media", headers=h, files={"file": ("og.png", PNG, "image/png")})
    assert up.status_code == 200, up.text
    og_id, og_pub = up.json()["id"], up.json()["public_id"]

    draft = client.post(f"/api/sites/{sid}/content/initialize", headers=h).json()["draft"]["content"]
    draft["pages"][0]["meta_title"] = "Custom Home Title"
    draft["pages"][0]["og_image_id"] = og_id
    draft["pages"].append({
        "slug": "services", "title": "Services Page",
        "meta_title": "Our Services — SEO Title",
        "meta_desc": "Handwritten description for search results.",
        "sections": [{"type": "text", "visible": True,
                      "props": {"heading": "What we do", "body": "Body text."}}]})
    assert client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": draft}).status_code == 200
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200

    home = client.get(f"/site/{sub}/").text
    assert "<title>Custom Home Title</title>" in home
    assert f'property="og:image" content="/media/{og_pub}"' in home

    svc = client.get(f"/site/{sub}/services").text
    assert "<title>Our Services — SEO Title</title>" in svc
    assert 'content="Handwritten description for search results."' in svc

    sm = client.get(f"/site/{sub}/sitemap.xml")
    assert sm.status_code == 200
    assert sm.text.count("<loc>") == 2
    assert f"/site/{sub}/services</loc>" in sm.text
    assert "<lastmod>" in sm.text

    rb = client.get(f"/site/{sub}/robots.txt")
    assert rb.status_code == 200
    assert f"Sitemap: http://localhost:8000/site/{sub}/sitemap.xml" in rb.text or "sitemap.xml" in rb.text

    # Unpublish removes the SEO files too.
    assert client.post(f"/api/sites/{sid}/unpublish", headers=h).status_code == 200
    assert client.get(f"/site/{sub}/sitemap.xml").status_code == 404
    assert client.get(f"/site/{sub}/robots.txt").status_code == 404


def test_page_seo_validation(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, _sub = _make_site(client, h)

    def put(content):
        return client.put(f"/api/sites/{sid}/draft", headers=h, json={"content": content})

    # og image must exist and be owned by the caller.
    assert put({"pages": [{"slug": "home", "title": "H", "og_image_id": 999999,
                           "sections": []}]}).status_code == 404
    # meta fields are strings with caps (truncation, not rejection).
    r = put({"pages": [{"slug": "home", "title": "H", "meta_title": "x" * 300,
                        "meta_desc": 42, "sections": []}]})
    assert r.status_code == 422  # non-string meta_desc rejected


def test_legacy_site_gets_home_sitemap(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, sub = _make_site(client, h, template="portfolio")
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    sm = client.get(f"/site/{sub}/sitemap.xml")
    assert sm.status_code == 200
    assert sm.text.count("<loc>") == 1 and f"/site/{sub}/</loc>" in sm.text


def test_variant_presets_initialize_and_preview(make_client):
    client, application = make_client()
    h = _register(client, application)
    sid, _sub = _make_site(client, h, template="business")

    # Wrong-category preset rejected; unknown preset rejected.
    assert client.post(f"/api/sites/{sid}/content/initialize", headers=h,
                       json={"preset": "shop-fashion"}).status_code == 422
    assert client.post(f"/api/sites/{sid}/content/initialize", headers=h,
                       json={"preset": "nope"}).status_code == 422

    r = client.post(f"/api/sites/{sid}/content/initialize", headers=h,
                    json={"preset": "business-clinic"})
    assert r.status_code == 200, r.text
    content = r.json()["draft"]["content"]
    assert content["theme"]["brand"] == "#0284c7"
    types = [s["type"] for s in content["pages"][0]["sections"]]
    assert types[0] == "hero" and types[1] == "chips"  # clinic tweak: trust chips before cards
    assert content["pages"][0]["sections"][0]["props"]["align"] == "left"

    # Public catalog + variant preview render the section model.
    cats = client.get("/api/templates").json()
    assert {c["id"] for c in cats} >= {"business-clinic", "shop-fashion", "landing-waitlist"}
    pv = client.get("/templates/business-clinic/preview")
    assert pv.status_code == 200 and 'data-content-model="v1"' in pv.text
    assert client.get("/templates/nope/preview").status_code == 404
