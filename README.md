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

Manual (any platform):

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
python -m pytest tests/ -q
python ../scripts/check_banglish.py   # Banglish quality gates
python ../scripts/check_links.py      # live zero-dead-controls audit (server must be up)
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

Existing databases are migrated on startup by `backend/app/migrations.py`
(adds missing columns, backfills plan USD prices: Pro $9.00, Business $25.00).

## What is implemented

- Auth (register/login/JWT), roles `user | employee | admin | super_admin`
- Sites: create → edit (title/hero/color/template/hero image) → **publish**
  (4 distinct templates: Business, Portfolio, Shop, Landing) → served at
  `/site/<subdomain>/`, in the site's language (Banglish/English versions)
- Plans: Free ৳0 / Pro ৳499 ($9.00) / Business ৳1,499 ($25.00), monthly
- Payments: manual (bKash/Nagad/bank, admin verifies) and online —
  **SSLCommerz = BDT only, Stripe = USD only (enforced server-side)** — plus invoices
- Media library (images ≤ 5 MB), support tickets with staff replies
- Admin panel (users, payments queue, contact messages, employees) + staff views
- Public pages: `/about`, `/contact` (working form), `/terms`, `/privacy`,
  `/refund`, `/cookies` (drafts — lawyer review required before launch)
- Auto-translation of customer site text with glossary-term protection and caching
  (provider is `none` by default; failures never block publishing)

Honest limits: plan limits are displayed but not enforced, there is no yearly
billing, no recurring auto-renewal, custom domains, email verification, or
password reset yet.

## Tests

62 tests: auth/publish flow, payments + currency matrix, migrations/backfill,
config guard, editor/media, i18n negotiation, Banglish quality gates,
translation protection/cache/timeouts, template distinctness, and the
zero-dead-controls frontend audit. Screenshots (360/768/1280 px, Banglish/English,
light/dark) are in `docs/screenshots/`.

## Layout

- `backend/app/` — `main.py` (API + serving), `config.py`, `models.py`,
  `migrations.py`, `render.py` (4 templates), `i18n.py`, `translate.py`, `security.py`
- `frontend/` — `landing.html` (homepage), `index.html` (panel), `pages/`,
  `assets/css|js|i18n|fonts` (fonts are bundled locally, no Google Fonts)
- `scripts/` — `check_banglish.py`, `check_links.py`
- `_archive/` — retired files (old root database)
