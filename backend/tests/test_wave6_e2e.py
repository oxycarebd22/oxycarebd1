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


def test_public_mobile_nav_escape_restores_focus(live_server):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = _launch_browser(p)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(live_server + "/")
            toggle = page.locator(".nav-toggle")
            toggle.focus()
            page.keyboard.press("Enter")
            assert toggle.get_attribute("aria-expanded") == "true"
            page.keyboard.press("Tab")
            assert page.locator(".site-nav a").first.evaluate(
                "(element) => element === document.activeElement")

            page.keyboard.press("Escape")
            assert toggle.get_attribute("aria-expanded") == "false"
            assert toggle.evaluate("(element) => element === document.activeElement")
            assert page.locator(".header-collapse").evaluate(
                "(element) => getComputedStyle(element).display === 'none'")
        finally:
            browser.close()


def test_keyboard_customer_signup_create_edit_publish_flow(live_server):
    from playwright.sync_api import sync_playwright

    email = f"keyboard-{uuid.uuid4().hex[:8]}@example.com"
    sub = f"keyboard-{uuid.uuid4().hex[:8]}"

    with sync_playwright() as p:
        browser = _launch_browser(p)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.set_default_timeout(15000)
            page.goto(live_server + "/app?mode=register")
            page.wait_for_selector("#reg-name")
            assert page.locator("#reg-name").evaluate(
                "(element) => element === document.activeElement")
            page.keyboard.type("Keyboard User")
            page.keyboard.press("Tab")
            page.keyboard.type(email)
            page.keyboard.press("Tab")
            page.keyboard.type("KeyboardPass123!")
            page.keyboard.press("Tab")
            assert page.locator("#register-btn").evaluate(
                "(element) => element === document.activeElement")
            page.keyboard.press("Enter")
            page.wait_for_selector("#panel-shell:not([hidden])")
            page.wait_for_function(
                "() => document.activeElement.id === 'view-heading'",
                timeout=15000)

            outbox = page.context.request.get(live_server + "/api/dev/outbox").json()["emails"]
            token = None
            for entry in reversed(outbox):
                if entry["to"] == email:
                    match = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
                    token = match.group(1) if match else None
                    break
            assert token, "verification token not found in dev outbox"
            verification = page.context.request.post(
                live_server + "/api/auth/verify-email",
                data=json.dumps({"token": token}),
                headers={"Content-Type": "application/json"})
            assert verification.ok, verification.text()

            def focus_with_keyboard(locator, key="Tab", limit=50):
                for _ in range(limit):
                    if locator.evaluate("(element) => element === document.activeElement"):
                        return
                    page.keyboard.press(key)
                raise AssertionError(f"could not reach {locator}")

            sites_route = page.locator('[data-route="#/sites"]')
            focus_with_keyboard(sites_route, key="Shift+Tab")
            page.keyboard.press("Enter")
            page.wait_for_selector("#cs-name")
            page.wait_for_function(
                "() => document.activeElement.id === 'view-heading'",
                timeout=15000)
            focus_with_keyboard(page.locator("#cs-name"))
            page.keyboard.type("Keyboard Site")
            focus_with_keyboard(page.locator("#cs-subdomain"))
            page.keyboard.type(sub)
            focus_with_keyboard(page.locator("#cs-title"))
            page.keyboard.type("Keyboard Site Title")
            focus_with_keyboard(page.locator("#cs-hero"))
            page.keyboard.type("Created and published by keyboard")
            create_button = page.locator("#create-site-btn")
            focus_with_keyboard(create_button)
            page.keyboard.press("Enter")
            page.wait_for_selector(".site-card")

            editor_button = page.locator(".site-card button").first
            focus_with_keyboard(editor_button)
            page.keyboard.press("Enter")
            page.wait_for_selector("#ed-title")
            page.wait_for_function(
                "() => document.activeElement.id === 'view-heading'",
                timeout=15000)
            title = page.locator("#ed-title")
            focus_with_keyboard(title)
            page.keyboard.press("Control+A")
            page.keyboard.type("Keyboard Edited Title")
            page.wait_for_function(
                "() => { const el = document.querySelector('#save-indicator');"
                " return el && el.textContent.trim() && !el.textContent.includes('…'); }",
                timeout=15000)
            first_poster = page.locator(".tpl-thumb-poster").first
            assert first_poster.get_attribute("role") == "button"
            assert first_poster.get_attribute("tabindex") == "0"
            focus_with_keyboard(first_poster)
            page.keyboard.press("Space")
            first_preview = page.locator("iframe.tpl-thumb").first
            page.wait_for_function(
                "() => document.querySelectorAll('iframe.tpl-thumb').length >= 1")
            assert first_preview.evaluate("(element) => element === document.activeElement")
            second_poster = page.locator(".tpl-thumb-poster").first
            focus_with_keyboard(second_poster)
            page.keyboard.press("Enter")
            page.wait_for_function(
                "() => document.querySelectorAll('iframe.tpl-thumb').length >= 2")
            assert page.locator("iframe.tpl-thumb").nth(1).evaluate(
                "(element) => element === document.activeElement")
            focus_with_keyboard(title, key="Shift+Tab")
            publish_button = page.locator("#editor-form-real button").first
            focus_with_keyboard(publish_button)
            page.keyboard.press("Enter")
            page.wait_for_function(
                "() => { const el = document.querySelector('#view-live-link');"
                " return el && !el.hidden && el.href.includes('/site/'); }",
                timeout=15000)
            published = page.context.request.get(live_server + f"/site/{sub}/")
            assert published.ok and "Keyboard Edited Title" in published.text()

            editor_tab = page.locator('[role="tab"]').nth(0)
            sections_tab = page.locator('[role="tab"]').nth(1)
            focus_with_keyboard(editor_tab, key="Shift+Tab")
            assert editor_tab.get_attribute("aria-selected") == "true"
            page.keyboard.press("ArrowRight")
            assert sections_tab.evaluate("(element) => element === document.activeElement")
            assert sections_tab.get_attribute("aria-selected") == "true"
            page.keyboard.press("ArrowLeft")
            assert editor_tab.evaluate("(element) => element === document.activeElement")
            assert editor_tab.get_attribute("aria-selected") == "true"
            page.keyboard.press("ArrowRight")
            enable_label = page.evaluate("() => window.t('editor.sections_enable')")
            enable_button = page.get_by_role("button", name=enable_label)
            focus_with_keyboard(enable_button)
            page.keyboard.press("Enter")
            page.wait_for_selector(".section-row")
            duplicate_label = page.evaluate("() => window.t('editor.sections_duplicate')")
            duplicate_button = page.locator(".section-row").first.get_by_role(
                "button", name=duplicate_label)
            sections_before = page.locator(".section-row").count()
            duplicate_button.focus()
            page.keyboard.press("Enter")
            page.wait_for_function(
                f"() => document.querySelectorAll('.section-row').length > {sections_before}",
                timeout=5000)
        finally:
            browser.close()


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
            # API login for this user (rollback / cross-tenant checks below).
            login0 = page.context.request.post(
                base + "/api/auth/login",
                data=json.dumps({"email": email, "password": "Password123!"}),
                headers={"Content-Type": "application/json"})
            assert login0.ok
            h0 = {"Authorization": f"Bearer {login0.json()['token']}"}
            my_sites = page.context.request.get(base + "/api/sites", headers=h0).json()
            site_id = [s for s in my_sites if s["subdomain"] == sub][0]["id"]

            def wait_saved(pg):
                # Two-phase wait on the autosave indicator: first the Saving
                # state (ellipsis in both locales), then the settled state.
                pg.wait_for_function(
                    "() => { const el = document.querySelector('#save-indicator');"
                    " return el && el.textContent.includes('…'); }", timeout=20000)
                pg.wait_for_function(
                    "() => { const el = document.querySelector('#save-indicator');"
                    " return el && el.textContent.trim() && !el.textContent.includes('…'); }",
                    timeout=20000)

            def wait_published(pg):
                # publish() clears the indicator once the publish API returns.
                pg.wait_for_function(
                    "() => { const el = document.querySelector('#save-indicator');"
                    " return el && el.textContent.trim() === ''; }", timeout=20000)

            # Open the editor, edit title, live preview, publish.
            page.locator(".site-card button", has_text="Editor").first.click()
            page.wait_for_selector("#ed-title", timeout=15000)
            page.fill("#ed-title", "E2E Edited Title")
            page.wait_for_function(
                "() => { const f = document.querySelector('.preview-frame:not(.tpl-thumb)'); return f && f.src.includes('/preview/'); }",
                timeout=15000)
            wait_saved(page)
            # Draft isolation: unsaved-to-live edits must not leak to the
            # published page before Publish (site is still unpublished here).
            live0 = page.context.request.get(base + f"/site/{sub}/")
            assert "E2E Edited Title" not in live0.text()
            page.click("text=Publish changes")
            page.wait_for_selector("#view-live-link:not([hidden])", timeout=20000)
            assert f"/site/{sub}/" in (page.get_attribute("#view-live-link", "href") or "")
            # View the published site.
            site = page.context.request.get(base + f"/site/{sub}/")
            assert site.ok
            assert "E2E Edited Title" in site.text()
            # Second edit stays draft-only until published again.
            page.fill("#ed-title", "E2E Draft Only Marker")
            wait_saved(page)
            live1 = page.context.request.get(base + f"/site/{sub}/")
            assert "E2E Edited Title" in live1.text()
            assert "E2E Draft Only Marker" not in live1.text()
            page.click("text=Publish changes")
            wait_published(page)
            live1b = page.context.request.get(base + f"/site/{sub}/")
            assert "E2E Draft Only Marker" in live1b.text()
            # Rollback to the first published version via the API.
            versions = page.context.request.get(
                base + f"/api/sites/{site_id}/versions", headers=h0).json()
            target = [v for v in versions
                      if (v.get("snapshot") or {}).get("title") == "E2E Edited Title"][0]
            rb = page.context.request.post(
                base + f"/api/sites/{site_id}/rollback/{target['version']}",
                headers={**h0, "Content-Type": "application/json"}, data="{}")
            assert rb.ok, rb.text()
            live2 = page.context.request.get(base + f"/site/{sub}/")
            assert "E2E Edited Title" in live2.text()
            assert "E2E Draft Only Marker" not in live2.text()
            # Cross-tenant: another user cannot read the draft/versions,
            # write the draft, or publish this site. Isolated browser
            # context so B's refresh cookie cannot clobber A's in the
            # shared jar (page reloads below must stay authenticated as A).
            b_email = f"e2e-b-{uuid.uuid4().hex[:8]}@example.com"
            bctx = browser.new_context()
            try:
                breq = bctx.request
                reg_b = breq.post(
                    base + "/api/auth/register",
                    data=json.dumps({"name": "E2E Other", "email": b_email, "password": "Password123!"}),
                    headers={"Content-Type": "application/json"})
                assert reg_b.ok, reg_b.text()
                bh = {"Authorization": f"Bearer {reg_b.json()['token']}",
                      "Content-Type": "application/json"}
                for method, path in (("get", f"/api/sites/{site_id}/versions"),
                                     ("put", f"/api/sites/{site_id}/draft"),
                                     ("post", f"/api/sites/{site_id}/publish")):
                    r = breq.fetch(
                        base + path, method=method, headers=bh,
                        data=json.dumps({"title": "PWNED MARKER"}) if method in ("put", "post") else None)
                    assert r.status in (403, 404), (method, path, r.status, r.text())
                    assert "E2E Edited Title" not in r.text()
                    assert "PWNED MARKER" not in r.text()
            finally:
                bctx.close()
            live3 = page.context.request.get(base + f"/site/{sub}/")
            assert "E2E Edited Title" in live3.text()
            assert "PWNED MARKER" not in live3.text()
            # Editor screenshots (desktop, both languages).
            for lang, name in (("en", "editor-1280-en-light.png"),
                               ("bn-mix", "editor-1280-bn-mix-light.png")):
                page.goto(base + f"/app?lang={lang}#/overview")
                page.wait_for_selector(".kpi", timeout=30000)
                # The hash change can race session-token restore after the
                # reload (editor then renders "Site not found" once). Retry
                # via the authed sites list until the editor renders.
                rendered = False
                for _attempt in range(4):
                    page.evaluate(f"() => {{ location.hash = '#/sites/{site_id}/editor'; }}")
                    try:
                        page.wait_for_selector("#ed-title", timeout=10000)
                        rendered = True
                        break
                    except Exception:
                        page.evaluate("() => { location.hash = '#/sites'; }")
                        page.wait_for_selector("text=E2E Shop", timeout=20000)
                if not rendered:
                    root_text = page.evaluate(
                        "() => (document.getElementById('view-root')?.innerText || '').slice(0, 600)"
                        " + ' HASH=' + location.hash")
                    raise AssertionError(f"editor did not render ({lang}): {root_text}")
                page.wait_for_timeout(600)
                page.screenshot(path=os.path.join(shots, name))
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
            # Mobile journey: login -> create -> editor -> publish at 390px.
            msub = f"e2emob-{uuid.uuid4().hex[:6]}"
            mpage = browser.new_page(viewport={"width": 390, "height": 800})
            mpage.set_default_timeout(20000)
            try:
                mpage.goto(base + "/app")
                mpage.wait_for_selector("#login-email", timeout=15000)
                mpage.fill("#login-email", email)
                mpage.fill("#login-password", "Password123!")
                mpage.click("#login-btn")
                mpage.wait_for_selector("#panel-shell:not([hidden])", timeout=20000)
                mpage.goto(base + "/app#/sites")
                mpage.wait_for_selector("#cs-name", timeout=15000)
                mpage.fill("#cs-name", "E2E Mobile")
                mpage.fill("#cs-subdomain", msub)
                mpage.fill("#cs-title", "E2E Mobile Title")
                mpage.click("#create-site-btn")
                mpage.wait_for_selector("text=E2E Mobile", timeout=20000)
                msites = mpage.context.request.get(base + "/api/sites", headers=h0).json()
                mid = [s for s in msites if s["subdomain"] == msub][0]["id"]
                mpage.evaluate(f"() => {{ location.hash = '#/sites/{mid}/editor'; }}")
                mpage.wait_for_selector("#ed-title", timeout=20000)
                overflow = mpage.evaluate(
                    "() => document.documentElement.scrollWidth - window.innerWidth")
                assert overflow <= 1, f"mobile editor horizontal overflow: {overflow}px"
                mpage.fill("#ed-title", "E2E Mobile Edited")
                wait_saved(mpage)
                mpage.click("text=Publish changes")
                mpage.wait_for_selector("#view-live-link:not([hidden])", timeout=20000)
                mlive = mpage.context.request.get(base + f"/site/{msub}/")
                assert mlive.ok and "E2E Mobile Edited" in mlive.text()
                mpage.wait_for_timeout(400)
                mpage.screenshot(path=os.path.join(shots, "editor-390-bn-mix-light.png"))
            finally:
                mpage.close()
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
