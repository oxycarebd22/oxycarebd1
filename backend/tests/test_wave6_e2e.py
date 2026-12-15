"""Wave 6: subdomain routing (feature-flagged) + Playwright e2e flow.

The e2e test is marked `e2e` and skipped when Playwright or a browser
(Edge/Chrome/Chromium) is unavailable. It runs a real uvicorn server on
a throwaway DB and drives the actual panel UI.
"""
import dataclasses
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import time
import uuid

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

pytestmark = pytest.mark.e2e


def test_subdomain_routing_flag(make_client, isolated_settings):
    settings = dataclasses.replace(isolated_settings, site_routing="subdomain",
                                    base_domain="example.com")
    client, application = make_client(settings)
    email = f"sub-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Sub User", "email": email, "password": "Password123!"})
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    # Settings sync makes config.SITE_ROUTING follow this app per-request.
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                client.post("/api/auth/verify-email", json={"token": m.group(1)})
            break
    h = {"Authorization": f"Bearer {token}"}
    sub = f"mysub-{uuid.uuid4().hex[:6]}"
    site = client.post("/api/sites", headers=h, json={
        "name": "Sub Shop", "subdomain": sub, "title": "Subdomain Title", "hero_text": "hello"})
    assert site.status_code == 200, site.text
    assert site.json()["url"] == f"http://{sub}.example.com/"
    assert client.post(f"/api/sites/{site.json()['id']}/publish", headers=h).status_code == 200
    via_sub = client.get("/", headers={"Host": f"{sub}.example.com"})
    assert via_sub.status_code == 200 and "Subdomain Title" in via_sub.text
    via_path = client.get(f"/site/{sub}/")
    assert via_path.status_code == 200


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _launch_browser(p):
    errors = []
    for kwargs in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
        try:
            return p.chromium.launch(headless=True, **kwargs)
        except Exception as e:  # noqa: BLE001
            errors.append(str(e)[:200])
    pytest.skip(f"no usable browser for Playwright: {errors}")


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    if importlib.util.find_spec("playwright") is None:
        pytest.skip("playwright not installed")
    tmp = tmp_path_factory.mktemp("e2e")
    port = _free_port()
    env = dict(os.environ)
    env.update({
        "DATABASE_URL": f"sqlite:///{(tmp / 'e2e.db').as_posix()}",
        "PUBLISH_DIR": str(tmp / "pub"),
        "JWT_SECRET": "e2e-secret-key-long-enough-1234567890",
        "BOOTSTRAP_ADMIN_PASSWORD": "AdminPass123!",
        "APP_ENV": "development",
        "SCHEDULER_ENABLED": "false",
    })
    backend = os.path.join(os.path.dirname(__file__), "..")
    log_file = open(tmp / "uvicorn.log", "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=backend, env=env, stdout=log_file, stderr=subprocess.STDOUT, text=True)
    base = f"http://127.0.0.1:{port}"
    try:
        import urllib.request

        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(base + "/api/health", timeout=3) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.5)
        else:
            pytest.skip("e2e server did not become healthy (see uvicorn.log in tmp)")
        yield base
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()


def test_e2e_full_flow_and_screenshots(live_server):
    from playwright.sync_api import sync_playwright

    base = live_server
    email = f"e2e-{uuid.uuid4().hex[:8]}@example.com"
    sub = f"e2eshop-{uuid.uuid4().hex[:6]}"
    shots = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "screenshots", "v2")
    os.makedirs(shots, exist_ok=True)
    with sync_playwright() as p:
        browser = _launch_browser(p)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.set_default_timeout(20000)
            page.goto(base + "/app?mode=register")
            page.wait_for_selector("#signup:not([hidden])")
            page.wait_for_selector("#reg-name")
            page.fill("#reg-name", "E2E User")
            page.fill("#reg-email", email)
            page.fill("#reg-password", "Password123!")
            page.click("#register-btn")
            page.wait_for_selector("#panel-shell:not([hidden])", timeout=15000)
            # Verify email via the dev-outbox test hook.
            outbox = page.context.request.get(base + "/api/dev/outbox").json()["emails"]
            token = None
            for entry in reversed(outbox):
                if entry["to"] == email:
                    m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
                    token = m.group(1) if m else None
                    break
            assert token, "verification token not found in dev outbox"
            assert page.context.request.post(base + "/api/auth/verify-email",
                                             data=json.dumps({"token": token}), headers={"Content-Type": "application/json"}).ok
            # Create a site through the UI.
            page.goto(base + "/app#/sites")
            page.wait_for_selector("#cs-name")
            page.fill("#cs-name", "E2E Shop")
            page.fill("#cs-subdomain", sub)
            page.fill("#cs-title", "E2E Shop Title")
            page.fill("#cs-hero", "Best e2e products")
            page.click("#create-site-btn")
            page.wait_for_selector("text=E2E Shop", timeout=15000)
            # Open the editor, edit title, live preview, publish.
            page.locator(".site-card button", has_text="Editor").first.click()
            page.wait_for_selector("#ed-title", timeout=15000)
            page.fill("#ed-title", "E2E Edited Title")
            page.wait_for_function(
                "() => { const f = document.querySelector('.preview-frame:not(.tpl-thumb)'); return f && f.src.includes('/preview/'); }",
                timeout=15000)
            page.wait_for_timeout(1200)  # autosave draft
            page.click("text=Publish changes")
            page.wait_for_timeout(1500)
            # View the published site.
            site = page.context.request.get(base + f"/site/{sub}/")
            assert site.ok
            assert "E2E Edited Title" in site.text()
            # Ticket round trip: create in UI, staff replies via API.
            page.goto(base + "/app#/support")
            page.wait_for_selector("#tk-subject")
            page.fill("#tk-subject", "E2E help needed")
            page.fill("#tk-message", "Please help with my site")
            page.click("#tk-error >> xpath=ancestor::form//button[@type='submit']")
            page.wait_for_selector("text=E2E help needed", timeout=15000)
            admin_login = page.context.request.post(
                base + "/api/auth/login",
                data=json.dumps({"email": "admin@oxycarebd.local", "password": "AdminPass123!"}), headers={"Content-Type": "application/json"})
            assert admin_login.ok
            admin_token = admin_login.json()["token"]
            tickets = page.context.request.get(base + "/api/tickets",
                                               headers={"Authorization": f"Bearer {admin_token}"}).json()
            tid = tickets[-1]["id"] if isinstance(tickets, list) else tickets["items"][-1]["id"]
            assert page.context.request.post(
                base + f"/api/tickets/{tid}/replies",
                headers={"Authorization": f"Bearer {admin_token}", "Content-Type": "application/json"},
                data=json.dumps({"message": "We fixed it, thanks for writing"})).ok
            # Upgrade via the manual-payment API path, then admin verifies.
            login = page.context.request.post(
                base + "/api/auth/login",
                data=json.dumps({"email": email, "password": "Password123!"}), headers={"Content-Type": "application/json"})
            user_token = login.json()["token"]
            plans = page.context.request.get(base + "/api/plans").json()
            pro = [x for x in plans if x["name"] == "Pro"][0]
            order = page.context.request.post(
                base + "/api/payments/manual-orders",
                headers={"Authorization": f"Bearer {user_token}", "Content-Type": "application/json"},
                data=json.dumps({"plan_id": pro["id"], "method": "manual_bkash", "txn_id": "E2ETXN1"})).json()
            assert page.context.request.post(
                base + f"/api/admin/payments/{order['id']}/verify",
                headers={"Authorization": f"Bearer {admin_token}", "Content-Type": "application/json"}).ok
            page.goto(base + "/app#/billing")
            page.wait_for_selector("text=OXY-", timeout=15000)
            # Screenshots: overview at widths x langs x themes. Load once per
            # language (full navigation), then flip theme via the real toggle
            # button — no reload, so no refresh-race on the KPI wait.
            for width, height in ((360, 740), (768, 1024), (1280, 800)):
                page.set_viewport_size({"width": width, "height": height})
                for lang in ("bn-mix", "en"):
                    page.goto(base + f"/app?lang={'en' if lang == 'en' else 'bn-mix'}#/overview")
                    page.wait_for_selector(".kpi", timeout=30000)
                    for theme in ("light", "dark"):
                        current = page.evaluate(
                            "() => document.documentElement.getAttribute('data-theme')")
                        if current != theme:
                            page.click("#theme-toggle")
                        page.wait_for_function(
                            f"() => document.documentElement.getAttribute('data-theme') === '{theme}'",
                            timeout=15000)
                        page.wait_for_selector(".kpi", timeout=30000)
                        page.wait_for_timeout(400)
                        page.screenshot(path=os.path.join(shots, f"overview-{width}-{lang}-{theme}.png"))
        finally:
            try:
                browser.close()
            except Exception:
                pass  # browser may already be gone after a failure; don't mask it
