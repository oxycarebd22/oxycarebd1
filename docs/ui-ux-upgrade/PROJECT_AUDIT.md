# OxyCare BD — Project Audit (Phase 0)

> Audit date: 15 December 2026 · Branch: `feature/redesign-bilingual` ·
> HEAD: `091c2b01cf66e5e8e1d56cca44d37971a9fcfe3b` · Version: v2.0.0
> Sources: `FINAL_PROJECT_REPORT.md`, `README.md`, source inspection, live DB (read-only).

## 1. Git state (verified before changes)

| Item | Value |
|---|---|
| Branch | `feature/redesign-bilingual` |
| HEAD | `091c2b0 fix: docker publish dir crash, e2e theme flake, alembic warning, dev.ps1, favicon` |
| Remote | `origin https://github.com/oxycarebd22/oxycarebd1.git` |
| Uncommitted | `M docs/screenshots/v2/*` (3 PNGs), `?? CLIENT_PRESENTATION.html`, `?? FINAL_PROJECT_REPORT.md` — pre-existing user files, preserved untouched |
| Backup | `backups/ui-ux-upgrade-2026-12-15-pre-uiux/` (150 files; DB copied via SQLite backup API; SHA256 in `MANIFEST.txt`) |

## 2. Stack (must not change)

Python 3.12+ · FastAPI · SQLAlchemy · SQLite (dev) / PostgreSQL (prod) · Alembic
0001–0003 · Pytest (116 tests) + Playwright e2e · Docker + Caddy.
Frontend: vanilla HTML/CSS/JS ES-modules, **no build step, no framework**.
Fonts bundled locally (Inter + Noto Sans Bengali woff2). No Google Fonts.

## 3. Current surface inventory

| Area | Files | State |
|---|---|---|
| Landing `/`, `/landing` | `frontend/landing.html`, `assets/css/landing.css`, `assets/js/landing.js` | Functional but plain: text hero + simple mockup, 3 steps, 8 text-only features, 4 iframe template previews, DB-backed pricing (JS fetch `/api/plans`, static fallback matches DB), 4 FAQs, CTA band. No template filter/search, no preview modal/device toggle, no theme toggle, no SVG illustration system. |
| Public pages | `frontend/pages/{about,contact,terms,privacy,refund,cookies,404}.html` via `routers/pages.py` | Working; contact form live (`POST /api/contact`). |
| Panel `/app` | `frontend/index.html` + `assets/js/panel/` (11 views, `routes.json` 20 routes) | Overview KPIs/sparklines/onboarding, sites CRUD, editor (draft autosave, live preview, desktop/tablet/mobile toggle, versions/rollback), media library, billing/invoices, tickets, notifications, settings/security, staff + admin views. Already solid; polish only. |
| Templates (4) | `backend/app/render.py` (186 lines), preview route `routers/public.py:44` | 4 distinct but minimal layouts sharing one CSS head. Business: hero+services/about/contact cards repeating hero text. Portfolio: hero+projects grid. Shop: hero+3 feature cards+CTA. Landing: hero+about. No per-category section depth (team, products, pricing, galleries) because… |
| Data model | `backend/app/models.py`, `schemas.py`, `routers/sites.py` | `Site` direct fields **only**: `template, title, hero_text, color, hero_image_id, source_lang` + `translations` JSON (title/hero per lang) + free-form `draft` JSON. `_apply_values` applies only direct fields; publish re-syncs draft from live columns (extra draft keys dropped). **No product/team/project/skill/section fields exist.** Adding CRUD sections genuinely requires schema + migration design → documented as remaining work, not faked. |
| Plans/pricing | `plans` table + `/api/plans`; seeded in `services/bootstrap.py` | Free ৳0/$0 · 1 site · 100 MB · Pro ৳499/$9.00 · 5 sites · 5 GB · Business ৳1,499/$25.00 · 25 sites · 25 GB. Verified in live DB. Landing JS renders from API; static fallback identical. |
| Payments (platform) | `routers/billing.py`, `services/billing.py` | Manual bKash/Nagad/bank (admin verify) + SSLCommerz (BDT) / Stripe (USD) checkout + idempotent webhooks + invoices. **Customer-shop checkout does not exist** (no product/order models for published shops) — shop template must not pretend otherwise. |
| Auth/roles | `routers/auth.py`, `deps.require_role` | Roles `user|employee|admin|super_admin`; rotating refresh sessions, TOTP 2FA, lockout, audit log. Untouched by this upgrade. |

## 4. Template categories (actual inventory)

Exactly **one template per category, 4 total** — counts displayed anywhere must say this:

| Key | Category | Preview URL | Test markers (`test_templates.py`) |
|---|---|---|---|
| `business` | Business | `/templates/business/preview` | `data-template="business"`, `id="services"`; must NOT contain `id="cta"` |
| `portfolio` | Portfolio | `/templates/portfolio/preview` | `data-template="portfolio"`, `id="projects"`; must NOT contain `id="services"` |
| `shop` | Shop | `/templates/shop/preview` | `data-template="shop"`, `id="cta"`; must NOT contain `id="projects"` |
| `landing` | Landing Page | `/templates/landing/preview` | `data-template="landing"` |

All four pages: escaped user strings, viewport meta, OG tags, `Powered by OxyCare BD`
footer (localized), per-language content resolution, hero image via `/media/<public_id>`.

## 5. Hard constraints discovered (quality gates)

1. **116 pytest tests must keep passing** — incl. `test_templates` distinctness/markers,
   `test_wave4_ui` (preview CSP `default-src 'none'`, landing contains
   `/templates/business/preview` + JSON-LD), `test_frontend_links` zero-dead-controls.
2. **Zero-dead-controls audit** (`scripts/check_links.py`): every internal href → HTTP 200;
   every `#anchor` id exists; every static `<button>` wired (submit-in-form, or its `id` /
   `data-*` attr name appears in a loaded script); forbidden claims banned
   (`ai-powered`, `10+ templates`, `99.9%`, `500+`, `50+ users`).
3. **Banglish gate** (`scripts/check_banglish.py`): en/bn-mix key parity; bn strings >3 words
   must contain Bengali script; glossary terms stay English (Website, Template, Dashboard,
   Publish, Login, Plan, Site, Media, Support, Payment, Email, Domain, Account, Billing,
   Preview…); আপনি form only; no mixing `.` and `।` in one sentence; every `data-i18n` key
   used in any `frontend/**/*.html` must exist in **both** dictionaries.
4. **Contrast gate** (`scripts/check_contrast.py`) and `ruff check` per release.
5. Pricing must stay DB-backed (`/api/plans`); static fallback values must equal seed values.
6. No invented testimonials, partners, certifications, or statistics anywhere.

## 6. What must not break

Auth/session flows · draft-vs-live publishing (D8) · preview tokens · versions/rollback ·
soft-delete/restore · plan limits + email-verification gates · manual + online payments ·
invoices · media pipeline/quotas · tickets/notifications · admin/staff permission matrix ·
i18n negotiation (bn-mix default) · `published_sites/` output format · all 116 tests.

## 7. Upgrade scope decision (honest)

This pass delivers: landing redesign + design-system extension, template showcase with
filter/search + preview modal with device sizes, dedicated `/templates` gallery page,
visually distinct enriched template layouts driven by existing fields, editor/sites
template-picker polish, panel CSS polish. It does **not** invent product/team/project CRUD,
shop checkout, or new DB fields — those need a schema/migration design and are listed in
`REMAINING_TASKS.md` with the exact model changes required.
