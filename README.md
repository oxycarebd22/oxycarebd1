# OxyCare BD — Website Publisher Platform

Multi-user platform: people create websites in a control panel and publish them live.
The whole site speaks **Banglish by default** (Bengali script with English technical
terms): `আপনার Website এখন Live!` Visitors never click a language button — the default
voice is Banglish for everyone, and plain English is available with `?lang=en`.

## Run locally — one double-click (Windows)

Double-click **`START_HERE.bat`** in the project root. It:

1. finds Python (`py -3`, then `python`) — prints a fix message if missing
2. creates `.venv` and installs `backend/requirements.txt` only when it changed
3. copies `.env.example` to `.env` if needed and generates a random JWT secret
   when the template default is still present (never printed)
4. starts the server in a window titled “OxyCare BD Server”
5. polls `/api/health` until healthy (30 s max), then opens the **homepage**

A second double-click just reopens the homepage (no duplicate server).
Stop the server with **`STOP_SERVER.bat`**.

- Home: `http://127.0.0.1:8000/` · Panel: `http://127.0.0.1:8000/app` ·
  Sign up: `/app?mode=register` or `/app#signup` · API docs: `/docs`

Manual (any platform) — always run from the project venv, never the system
Python (system Python has none of the dependencies; `START_HERE.bat` creates
`.venv` and installs `backend/requirements.txt` for you, or do it once with
`py -3 -m venv .venv` and `.venv\Scripts\python -m pip install -r backend\requirements.txt`):

```bash
# Windows PowerShell (from the project root)
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend
.venv\Scripts\python.exe -m pytest backend/tests -q
.venv\Scripts\python.exe scripts/check_banglish.py   # Banglish quality gates
.venv\Scripts\python.exe scripts/check_links.py      # live zero-dead-controls audit (server must be up)
```

## Configuration

`.env` is loaded explicitly from the project root (the app works from any working
directory). The database defaults to an absolute path to `backend\oxycarebd.db`;
a relative `sqlite:///` URL in `.env` is resolved against `backend\`.
In production (`APP_ENV=production`) the app refuses to start with the built-in
default JWT secret or bootstrap admin password.

Key variables (see `.env.example` for all): `DATABASE_URL`, `BASE_DOMAIN`,
`PUBLIC_SCHEME` (http local / https production), `COMPANY_NAME`, `COMPANY_ADDRESS`,
`SUPPORT_EMAIL`, `SUPPORT_PHONE`, `SHOW_LANG_SWITCH` (hidden by default),
`TRANSLATE_PROVIDER` (`none|libretranslate|deepl|google|custom_http`),
`TRANSLATE_API_URL`, `TRANSLATE_API_KEY`, `TRANSLATE_TIMEOUT_SECONDS`,
`SOCIAL_FACEBOOK` … (social icons render only when set), payment keys.

Existing databases are migrated by Alembic (`backend/app/migrate.py` backs up
the SQLite file, then upgrades to head — currently `0015_ticket_assignee_fk`).
Plan seed prices: Pro ৳499 ($9.00) / Business ৳1,499 ($25.00). SQLite engines
enable `PRAGMA foreign_keys=ON` per connection (`backend/app/database.py`);
PostgreSQL remains the deployment target and is not exercised by SQLite tests.

## What is implemented (v2.0.0)

- Auth with rotating refresh sessions, email verification/reset, TOTP 2FA
  (required for admins in production), lockout + rate limiting, roles
  `user | employee | admin | super_admin`, append-only audit log
- Sites: create → draft editor with **live preview** → publish (4 templates:
  Business, Portfolio, Shop, Landing), versions + rollback, soft delete +
  restore, served at `/site/<subdomain>/` (or subdomain routing when flagged)
  in Banglish/English
- Plans enforced (site counts + storage quotas): Free ৳0 / Pro ৳499 ($9.00) /
  Business ৳1,499 ($25.00), monthly or yearly (yearly = 10× monthly, i.e.
  2 months free); unified invoices (`OXY-YYYY-000001`)
- Custom domains: plan-gated (`custom_domain` on plans), DNS-TXT verification,
  served via host routing — live activation still needs a real domain/DNS/TLS
- Payments: manual (bKash/Nagad/bank, admin verifies/rejects with reason,
  verify creates subscription + invoice) and online —
  **SSLCommerz = BDT only, Stripe = USD only (enforced server-side)**
- Media library: random public URLs, magic-byte validation, Pillow
  re-encode (EXIF strip), thumbnails, alt text, quotas
- Support tickets v2 (user replies, internal notes, assignee, canned
  replies, SLA first-response), notifications, announcements, activity feed
- Dashboards: user overview, staff queue, admin analytics (MRR/revenue/
  conversion/churn/funnel per currency), users/plans/payments with
  reconciliation, audit log, system health — all from real data
- Public pages: `/about`, `/contact` (working form), `/terms`, `/privacy`,
  `/refund`, `/cookies` (drafts — lawyer review required before launch),
  plus `/sitemap.xml` and `/robots.txt`
- Auto-translation of customer site text with glossary-term protection and caching
  (provider is `none` by default; failures never block publishing)

Honest limits: no recurring auto-renewal at the payment gateway and no
refunds/proration. Yearly billing and custom-domain management code exist,
but live payment activation needs merchant accounts/keys and live custom
domains need operator DNS/TLS — local/mock tests do not prove either
(see `CONNECTION_GUIDE.md` and
`docs/implementation/NEXT_STEP_FULLSTACK_ROADMAP.md` Phase 5).

Deployment boundary: the GitHub Pages site
(`https://oxycarebd22.github.io/oxycarebd1/`, built by
`scripts/build_pages.py`) is a **static preview only** — it cannot run
sign-in, publishing, payments, or mail, and its panel disables those
actions. The real app is FastAPI + database served from your own host.

## Tests

170 tests (`pytest backend/tests -q`, verified 2026-12-16 at source
`5e2273a`): auth/publish flow, payments + currency matrix, yearly billing,
custom domains, migrations/Alembic, SQLite foreign-key enforcement, config
guard, editor/media, i18n negotiation, Banglish gates, translation
protection, templates, zero-dead-controls audit, Security Lab regressions,
invoices/scheduler/analytics/drafts, UI/perf/contrast, permission matrix,
subdomain routing, and Playwright e2e.
Screenshots (360/768/1280 px, Banglish/English, light/dark) are in
`docs/screenshots/v2/`. Quality gates per wave: pytest ×2 (shuffled +
fixed), `ruff check`, `scripts/check_banglish.py`, `scripts/check_links.py`,
`scripts/check_contrast.py`. See `docs/UPGRADE_PROGRESS.md`.

## Layout

- `backend/app/` — `main.py` (app factory), `routers/`, `services/`,
  `config.py`, `models.py`, `render.py` (4 templates), `i18n.py`,
  `translate.py`, `security.py`; Alembic in `backend/alembic/`
- `frontend/` — `landing.html` (homepage), `index.html` (panel shell),
  `pages/`, `assets/js/panel/` (ES modules + `routes.json`),
  `assets/css|i18n|fonts` (fonts are bundled locally, no Google Fonts)
- `scripts/` — quality gates, `seed_demo.py`, `load_smoke.py`, `dev.ps1`
- `_archive/` — retired files (old root database)
- Docs: `docs/ARCHITECTURE.md`, `API.md`, `SECURITY.md`, `SECURITY_LAB.md`,
  `RUNBOOK.md`, `ERROR_CODES.md`, `API_CHANGELOG.md`, `DECISIONS.md`
- Next full-stack roadmap: `docs/implementation/NEXT_STEP_FULLSTACK_ROADMAP.md`
