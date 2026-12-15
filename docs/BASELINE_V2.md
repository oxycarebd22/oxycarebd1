# Baseline V2 — measurements (Wave 0, 2026-12-15)

Branch `feature/redesign-bilingual` @ `8b6fb3b`, ahead of origin by 3, clean tree.

## Tests

- `pytest backend/tests -q` → **62 passed** (4.23 s, shuffled/default order)
- `pytest backend/tests -q -p no:randomly` → **62 passed** (4.27 s, fixed order)
- Warnings: PyJWT short test key, Starlette TestClient cookie deprecation (pre-existing).

## Truth checks (10+ claims re-verified by running code)

| # | Claim | Verdict |
|---|---|---|
| 1 | Default bootstrap admin password in force? | **Yes** — `.env` value equals built-in default (checked by equality, never printed) and seeded super-admin hash verifies against it. |
| 2 | `JWT_SECRET` in `.env` random? | **Yes** — 48 chars, != built-in default (value never printed). |
| 3 | `.env` loading from project root | Verified — `config.py` loads `<root>/.env` override=False; relative SQLite resolved against `backend/`. |
| 4 | Stale DB archive | Verified — `_archive/oxycarebd-root-legacy.db` exists, its `plans` table lacks `price_usd` (pre-backfill schema). |
| 5 | Price backfill | Verified — live DB: Pro 499 BDT / 900 USD-cents, Business 1499 / 2500. |
| 6 | Currency matrix | Verified in code+tests — SSLCommerz=BDT major, Stripe/Paddle=USD cents, enforced server-side. |
| 7 | Public `/api/debug/connections` | **Verified leak** — unauthenticated 200, returns publish path, DB type, JWT-configured bool. → Wave 2.11. |
| 8 | Public media by sequential id | **Verified** — `GET /media/{int}` no auth, enumerable. → Wave 2.9. |
| 9 | Upload validation | **Verified weak** — extension-only check (`ALLOWED_MEDIA`), no magic bytes, stores raw bytes (EXIF intact). → Wave 2.9. |
| 10 | Test isolation | **Verified weak** — one import-time engine from env; every test module shares one temp DB file + one publish dir. → Wave 1.2. |
| 11 | Redis / `/healthz` / `/api/langs` exist (commit `0df4537`) | **False** — grep empty; probes 404. See `KNOWN_DISCREPANCIES.md`. |
| 12 | Banglish keys 315 each | **Verified** — flattened bn-mix=315, en=315; `check_banglish.py` passes. |
| 13 | Security headers present | **False** — `/`, `/app`, `/api/health` return no CSP/`nosniff`/etc. → Wave 2.2. |
| 14 | Plan limits enforced | **False** (displayed only). → Wave 2.10. |
| 15 | Token in localStorage, 7-day JWT | Verified in baseline `panel.js`/`security.py` (7-day `exp`). → Wave 2.1. |

## Response headers at baseline

| Route | Status | Notable headers |
|---|---|---|
| `/` | 200 | `vary: Cookie`, no CSP/nosniff/Referrer-Policy |
| `/app` | 200 | same |
| `/api/health` | 200 | content-type/length only; body leaks `env`+`payment_mode` |
| `/api/debug/connections` | 200 (public!) | see truth check 7 |
| `/healthz`, `/api/langs` | 404 | claimed by `0df4537`, do not exist |
| published site `/site/<sub>/` | 200 when published | no CSP (generated page has inline `<style>` by design) |

## Sizes (raw → gzip)

| Asset | Raw | Gzip |
|---|---|---|
| `frontend/index.html` | 18,311 | 3,555 |
| `frontend/landing.html` | 14,294 | 3,429 |
| `assets/css/theme.css` | 9,754 | 2,796 |
| `assets/css/fonts.css` | 5,794 | 539 |
| `assets/css/landing.css` | 4,231 | 1,253 |
| `assets/css/panel.css` | 3,358 | 1,074 |
| `assets/js/panel.js` | 35,204 | 7,900 |
| `assets/js/i18n.js` | 5,863 | 2,131 |
| `assets/js/ui.js` | 4,632 | 1,609 |
| `assets/js/landing.js` | 2,534 | 1,075 |
| `assets/js/contact.js` | 1,736 | 660 |
| `assets/i18n/bn-mix.json` | 25,021 | 6,264 |
| `assets/i18n/en.json` | 16,012 | 5,249 |
| Fonts total (bundled woff2) | ~955 KB all frontend files | — |

Cold-start split: previous run reported 126.7 s total on a fresh copy (venv +
install + boot not split in that report). Wave 0 re-measure of boot-to-healthy
on the *existing* venv: TestClient import+requests ≈ 1.2 s. Full fresh-copy
split is re-recorded at Wave 6 acceptance (not repeated here to avoid
destroying the working venv).

## Backend lines per module (baseline)

| Module | Lines |
|---|---|
| `main.py` | 1,359 |
| `translate.py` | 228 |
| `render.py` | 185 |
| `models.py` | 175 |
| `config.py` | 151 |
| `i18n.py` | 107 |
| `migrations.py` | 76 |
| `security.py` | 66 |
| `database.py` | 27 |

## Routes

54 operations exported to `docs/ROUTES.md`.

## Wave 4 performance budget (measured)

| Asset | Raw | Gzip | Budget |
|---|---|---|---|
| Panel initial JS (`app/store/api/router/components/charts`) | 39,973 | 12,917 | ≤ 120 KB gzip ✓ |
| All panel JS incl. lazy views | — | 39,807 | — |
| Panel CSS (`theme+panel+fonts.css`) | — | 6,116 | ≤ 40 KB gzip ✓ |

Baseline comparison: old monolithic `panel.js` alone was 35,204 raw / 7,900
gzip, but it was a single blocking script with no lazy views; the Wave-4
shell loads only the 12.9 KB gzip core up front and lazy-loads each view
module on navigation. Fonts are preloaded for critical weights via
`fonts.css` with `font-display: swap` (bundled woff2, unchanged).

## Wave 6 measurements

- **Fresh-copy cold start** (clean temp copy, launcher steps timed):
  venv creation 4.9 s + `pip install -r backend/requirements.txt` 42.2 s +
  boot-to-healthy (`/api/health` 200) 16.1 s = **63.1 s total**
  (Wave 0 baseline report: 126.7 s unsplit).
- **Load smoke** (`scripts/load_smoke.py`, re-run at Wave 6): 50 concurrent
  in-process requests over `/`, `/app`, `/api/health`, `/site/<sub>/`,
  `/api/plans` → 50×200, p50 ≈ 86 ms, p95 ≈ 129 ms; analytics flush lost
  0 of 10 site hits; no SQLite lock failures.
