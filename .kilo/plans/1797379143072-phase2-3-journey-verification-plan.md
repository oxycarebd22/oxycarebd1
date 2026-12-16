# OxyCare BD — Next Phase: Core-Journey Verification + UI-State Completion

**Source roadmap:** `docs/implementation/NEXT_STEP_FULLSTACK_ROADMAP.md` §6 Phase 2 (remainder) + Phase 3, §9 sprint order items 3–5.
**Baseline:** `5e2273a` + uncommitted doc/copy corrections (170 tests passing, quality gates clean). Commit/push those first or bundle them as step 0.
**Out of scope:** Phase 4 schema changes, Phase 5 production connections (SMTP/payments/domain — owner accounts required), removing the `#control-flow` landing section (owner decision pending), new fonts/framework.

## Evidence found during planning (do not re-investigate)

- Browser E2E exists (`backend/tests/test_wave6_e2e.py`, marker `e2e`, skips without Playwright/browser) and already drives register → verify (dev outbox) → create site → edit → publish → ticket → manual payment against a real uvicorn/throwaway DB. Weaknesses: fixed `wait_for_timeout(1200/1500)` after autosave/publish (lines 162–164), desktop-only editor flow, screenshots only of Overview, no draft-not-live or rollback or cross-user assertions.
- Onboarding checklist already exists (`frontend/assets/js/panel/views/overview.js:7` `onboarding()`); editor already has autosave (800 ms debounce), aria-live save indicator, and unpublished-changes badge (`editor.js:93–125`). Do not rebuild these.
- Publish success is toast-only with no next action (`editor.js:127–136`); publish response already carries site `url` (see `test_wave6_e2e.py:45`).
- Empty states are inconsistent: shared `emptyState(titleKey, textKey)` (`components.js:81`) is used by sites/products/posts/leads/orders, while billing, security, admin, staff, support, notifications, overview, and editor-versions still render raw `common.empty_text` muted paragraphs.
- Site-scoped views take the site from the route param and show `site.name · subdomain` (`products.js:13–27`) — context exists; verify, don't redesign.
- Per-view API flows 1, 4–7 of roadmap Phase 3 are already covered by API tests (`test_flow`, `test_shop_*`, `test_site_leads`, `test_payments`, `test_members`, `test_domains`, `test_wave5_matrix` role matrix). The gap is browser-level journey assertions, not new API tests — except the cross-user draft/publish attempt in step 1.4.

## Ordered tasks

### 0. Land the previous turn's changes
Commit the README/CONNECTION_GUIDE/roadmap/i18n/landing edits so the baseline is clean (`git status` should show nothing) before starting. Push triggers the Pages rebuild; verify the live preview shows "How it works" nav and corrected pricing copy.

### 1. Harden the browser journey test (Phase 3, flows 1–3) — first, tests before UI fixes
File: `backend/tests/test_wave6_e2e.py` (`test_e2e_full_flow_and_screenshots`). Keep the `e2e` marker and skip-if-no-browser behavior.

1. Replace fixed sleeps with state waits: after editing, wait for the save indicator (`editor.saved` text / `has_unpublished_changes` cleared) and preview iframe `src` containing `/preview/`; after publish click, wait for the published toast or indicator clearing — no `wait_for_timeout` as a correctness mechanism (a short settle after a state wait is acceptable).
2. Draft isolation assertion: edit title in editor → autosave → `GET /site/<sub>/` must still serve the previously published title and must not contain the draft-only marker string; only after Publish does the live page contain it.
3. Rollback: publish v2, edit + publish v3, roll back to v2 via the versions pane/API, assert live page serves v2 content.
4. Cross-tenant attempt: register a second user (API is fine) and assert their token gets 403/404 on user A's draft read, draft write, and publish endpoints, and that A's live content is unchanged. No content leakage in error bodies.
5. Mobile pass: at 390 px viewport, repeat register → create site → open editor → publish (subset is fine) and assert no horizontal overflow on editor/shell (`document.scrollWidth <= innerWidth` or equivalent) in bn-mix.
6. Extend screenshots: editor view at 360 and 1280, bn-mix + en, light + dark (reuse existing Overview loop pattern; store under `docs/screenshots/v2/`). Check long Bengali strings don't clip buttons.

**Done when:** the e2e test passes locally with Playwright actually executing (not skipped); if it skips, record "browser not verified" — never claim otherwise.

### 2. Publish-success next action (Phase 2 §2)
File: `frontend/assets/js/panel/views/editor.js` `publish()` (lines 127–136).
On success, in addition to the existing toast, show a "View live site" action linking to the published site `url` from the publish response (open in new tab, `rel="noopener"`). Reuse the existing `view_site` i18n key if its namespace matches the editor view; otherwise add `editor.view_live` to **both** `en.json` and `bn-mix.json` (parity gate). Ensure the draft state is never labeled "live" anywhere in this flow.

**Done when:** browser test (step 1) clicks through publish and the live-site link is present and resolves to the published page.

### 3. Standardize empty states (Phase 2 §3)
Convert raw `common.empty_text` paragraphs to `emptyState(titleKey, textKey)` with view-specific copy in both locales:
`billing.js` (invoices), `security.js` (sessions), `admin.js` (×3 lists), `staff.js` (queue), `support.js` (tickets + replies), `notifications.js`, `overview.js` (recent sites/activity), `editor.js` versions pane.
Keep `common.empty_text` only where a generic message is genuinely correct. No layout/CSS changes beyond what `emptyState` already provides.

**Done when:** `scripts/check_banglish.py` passes (key parity both locales) and each converted view shows its specific empty state in the browser with an empty account.

### 4. Loading/error/retry audit for list views (Phase 2 §3)
For the views touched in step 3 plus sites/products/posts/leads/orders: confirm each list load has (a) a loading affordance (existing `UI.setLoading` or disabled control), (b) errors surfaced through the existing per-view `errBox`/`showErr` using shared `api.js` error translation — no new one-off `fetch`, and (c) a retry affordance that simply re-invokes the same load function.
Only add what's missing; do not restructure views that already comply. Record a per-view checklist (view → loading/error/retry verified) in the PR/commit body.

**Done when:** with the API temporarily unreachable (e.g. browser offline mode in the e2e), at least sites and products show an error + retry and recover on retry without reload.

### 5. Gates and evidence
Run, in order, from repo root with `.venv\Scripts\python.exe`:
1. `python -m pytest backend\tests -q` (170+ tests; e2e included when Playwright present)
2. `python -m ruff check backend scripts`
3. `python scripts/check_banglish.py`
4. `python scripts/check_contrast.py`
5. `python scripts/check_links.py` against a running local server (zero dead controls)
6. `python scripts/build_pages.py` (0 dead links) and confirm built `_site/index.html` still has no "Admin Flow"/stale yearly copy

Record results (pass/fail counts, e2e executed vs skipped) in the commit message. Update roadmap Phase 2/3 checkboxes only for items actually evidenced.

## Risks / failure modes

- **Flaky e2e from debounce timing** (preview 400 ms, autosave 800 ms in `editor.js`): mitigated by state waits in step 1.1; if the live server fixture is slow, raise waits, don't re-add sleeps.
- **i18n parity failures:** every new key goes into both `en.json` and `bn-mix.json`; `check_banglish.py` is the gate.
- **Screenshot churn:** the e2e regenerates `docs/screenshots/v2/*.png`; commit only intentional new editor/mobile shots, revert incidental binary diffs on overview shots.
- **Skipped-e2e false confidence:** CI without a browser will skip; the plan's verification claim rests on the local run in step 5.1 with Playwright present.

## Definition of done (whole phase)

A new account completes register → verify → create → edit → preview → publish → view-live → draft-edit-invisible-live → rollback → view-live entirely in the browser test; a second user cannot read/write/publish the first user's draft; empty/loading/error/retry states are consistent across panel list views in both languages; all gates in step 5 pass with evidence recorded. Production services (Phase 5) remain untouched and explicitly unverified.
