import json
import os
import re
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only")

from app.i18n import flatten, pick_lang  # noqa: E402
from app.main import app, init_db  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

init_db()
client = TestClient(app)
from conftest import verify_registered_user

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
I18N_DIR = os.path.join(ROOT, "frontend", "assets", "i18n")


def load(name):
    with open(os.path.join(I18N_DIR, name), encoding="utf-8") as f:
        return flatten(json.load(f))


def test_dictionary_key_parity():
    en, bn = load("en.json"), load("bn-mix.json")
    assert set(en) == set(bn), sorted(set(en) ^ set(bn))
    assert len(en) > 200


def test_every_html_i18n_key_exists():
    en, bn = load("en.json"), load("bn-mix.json")
    used = set()
    for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "frontend")):
        for name in files:
            if name.endswith(".html"):
                text = open(os.path.join(dirpath, name), encoding="utf-8").read()
                used.update(re.findall(r'data-i18n(?:-[a-z-]+)?="([^"]+)"', text))
    assert used, "expected at least one data-i18n key"
    missing = sorted(k for k in used if k not in en or k not in bn)
    assert not missing, missing


class _Req:
    def __init__(self, query=None, cookies=None, headers=None):
        self.query_params = query or {}
        self.cookies = cookies or {}
        self.headers = headers or {}


def test_pick_lang_priority():
    # query wins
    assert pick_lang(_Req({"lang": "en"}, {"oxy_lang": "bn-mix"}, {"accept-language": "bn"})) == "en"
    assert pick_lang(_Req({"lang": "bn"}, {"oxy_lang": "en"})) == "bn-mix"
    assert pick_lang(_Req({"lang": "bn-mix"}, {"oxy_lang": "en"})) == "bn-mix"
    # cookie next
    assert pick_lang(_Req({}, {"oxy_lang": "en"}, {"accept-language": "bn"})) == "en"
    assert pick_lang(_Req({}, {"oxy_lang": "bn-mix"}, {"accept-language": "en"})) == "bn-mix"
    # Accept-Language is ignored: default is bn-mix for everyone
    assert pick_lang(_Req({}, {}, {"accept-language": "en-US,en;q=0.9"})) == "bn-mix"
    assert pick_lang(_Req({}, {}, {"accept-language": "bn-BD,bn;q=0.9"})) == "bn-mix"
    assert pick_lang(_Req()) == "bn-mix"
    # junk values ignored
    assert pick_lang(_Req({"lang": "fr"}, {"oxy_lang": "de"})) == "bn-mix"


def test_homepage_defaults_to_banglish_even_for_english_browser():
    r = client.get("/", headers={"Accept-Language": "en-US,en;q=0.9"})
    assert r.status_code == 200
    assert 'lang="bn"' in r.text
    assert 'data-style="mix"' in r.text
    assert "মিনিটের মধ্যে" in r.text
    assert "Cookie" in r.headers.get("vary", "")


def test_query_lang_en_sets_cookie_and_cookie_persists():
    r = client.get("/?lang=en")
    assert r.status_code == 200
    assert 'lang="en"' in r.text
    assert 'data-style="mix"' not in r.text
    assert "oxy_lang=en" in r.headers.get("set-cookie", "")
    # Set cookies on the client instance (per-request cookies= is deprecated);
    # clear afterwards so the shared module client does not leak state.
    try:
        client.cookies.set("oxy_lang", "en")
        r2 = client.get("/")
        assert 'lang="en"' in r2.text
        client.cookies.set("oxy_lang", "bn-mix")
        r3 = client.get("/")
        assert 'lang="bn"' in r3.text
    finally:
        client.cookies.delete("oxy_lang")


def test_app_register_routes_exist():
    assert client.get("/app?mode=register").status_code == 200
    r = client.get("/app#signup")
    assert r.status_code == 200
    assert 'id="signup"' in r.text


def test_bangla_site_served_to_banglish_visitor():
    # Fresh client: the shared client may carry an oxy_lang=en cookie from
    # earlier tests, which would (correctly) serve the English version.
    c = TestClient(app)
    email = f"lang-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Lang User", "email": email, "password": "Password123!"})
    verify_registered_user(client, app, email)
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    sub = f"langtest-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "দোকান", "subdomain": sub, "template": "business",
        "title": "আমার দোকান", "hero_text": "সেরা পণ্য এখানে পাবেন",
        "source_lang": "bn-mix",
        "title_en": "My Shop", "hero_text_en": "Best products here",
    })
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200

    page_bn = c.get(f"/site/{sub}/")
    assert page_bn.status_code == 200
    assert "আমার দোকান" in page_bn.text
    assert 'lang="bn"' in page_bn.text

    page_en = c.get(f"/site/{sub}/?lang=en")
    assert page_en.status_code == 200
    assert "My Shop" in page_en.text
    assert 'lang="en"' in page_en.text
    assert "oxy_lang=en" in page_en.headers.get("set-cookie", "")
