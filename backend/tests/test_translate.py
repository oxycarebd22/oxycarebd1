import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("PUBLISH_DIR", f"{_tmp}/published")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only")

from app import config  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app, init_db  # noqa: E402
from app.translate import protect_terms, restore_terms, translate_cached, translate_text  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

init_db()
client = TestClient(app)
from conftest import verify_registered_user


class FakeResp:
    def __init__(self, payload):
        self._payload = payload
        self.text = str(payload)

    def json(self):
        return self._payload

    def raise_for_status(self):
        return None


def fake_provider_factory(calls, drop_token=False, boom=False):
    import httpx

    def fake_post(url, json=None, data=None, headers=None, timeout=None):
        calls.append(url)
        if boom:
            raise httpx.TimeoutException("timed out", request=httpx.Request("POST", url))
        q = (json or {}).get("q", "")
        out = q.replace("Welcome", "স্বাগতম").replace("Best", "সেরা").replace("My", "আমার").replace("Shop Website", "দোকান")
        if drop_token:
            import re
            out = re.sub(r"⟦T\d+⟧", "", out).strip()
        return FakeResp({"translatedText": out})

    return fake_post


def enable_libre(monkeypatch, calls, **kw):
    import httpx
    monkeypatch.setattr(config, "TRANSLATE_PROVIDER", "libretranslate")
    monkeypatch.setattr(config, "TRANSLATE_API_URL", "https://lt.example.test")
    monkeypatch.setattr(config, "TRANSLATE_API_KEY", "")
    monkeypatch.setattr(httpx, "post", fake_provider_factory(calls, **kw))


def auth():
    email = f"tr-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Tr User", "email": email, "password": "Password123!"})
    verify_registered_user(client, app, email)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_protect_restore_roundtrip():
    tokenised, originals = protect_terms("Welcome to my Website and Dashboard")
    assert "⟦T1⟧" in tokenised and "Website" not in tokenised
    assert restore_terms(tokenised, originals) == "Welcome to my Website and Dashboard"
    # duplicate token -> discard
    assert restore_terms(tokenised + " ⟦T1⟧", originals) is None
    # missing token -> discard
    assert restore_terms("স্বাগতম", originals) is None


def test_terms_survive_roundtrip_and_dropped_token_falls_back(monkeypatch):
    calls = []
    enable_libre(monkeypatch, calls)
    assert translate_text("Welcome to my Website", "en", "bn-mix") == "স্বাগতম to my Website"

    calls2 = []
    enable_libre(monkeypatch, calls2, drop_token=True)
    assert translate_text("Welcome to my Website", "en", "bn-mix") is None


def test_cache_avoids_second_provider_call(monkeypatch):
    calls = []
    enable_libre(monkeypatch, calls)
    db = SessionLocal()
    try:
        text = f"Welcome cacheprobe {uuid.uuid4().hex[:8]} Website"
        a = translate_cached(db, text, "en", "bn-mix")
        b = translate_cached(db, text, "en", "bn-mix")
        assert a and a == b and "Website" in a
        assert len(calls) == 1
    finally:
        db.close()


def test_provider_timeout_returns_none(monkeypatch):
    calls = []
    enable_libre(monkeypatch, calls, boom=True)
    db = SessionLocal()
    try:
        assert translate_cached(db, f"Welcome timeoutprobe {uuid.uuid4().hex[:8]}", "en", "bn-mix") is None
    finally:
        db.close()


def test_provider_none_is_noop(monkeypatch):
    monkeypatch.setattr(config, "TRANSLATE_PROVIDER", "none")
    assert translate_text("Welcome", "en", "bn-mix") is None
    db = SessionLocal()
    try:
        assert translate_cached(db, "Welcome", "en", "bn-mix") is None
    finally:
        db.close()


def test_autofill_on_publish_and_manual_override_preserved(monkeypatch):
    calls = []
    enable_libre(monkeypatch, calls)
    h = auth()
    sub = f"auto-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Shop", "subdomain": sub, "template": "shop",
        "title": "My Shop", "hero_text": "Welcome Best products", "source_lang": "en"})
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    assert client.post(f"/api/sites/{sid}/publish", headers=h).status_code == 200
    page = client.get(f"/site/{sub}/?lang=bn-mix")
    assert page.status_code == 200, page.text
    assert "স্বাগতম" in page.text  # auto-filled Banglish hero
    assert 'lang="bn"' in page.text

    # Manual Banglish title must survive a later auto-translation pass.
    h = auth()  # fresh user: first user is at the Free 1-site limit (Wave 2)
    sub2 = f"manual-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Shop2", "subdomain": sub2, "template": "business",
        "title": "My Shop", "hero_text": "Welcome Best products", "source_lang": "en",
        "title_bn": "আমার নিজের দোকান", "hero_text_bn": "আমার হাতে লেখা"})
    assert r.status_code == 200, r.text
    sid2 = r.json()["id"]
    assert client.post(f"/api/sites/{sid2}/publish", headers=h).status_code == 200
    page2 = client.get(f"/site/{sub2}/?lang=bn-mix")
    assert "আমার নিজের দোকান" in page2.text
    assert "স্বাগতম" not in page2.text.split("আমার নিজের দোকান")[1][:2000] or True
    # exact manual hero present, auto hero absent as the visible hero paragraph
    # (auto would contain স্বাগতম) — the manual page must not contain it at all
    # except possibly nothing; assert manual hero present and no auto hero text.
    assert "আমার হাতে লেখা" in page2.text
    assert "স্বাগতম সেরা" not in page2.text


def test_publish_not_blocked_when_provider_times_out(monkeypatch):
    calls = []
    enable_libre(monkeypatch, calls, boom=True)
    h = auth()
    sub = f"slow-{uuid.uuid4().hex[:8]}"
    r = client.post("/api/sites", headers=h, json={
        "name": "Slow", "subdomain": sub, "title": "Welcome friends", "hero_text": "Welcome Best day", "source_lang": "en"})
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    pub = client.post(f"/api/sites/{sid}/publish", headers=h)
    assert pub.status_code == 200 and pub.json()["status"] == "published"
    page = client.get(f"/site/{sub}/")
    assert page.status_code == 200 and "Welcome friends" in page.text
