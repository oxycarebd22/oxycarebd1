# OxyCare BD — Final Project Report

> **Complete A–Z report: what this project is, how it works, the backend, the frontend,
> the database, payments, security, tests, deployment, honest limits, and the launch
> roadmap — everything in one file.**

| Item | Detail |
|---|---|
| **Project** | OxyCare BD — Website Publisher Platform (multi-user SaaS) |
| **One-line definition** | A customer signs up → creates a website in a control panel → publishes it live → pays monthly → staff support them. The owner controls everything from the Admin Panel. |
| **Report date** | 15 December 2026 |
| **Location** | `C:\Users\windows11\Downloads\New folder\oxycarebd` |
| **Version** | v2.0.0 (`backend/app/config.py` — `app_version = "2.0.0"`) |
| **Git** | Branch `feature/redesign-bilingual`, HEAD `091c2b0` — *"fix: docker publish dir crash, e2e theme flake, alembic warning, dev.ps1, favicon"* |
| **Verified test run** | `pytest backend/tests -q` → **116 passed, 3 warnings, 51.69 s** (run for this report) |
| **Live database** | `backend/oxycarebd.db` (SQLite, 299 KB) — inspected read-only for this report |
| **Companion file** | `CLIENT_PRESENTATION.html` (same folder) — the slide version of this report for presenting to a client; this `.md` is the full written record |
| **Superseded file** | `PROJECT_ANALYSIS_REPORT.md` in this folder describes the old pre-v2 prototype (18 tests / 10 tables) and is **stale** — do not quote its numbers |

---

## Table of contents

1. [Executive summary](#1-executive-summary)
2. [Business & product overview](#2-business--product-overview)
3. [Users, roles & permissions](#3-users-roles--permissions)
4. [What the visitor/customer sees (pages & screens)](#4-what-the-visitercustomer-sees-pages--screens)
5. [System architecture](#5-system-architecture)
6. [Technology stack](#6-technology-stack)
7. [Frontend deep dive](#7-frontend-deep-dive)
8. [Backend deep dive (routers & services)](#8-backend-deep-dive-routers--services)
9. [Flowchart — how a website goes live](#9-flowchart--how-a-website-goes-live)
10. [Flowchart — how payment works](#10-flowchart--how-payment-works)
11. [Plans & pricing](#11-plans--pricing)
12. [Database deep dive (26 tables)](#12-database-deep-dive-26-tables)
13. [Files on disk: published sites & media](#13-files-on-disk-published-sites--media)
14. [Security design](#14-security-design)
15. [Language: Banglish default, English, auto-translation](#15-language-banglish-default-english-auto-translation)
16. [Background jobs, analytics, notifications](#16-background-jobs-analytics-notifications)
17. [Quality: tests & quality gates](#17-quality-tests--quality-gates)
18. [Repository & file inventory](#18-repository--file-inventory)
19. [Configuration (.env)](#19-configuration-env)
20. [Deployment (Docker / Caddy / production)](#20-deployment-docker--caddy--production)
21. [Honest status: ready today vs not yet](#21-honest-status-ready-today-vs-not-yet)
22. [Roadmap & launch checklist](#22-roadmap--launch-checklist)
23. [How to run, stop & test](#23-how-to-run-stop--test)
24. [Appendix A — all routes grouped](#appendix-a--all-routes-grouped)
25. [Appendix B — database tables at a glance](#appendix-b--database-tables-at-a-glance)
26. [Appendix C — key source files](#appendix-c--key-source-files)

---

## 1. Executive summary

OxyCare BD is a **working v2.0.0 SaaS prototype that is feature-complete for a private
beta/demo** and **code-ready for a public launch**, pending only things that must come
from the business owner:

- SSLCommerz / Stripe merchant accounts and their API keys (typed into the server `.env` only)
- A domain name + VPS server + wildcard DNS/TLS for real subdomain websites
- Real SMTP email account
- Lawyer review of the legal pages

Everything else — signup, login security, site editor, publishing, media library,
manual + online payment logic, invoices, support tickets, staff/admin panels,
analytics, audit log, notifications, scheduler — is built and covered by **116 automated
tests, all passing**.

Key numbers (verified 15 Dec 2026):

| Metric | Value |
|---|---|
| Documented routes (pages + API) | 121 (`docs/ROUTES.md`) |
| Database tables | 26 application tables (+ `alembic_version` = 27 in SQLite) |
| Automated tests | 116 passing in 17 files |
| Project files (excl. `.venv`/caches/binaries) | 200 |
| Source lines | Python 10,304 · Markdown docs 3,486 · JavaScript 2,945 · HTML 1,030 · CSS 498 |
| Backend structure | 9 routers · 13 services · app factory (`create_app`) |
| Frontend structure | 20 panel routes · 11 views · 7 public pages + landing |
| Live local data | 4 users · 3 sites · 3 plans — **demo/test data only, no real customers or revenue yet** |

---

## 2. Business & product overview

### 2.1 The problem

Local Bangladeshi businesses (shops, clinics, coaching centres, freelancers, agencies)
need a website but cannot hire a developer, buy hosting, or manage servers. OxyCare BD
lets them publish a professional-looking website by themselves: pick a template, type
their text, upload photos, click Publish.

### 2.2 The business model

Monthly subscription, enforced in code:

| | Free | Pro | Business |
|---|---|---|---|
| BDT / month | ৳0 | ৳499 | ৳1,499 |
| USD / month | $0 | $9.00 (900 cents) | $25.00 (2,500 cents) |
| Max sites | 1 | 5 | 25 |
| Storage | 100 MB | 5 GB (5,120 MB) | 25 GB (25,600 MB) |
| Custom-domain field on plan | no | yes* | yes* |

\*The plan field exists; real custom-domain DNS/TLS routing is a launch step (see §21–22).
Seeded in `backend/app/services/bootstrap.py:16-18`.

**Over-limit policy (after a downgrade):** existing published sites keep working;
creating a new site, or newly publishing a draft beyond the limit, is blocked with a
structured, user-friendly error (`backend/app/services/plans.py:42-72`).

### 2.3 Language identity

The whole product speaks **Banglish by default** — Bengali script with English technical
terms (`আপনার Website এখন Live!`, "আপনি" form, Latin digits). Visitors never click a
language button. Plain English is available with `?lang=en` or a cookie. Customer
websites can store both a Bangla-mix and an English version (§15).

### 2.4 The core loop (the whole product in 9 steps)

1. Visitor lands on `/` (marketing homepage) or `/app` (panel).
2. User registers/logs in; receives JWT access + rotating refresh session; admins may be challenged for TOTP 2FA.
3. User creates a site: name, subdomain, template (`business|portfolio|shop|landing`), title, hero text, colour, optional hero image.
4. User edits a **draft** with live preview; uploads media to the library.
5. User clicks **Publish** → server renders a real HTML file → site is live at `/site/<subdomain>/`.
6. User buys a plan: manual bKash/Nagad/bank order (admin verifies) **or** online checkout (SSLCommerz BDT / Stripe USD, webhook auto-upgrades).
7. User opens support tickets; staff reply (internal notes stay hidden), assign, resolve/close.
8. Owner sees visitor stats per site; receives notifications; admin sees MRR/revenue/churn/funnel.
9. Scheduler expires subscriptions and sends 7d/1d expiry warnings; expired users drop to Free safely.

---

## 3. Users, roles & permissions

Four roles, stored on `users.role` (`backend/app/models.py:19`), enforced server-side on every route (`require_role`, permission-matrix tests in `backend/tests/test_wave5_matrix.py`):

| Role | Who | Can do |
|---|---|---|
| `user` | Paying/free customer | Own sites, media, billing, invoices, tickets, notifications, own security settings |
| `employee` | Support staff | Staff dashboard, user list (read), tickets (reply/assign/resolve), canned replies |
| `admin` | Business operator | Everything except promoting others to `super_admin`/role escalation + sensitive system actions |
| `super_admin` | Owner (bootstrap admin) | Full control including role changes, plan management, audit, reconciliation, system health |

Account states: `active | suspended` (suspended users are blocked at auth, `status` checked in `get_current_user`). Email verification is enforced for site creation/publishing (`require_verified`, `services/plans.py:17`). Admins in production must enrol TOTP 2FA (`REQUIRE_ADMIN_2FA`, default true when `APP_ENV=production`).

---

## 4. What the visitor/customer sees (pages & screens)

| Area | Address | What happens there |
|---|---|---|
| Homepage (marketing) | `/`, `/landing` | Features, templates, pricing, sign-up CTA |
| Public pages | `/about` `/contact` `/terms` `/privacy` `/refund` `/cookies` | Company info, working contact form (§16), legal drafts (**lawyer review required before launch**) |
| 404 page | any unknown page path | Styled Banglish 404 (`frontend/pages/404.html`) |
| Control Panel | `/app` | Overview, My Sites, Editor, Media, Billing, Invoices, Support, Notifications, Settings, Security |
| Staff Panel | `/app#/staff` | Ticket queue, users, dashboard counts |
| Admin Panel | `/app#/admin…` | Users, plans, payments verify/reject, analytics, audit log + CSV export, announcements, contact inbox, reconciliation, system health, CSV exports |
| Customer's own website | `/site/<subdomain>/` (or `<sub>.<domain>` when subdomain routing is on) | The published site visitors see |
| Template previews | `/templates/{business\|portfolio\|shop\|landing}/preview` | Try a design before creating a site |
| SEO files | `/sitemap.xml`, `/robots.txt` | Generated |
| API docs (dev only) | `/docs`, `/redoc`, `/openapi.json` | Disabled in production (`backend/app/main.py:72-74`) |

Panel routes are defined in `frontend/assets/js/panel/routes.json` (20 routes: 11 user
screens + staff + 7 admin screens + editor/invoice detail routes). One SPA shell;
each view lazy-loads per route.

---

## 5. System architecture

One Python process serves everything: landing page, panel, API, generated customer
sites, and media. There is no separate frontend server, Redis, Celery, queue, object
storage, or CDN in the current design.

```mermaid
flowchart LR
    B[Browser / Phone<br/>Landing + Panel + Sites] --> MW[Security middleware<br/>CSP headers · body limit<br/>Subdomain rewrite flag]
    MW --> RID[Request-ID + settings sync]
    RID --> API[FastAPI backend — one process<br/>backend/app/main.py create_app]
    API --> R[9 routers]
    R --> S[13 services]
    S --> DB[(Database — SQLAlchemy<br/>SQLite locally → PostgreSQL live<br/>Alembic migrations 0001-0003)]
    S --> DISK[published_sites/ on disk<br/>HTML files + media store]
    S -->|"checkout / webhook"| GW[Payment gateways<br/>SSLCommerz BDT · Stripe USD]
    JOB[Scheduler jobs + DB locks<br/>expiry · warnings · analytics] --> S
    CADDY[Caddy + Docker in production<br/>HTTPS termination] --- API
```

```text
Browser (HTML/JS panel + public pages)
   │  HTTPS (production) / HTTP (local dev, same origin)
FastAPI app (uvicorn, app factory, per-app engine)
   ├── routers/    HTTP layer: validation, auth, role checks → JSON envelope
   ├── services/   business logic: publish, billing, plans(limits), security_ops,
   │               invoices, notify, analytics(buffered), jobs(scheduler),
   │               dashboard, email, bootstrap, site_logic, out(presenters)
   ├── models.py   26 SQLAlchemy tables
   ├── render.py   customer-site renderer (4 templates, escaped, bn-mix/en)
   ├── money.py    canonical Money(amount_minor, currency)
   ├── translate.py / i18n.py   language negotiation + translation cache
   └── security.py  PBKDF2 hashing + JWT
   │
   ├── SQLite file (dev)  ──or──  PostgreSQL (production, DATABASE_URL)
   ├── published_sites/<subdomain>/index.html   (generated customer sites)
   ├── published_sites/_media/                 (uploaded images)
   └── outbound HTTPS → SSLCommerz / Stripe APIs + webhooks back
```

**Process model:** `create_app(Settings)` in `backend/app/main.py:53` builds an isolated
app (own engine, session factory, rate limiter, analytics buffer) — this is what makes
the 116 tests isolated from each other. On startup (`lifespan`) the app runs Alembic
migrations (after a SQLite backup), optionally starts the scheduler, and on shutdown
flushes buffered analytics. DOCS/OpenAPI are disabled when `APP_ENV=production`.

---

## 6. Technology stack

From `backend/requirements.txt` (14 pinned ranges, no lock file):

| Layer | Technology |
|---|---|
| Language | Python 3.12+ (Docker `python:3.12-slim`; dev venv Python 3.15) |
| Web framework | FastAPI ≥0.115,<1.0 + Uvicorn `[standard]` |
| ORM / DB | SQLAlchemy ≥2.0,<3.0 · SQLite (dev) / PostgreSQL via `psycopg[binary]` (prod) |
| Migrations | Alembic ≥1.13,<2.0 (revisions 0001 baseline · 0002 security · 0003 data) |
| Validation | Pydantic ≥2.7,<3.0 |
| Auth | PyJWT (HS256) + PBKDF2-SHA256 password hashing (600k iterations, legacy verify+rehash) |
| Payments | `stripe` ≥7.0 SDK · SSLCommerz via HTTPS API (`httpx`) · Paddle = stub only |
| Images | Pillow ≥10,<14 (magic-byte validation, re-encode, EXIF strip, thumbnails) |
| QR (for 2FA setup) | `segno` |
| Config | `python-dotenv` (`.env` loaded explicitly from project root — `backend/app/config.py:15-23`) |
| Tests | pytest + FastAPI TestClient + Playwright e2e (skipped when browser unavailable) |
| Frontend | Vanilla HTML/CSS/JS ES-modules — **no React, no build step** |
| Production | Docker + Docker Compose (app + Postgres 16 + Caddy 2) |

---

## 7. Frontend deep dive

Directory `frontend/`:

- `landing.html` — marketing homepage (hero, features, templates, pricing, FAQ, CTA).
- `index.html` — panel shell (sidebar/topbar/auth screen); loads the ES-module panel.
- `pages/*.html` — `about, contact, terms, privacy, refund, cookies, 404` (+ `_styleguide` route).
- `assets/js/panel/` — modules: `app.js` (314 lines), `router.js`, `store.js`, `api.js`
  (fetch wrapper: base origin, `Authorization: Bearer`, error envelope handling),
  `components.js`, `charts.js` (hand-written SVG charts — no chart library),
  `routes.json` (20 routes), `views/` (11 lazy views: overview, sites, editor, media,
  billing, support, notifications, settings, security, staff, admin — admin view is the
  largest at 372 lines).
- `assets/js/` — classic scripts shared with public pages: `i18n.js`, `ui.js`,
  `landing.js`, `contact.js`.
- `assets/css/` — `theme.css` (209 lines, design tokens + dark/light), `panel.css`,
  `landing.css`, `fonts.css`.
- `assets/fonts/` — bundled locally: Inter (400–800 latin) + Noto Sans Bengali
  (400–700 bengali+latin) as `.woff2`. **No Google Fonts** — works offline.
- `assets/i18n/bn-mix.json` (44 KB) + `en.json` (29 KB) — full string dictionaries with
  parity enforced by `scripts/check_banglish.py`.

Responsive at 360 / 768 / 1280 px, light/dark themes. Screenshots for every
combination are committed in `docs/screenshots/` and `docs/screenshots/v2/`.
Accessibility gates: `scripts/check_contrast.py` (WCAG contrast), `scripts/check_links.py`
(live server required — zero dead controls on every page).

---

## 8. Backend deep dive (routers & services)

Entry point `backend/app/main.py` (142 lines) is wiring only: app factory, middleware
(`SecurityMiddleware`, `SubdomainMiddleware`, request-id), exception handlers (one JSON
envelope with `code` + `request_id` — `backend/app/errors.py`), router registration, and
the `/assets` static mount.

### 8.1 Routers (`backend/app/routers/`)

| File | Lines | Responsibility | Key routes |
|---|---|---|---|
| `auth.py` | 570 | Register/login/refresh/logout, rotating refresh families, email verify/reset, password change, TOTP 2FA enrol/verify/disable, session list/revoke, `/api/me/*` (usage, preferences, data export, activity) | `POST /api/auth/register\|login\|refresh\|mfa`, `GET /api/auth/me` |
| `admin.py` | 568 | Admin+employee dashboards, user management, site suspend/unsuspend, employee creation, audit log + CSV export, analytics overview (MRR/revenue/conversion/churn/funnel per currency), reconciliation, system health, CSV exports (users/invoices) | `GET /api/admin/dashboard`, `GET /api/admin/analytics/overview` |
| `billing.py` | 367 | Plans CRUD (create/update/archive), manual orders + admin verify/reject-with-reason, online checkout, SSLCommerz/Stripe webhooks (idempotent), invoices, subscription expire-check + expiry warnings | `POST /api/payments/checkout`, `POST /api/payments/webhook/stripe` |
| `sites.py` | 356 | Site CRUD, **draft vs live** editing, preview tokens, publish/unpublish, versions + rollback, soft-delete + restore, per-site stats | `POST /api/sites/{id}/publish`, `POST /api/sites/{id}/rollback/{version}` |
| `tickets.py` | 238 | Support v2: open/list, user+staff replies, internal notes, assign, resolve/reopen/close, canned replies, SLA first-response | `POST /api/tickets/{id}/replies` |
| `media.py` | 195 | Upload (validation pipeline §13), list, update alt text, delete (republishes affected sites) | `POST /api/media`, `GET /media/{public_id}` |
| `inbox.py` | 140 | Notifications inbox + unread count/read, announcements (active feed + admin CRUD), my activity feed | `GET /api/notifications` |
| `public.py` | ~130 | `/api/health`, debug connections (dev), template previews, serve published site at `/site/{subdomain}/`, public contact form POST | `GET /site/{subdomain}/` |
| `pages.py` | ~130 | Static pages: `/`, `/landing`, `/app`, `/about`, `/contact`, `/terms`, `/privacy`, `/refund`, `/cookies`, `/_styleguide`, `/sitemap.xml`, `/robots.txt` | `GET /` |

Full route list: Appendix A (121 routes, source of truth `docs/ROUTES.md`).

### 8.2 Services (`backend/app/services/`)

| File | Responsibility |
|---|---|
| `publish.py` | Atomic publish: render → write `index.html` → version snapshot (draft≠live, D8) |
| `billing.py` | Gateway checkout/verification logic, currency matrix, subscription upgrade |
| `plans.py` | Plan-limit + email-verification enforcement (site count, publish count, storage) |
| `security_ops.py` (295 lines) | Refresh-session families, single-use auth tokens, TOTP, login lockout, rate limiter, audit writer |
| `invoices.py` | Unified invoice numbering `OXY-YYYY-000001`, per-currency formatting, company snapshot |
| `notify.py` | Notification creation with dedupe keys (keys+params only, never rendered text) |
| `analytics.py` | Cookieless per-site visitor counting, 30-second buffered flush to `site_stats_daily` |
| `jobs.py` (242 lines) | In-process scheduler (asyncio + DB locks): subscription expiry, expiry warnings, analytics flush; runs recorded in `job_runs` |
| `dashboard.py` | User overview / staff queue / admin analytics aggregations from real data |
| `email.py` | SMTP sender; in dev (no SMTP host) mail is captured to an outbox instead of sent |
| `bootstrap.py` | `init_db`: migrate → seed 3 plans if empty → create bootstrap super-admin if absent |
| `site_logic.py` | Subdomain slugify/validation, ownership helpers |
| `out.py` | Presenters: DB row → API dict (single place that shapes responses) |
| `contact_rate.py` | Per-IP rate limit for the public contact form |

Shared modules: `config.py` (Settings dataclass + legacy constants synced per-request),
`database.py` (per-app engine/session factories), `deps.py` (`get_db`, `get_current_user`,
`require_role`, fresh-auth for sensitive actions), `money.py` (canonical money: BDT major
units vs USD cents normalised — this fixes the classic "৳499 shown as ৳4.99" class of bug),
`pagination.py` (list envelope), `security_headers.py` (CSP/headers/6 MB body limit/subdomain rewrite).

---

## 9. Flowchart — how a website goes live

```mermaid
flowchart LR
    A[Sign up / Log in] --> B[Create site<br/>name · subdomain · template]
    B --> C[Draft edit + live preview<br/>media upload to library]
    C --> D{PUBLISH<br/>plan-limit + verified check}
    D -->|over limit / unverified| X[Blocked with structured<br/>Banglish error]
    D -->|ok| E[Atomic publish<br/>render → write index.html<br/>save version snapshot]
    E --> F[LIVE ✓<br/>/site/subdomain/ or sub.domain]
    F --> G[Edit draft → Publish again<br/>or Rollback to any version]
    F --> H[Unpublish / Suspend / Delete<br/>visitor gets 404 instantly<br/>soft-delete can be restored]
```

Renderer details (`backend/app/render.py`, 186 lines): four distinct self-contained
templates (`business`, `portfolio`, `shop`, `landing`); every user string HTML-escaped;
colour validated as `#RRGGBB` (fallback `#2563eb`); hero image served as
`/media/<public_id>`; Open Graph tags + per-language content (`resolve_content`);
"Powered by OxyCare BD" footer in the visitor's language. Publishing writes the file
**atomically** (temp file + rename) and snapshots a `site_versions` row, so rollback is
one click and a failed write never leaves a half-written live page.

---

## 10. Flowchart — how payment works

```mermaid
flowchart TD
    U[User picks Pro / Business] --> M{Payment method}
    M -->|Manual: bKash / Nagad / bank| T[User submits order + Txn ID]
    T --> AD[Admin panel: Verify or Reject<br/>reject requires a reason]
    AD -->|Verify| P1[Order verified_with timestamps<br/>subscription created/extended 30d<br/>invoice OXY-YYYY-000001 issued]
    M -->|Online checkout| C[Gateway hosted page<br/>SSLCommerz BDT · Stripe USD]
    C --> W[Signed webhook returns<br/>server re-verifies with gateway]
    W -->|valid| P2[Session marked paid — idempotent<br/>duplicate webhook = already_processed<br/>plan upgrades + invoice issued]
    W -->|invalid| F[Event stored processed=false + error<br/>no plan change]
    P1 --> E[Scheduler daily:<br/>expiry warnings at 7d / 1d<br/>expired → user back to Free]
    P2 --> E
```

**Currency matrix — enforced server-side, not just in the UI:**

| Gateway | Currency | Amount stored | Pro | Business |
|---|---|---|---|---|
| SSLCommerz (BD cards/bKash) | **BDT only** ৳ | major units (499) | ৳499/mo | ৳1,499/mo |
| Stripe (international cards) | **USD only** $ | cents (900) | $9.00/mo | $25.00/mo |
| Manual (bKash/Nagad/bank) | BDT | major units | ৳499/mo | ৳1,499/mo |
| Paddle | — | — | **Stub (HTTP 501) — not offered** | — |

Security properties: checkout rejects Free plans and duplicate active subscriptions;
webhook events are deduplicated by gateway event id (`webhook_events.event_id` unique);
an invoice is created exactly once per paid source (unique `source_type+source_id`).
**Honest limits:** no yearly billing, no recurring auto-renewal at the gateway (each
payment buys a fresh 30-day period), no refunds/proration — see §21.

---

## 11. Plans & pricing

See §2.2 table. Extra detail:

- Money is canonicalised through `Money(amount_minor, currency)` (`backend/app/money.py`):
  BDT stored/compared in major units at the gateway boundary, USD in cents for Stripe;
  invoices format per currency correctly.
- Admins can create/update/archive plans (`POST/PUT /api/admin/plans`, `…/archive`);
  archived plans disappear from sale but existing subscribers keep their terms.
- Subscriptions: one row per user (`subscriptions.user_id` unique), 30-day
  `current_period_start → current_period_end`; expiry is handled by the scheduler
  (`expire-check` endpoint + daily job), downgrading the user to Free.

---

## 12. Database deep dive (26 tables)

**Engine:** SQLAlchemy models in `backend/app/models.py` (369 lines). Dev default is an
absolute-path SQLite file `backend/oxycarebd.db` (resolved from the code location, so the
working directory never matters — the old two-database problem is fixed). Production
uses PostgreSQL via `DATABASE_URL`. One process-wide engine per app; one session per
request (`get_db`, closed in `finally`). All timestamps are UTC `DateTime(timezone=True)`.

```mermaid
erDiagram
    PLANS ||--o{ USERS : "plan_id (current plan)"
    PLANS ||--o{ PAYMENT_ORDERS : "plan_id"
    PLANS ||--o{ PAYMENT_SESSIONS : "plan_id"
    PLANS ||--o{ INVOICES : "plan_id"
    PLANS ||--o{ SUBSCRIPTIONS : "plan_id"
    USERS ||--o{ SITES : "owner_id"
    USERS ||--o{ MEDIA : "owner_id"
    USERS ||--o{ PAYMENT_ORDERS : "user_id"
    USERS ||--o{ PAYMENT_SESSIONS : "user_id"
    USERS ||--o| SUBSCRIPTIONS : "user_id UNIQUE"
    USERS ||--o{ TICKETS : "user_id"
    USERS ||--o{ REFRESH_SESSIONS : "rotating families"
    USERS ||--o{ AUTH_TOKENS : "verify / reset"
    USERS ||--o{ NOTIFICATIONS : "user_id"
    USERS ||--o{ INVOICES : "user_id"
    USERS ||--o{ ACTIVITY_EVENTS : "user_id"
    MEDIA ||--o{ SITES : "hero_image_id (nullable)"
    TICKETS ||--o{ TICKET_REPLIES : "ticket_id"
    SITES ||--o{ SITE_VERSIONS : "site_id"
    SITES ||--o{ SITE_STATS_DAILY : "site_id + day"
    SITES ||--o{ VISITOR_HASHES : "cookieless uniques"
    INVOICES }o--|| SUBSCRIPTIONS : "via source_type/source_id"
```

### 12.1 Table groups

**Core (12):** `plans`, `users`, `sites`, `media`, `payment_orders`, `payment_sessions`,
`webhook_events`, `subscriptions`, `translations` (auto-translation cache), `contact_messages`, `tickets`, `ticket_replies`.

**Wave 2 security (4):** `refresh_sessions` (token families: `family_id`, `token_hash`,
`revoked_at` — reuse of a rotated token revokes the whole family), `auth_tokens`
(single-use, hashed, expiring verify/reset tokens), `audit_logs` (append-only: actor,
action, target, IP prefix, meta JSON — no update/delete endpoints), `security_events`.

**Wave 3 data backbone (10):** `invoices` (unique `number`, unique source), `notifications`
(unique `dedupe_key`), `site_stats_daily` (unique site+day; views/uniques/bots/referrers/devices),
`visitor_hashes` (unique site+day+hash), `site_versions`, `job_runs`, `job_locks`
(scheduler single-instance lock), `activity_events`, `announcements`, `canned_replies`.

Plus Alembic's own `alembic_version` table = **27 tables in the SQLite file**.

### 12.2 Live data (inspected for this report — demo data, no real customers yet)

| Table | Rows | Table | Rows |
|---|---:|---|---:|
| plans | 3 (Free/Pro/Business with USD prices backfilled: 0/900/2500) | invoices | 0 |
| users | 4 (1 super_admin + 3 test users, all Free) | notifications | 0 |
| sites | 3 (all `published`: shop/business templates, Bangla names) | site_stats_daily / visitor_hashes | 0 / 0 |
| audit_logs | 2 | site_versions | 0 |
| refresh_sessions | 2 | job_runs / job_locks | 0 / 0 |
| security_events | 2 | payment_orders / sessions / subscriptions | 0 / 0 / 0 |
| media, tickets, replies, translations, contact_messages, announcements, canned_replies, activity_events, auth_tokens, webhook_events | 0 each | | |

### 12.3 Migrations & backup

Alembic revisions in `backend/alembic/versions/`: `0001_baseline` (idempotent for legacy
`create_all` databases), `0002_security`, `0003_data_backbone`. On startup the app backs
up the SQLite file to `<dbdir>/backups/oxycarebd-<timestamp>.db` (newest 5 kept) then
runs `upgrade head` (`backend/app/migrate.py`). Downgrade one step is tested
(`alembic downgrade -1`). PostgreSQL: set `AUTO_MIGRATE=true` or run Alembic manually.
**Backup = copy the DB file + `published_sites/` together** (published HTML is
regenerable via Publish, but backing it up is faster).

### 12.4 Key invariants

- `sites.subdomain` unique; `users.email` unique; `media.public_id` unique (random public URL).
- One subscription per user; one invoice per payment source; one webhook processing per gateway event id.
- No FK cascade deletes — site deletion is **soft** (`deleted_at` + restore endpoint).
- No pagination-free dumps: admin lists use the pagination envelope (`backend/app/pagination.py`).

Full per-table column list: Appendix B.

---

## 13. Files on disk: published sites & media

- **Published sites:** `published_sites/<subdomain>/index.html` — one self-contained HTML
  file per site (CSS inline, image referenced by URL). Written atomically by
  `services/publish.py`. Backed up together with the DB; regenerable from DB content.
- **Media library:** `published_sites/_media/<owner>/<user>_<uuid><ext>` plus a generated
  thumbnail. Upload pipeline (`routers/media.py`): size cap (default 5 MB/file, 6 MB body
  limit) → magic-byte type sniffing (extension alone is never trusted) → Pillow
  **re-encode** (strips EXIF/metadata, neutralises polyglot files) → thumbnail → random
  12-char `public_id` URL `/media/<public_id>` → alt text. Storage quota checked against
  the owner's plan before accepting. Deleting an image clears it from any site hero and
  republishes affected sites.
- Serving: `/site/<subdomain>/` requires `status = published` **and** the file to exist;
  drafts/suspended/soft-deleted sites return 404 for visitors. Subdomain routing
  (`SITE_ROUTING=subdomain` + `BASE_DOMAIN`) rewrites `<sub>.<domain>/…` internally —
  flag exists, needs real DNS/TLS to prove (see §22).

---

## 14. Security design

| Control | Implementation |
|---|---|
| Passwords | PBKDF2-SHA256, 600k iterations, per-password salt; legacy hashes verified + transparently rehashed (`backend/app/security.py`) |
| Access tokens | Short-lived JWT (HS256), `Authorization: Bearer`; suspended/locked users rejected |
| Refresh tokens | Rotating families (`refresh_sessions`): each use mints a new token, old ones revoked; reuse = theft → whole family revoked; logout / logout-all / per-session revoke |
| Email flows | Single-use hashed tokens with expiry (`auth_tokens`): verify email, resend, forgot/reset password, change password, admin force-reset |
| 2FA | TOTP enrol/verify/disable with encrypted secret + hashed recovery codes; **required for admins in production** (`REQUIRE_ADMIN_2FA`) |
| Lockout & rate-limit | Failed-login counter + `locked_until`; in-app `RateLimiter` (`services/security_ops.py`); contact-form per-IP limit |
| Audit | Append-only `audit_logs` for admin/staff/security actions; CSV export for investigations (`GET /api/admin/audit/export.csv`) |
| HTTP hardening | CSP + security headers (`security_headers.py`), 6 MB request-body limit, request-id on every response, docs/OpenAPI hidden in production |
| Production guard | App **refuses to start** in production with the default JWT secret or default bootstrap admin password (`config.py:305-321`) |
| Media safety | §13 pipeline (magic bytes, re-encode, EXIF strip, quotas) |
| Data export | Users can export their own data (`GET /api/me/export`) |

A dedicated test file (`test_security_lab.py`, 18 tests) covers regressions: token reuse,
session revocation, lockout, header presence, production guards, media attacks.

---

## 15. Language: Banglish default, English, auto-translation

- **Default voice is Banglish (`bn-mix`) for everyone** — Bengali script + English tech
  terms. English via `?lang=en` (sets a cookie) or the (hidden-by-default) footer switch
  `SHOW_LANG_SWITCH=false`.
- Dictionaries: `frontend/assets/i18n/bn-mix.json` + `en.json`, checked for key parity and
  Banglish style rules by `scripts/check_banglish.py` (আপনি form, Latin digits, `।` ends…).
  Backend errors carry stable `code`s; clients translate by code first (`errors.*` keys).
- **Customer sites are bilingual:** a site stores `source_lang` (language the owner wrote
  in) + a `translations` JSON (`{"bn": {...}, "en": {...}}`); the renderer resolves
  title/hero per visitor language with graceful fallback.
- **Auto-translation (optional):** `translate.py` caches results in the `translations`
  table keyed by source hash, protects glossary terms (brand/tech words never translated),
  and supports providers `none|libretranslate|deepl|google|custom_http`
  (`TRANSLATE_PROVIDER`, default `none`). **Failures never block publishing.**

---

## 16. Background jobs, analytics, notifications

- **Scheduler** (`services/jobs.py`): in-process asyncio jobs guarded by DB locks
  (`job_locks`) so multiple workers cannot double-run; every run recorded in `job_runs`.
  Jobs: subscription expiry/downgrade, expiry-warning emails (7d/1d, deduped via
  notifications), analytics flush. Enabled by `SCHEDULER_ENABLED` (default on in production).
- **Analytics (cookieless, D7):** a site view increments a buffered counter
  (`AnalyticsBuffer`, 30 s flush, flushed again on shutdown); unique visitors via daily
  salted hashes (`visitor_hashes`) — no tracking cookies, bots separated, referrers/devices
  aggregated into `site_stats_daily`. Owners see it at `GET /api/sites/{id}/stats`.
- **Notifications:** typed, deduped (`dedupe_key`), stored as keys+params (rendered in the
  reader's language at display time). Inbox: list / unread-count / read / read-all.
- **Announcements:** admin-managed banners with severity + schedule window; active feed at
  `GET /api/announcements/active`.
- **Contact form:** public `POST /api/contact` → `contact_messages`; admin inbox to
  read/mark done; per-IP rate-limited. Also the dev-mode email outbox (`/api/dev/outbox`)
  captures mail when SMTP is unset — used by tests/e2e.

---

## 17. Quality: tests & quality gates

**116 tests, all passing** (verified run for this report). Distribution:

| Test file | Tests | Covers |
|---|---:|---|
| `test_security_lab.py` | 18 | Security regressions (tokens, lockout, headers, guards, media) |
| `test_wave4_ui.py` | 11 | Panel UI/UX rules, routing, charts, contrast hooks |
| `test_payments.py` | 10 | Checkout, webhooks idempotency, invoices, expiry downgrade |
| `test_wave3_data.py` | 10 | Invoices, scheduler jobs, analytics, drafts/versions, tickets v2 |
| `test_banglish.py` | 8 | Banglish quality gates on strings/dictionaries |
| `test_wave1_foundation.py` | 8 | App factory isolation, Alembic, API conventions |
| `test_currency_matrix.py` | 7 | SSLCommerz↔BDT / Stripe↔USD enforcement, Money units |
| `test_i18n.py` | 7 | `?lang=`/cookie negotiation, bn-mix default |
| `test_translate.py` | 7 | Translation cache, glossary protection, failure-is-safe |
| `test_config_guard.py` | 5 | Production refuses default secrets |
| `test_frontend_links.py` | 5 | Zero dead controls (route-aware) |
| `test_wave5_matrix.py` | 5 | Permission matrix across roles |
| `test_flow.py` | 4 | Register→create→publish→serve end-to-end, role 403s |
| `test_step2.py` | 4 | Editor republish, media lifecycle, suspend/ticket flow |
| `test_migrations.py` | 3 | Alembic baseline/upgrade/downgrade |
| `test_templates.py` | 2 | Four template renderers |
| `test_wave6_e2e.py` | 2 | Playwright browser e2e (skipped if browser unavailable) |
| **Total** | **116** | |

**Per-release quality gates:** pytest (also shuffled run) · `ruff check` · `scripts/check_banglish.py` ·
`scripts/check_links.py` (live server — zero dead controls) · `scripts/check_contrast.py`.
Docs: `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/ROUTES.md` (generated by
`scripts/export_routes.py`), `docs/SECURITY.md`, `docs/SECURITY_LAB.md`, `docs/RUNBOOK.md`,
`docs/DECISIONS.md` (D1–D11), `docs/ERROR_CODES.md`, `docs/UPGRADE_PROGRESS.md`.

---

## 18. Repository & file inventory

200 project files excluding `.venv/`, `.git/`, caches, `published_sites/` content and
`backups/`. By type: 70 `.py`, 32 `.png` (screenshots), 21 `.js`, 20 `.md`, 13 `.woff2`
fonts, 10 `.html`, 7 `.json`, 4 `.css`, 4 `.bat`, misc config/scripts.

| Area | Key contents |
|---|---|
| `backend/app/` | `main.py` (factory), `config.py`, `database.py`, `deps.py`, `errors.py`, `security_headers.py`, `models.py` (369 lines, 26 tables), `migrate.py`, `money.py`, `pagination.py`, `render.py`, `i18n.py`, `translate.py`, `security.py`; `routers/` (9 files, auth+admin largest at ~570 each); `services/` (13 files); `data/common_passwords.txt` (password blocklist) |
| `backend/alembic/` + `alembic.ini` | Migrations 0001–0003 |
| `backend/tests/` | 17 test files, 116 tests (`conftest.py` builds isolated temp-DB apps) |
| `backend/requirements.txt` | 14 dependencies (§6) |
| `frontend/` | `landing.html`, `index.html`, `pages/` (7 public pages), `assets/{js/panel,css,fonts,i18n}` (§7) |
| `scripts/` | `check_banglish.py`, `check_links.py`, `check_contrast.py`, `export_routes.py`, `gen_api_docs.py`, `seed_demo.py`, `load_smoke.py`, `dev.ps1` |
| `docs/` | Architecture/API/Routes/Security/Runbook/Decisions + `screenshots/` (32 PNGs incl. `v2/`) |
| Root | `START_HERE.bat`, `STOP_SERVER.bat`, `OPEN_IN_VSCODE.bat`, `Dockerfile`, `docker-compose.yml`, `Caddyfile`, `.env.example`, `README.md`, `OXYCAREBD_BLUEPRINT.md`, `OXYCAREBD_ROADMAP.md`, `pyproject.toml` (pytest/ruff config), `CLIENT_PRESENTATION.html`, this report |
| Runtime (git-ignored) | `backend/oxycarebd.db`, `published_sites/`, `backups/`, `.venv/`, `.env` |

---

## 19. Configuration (.env)

Loaded explicitly from the project root by `config.py` (works from any working directory).
Copy `.env.example` → `.env`; **never commit `.env`, never share secrets in chat.**

| Variable | Default / purpose |
|---|---|
| `JWT_SECRET` | Random-generated by `START_HERE.bat` on first run; **production refuses the built-in default** |
| `DATABASE_URL` | Default: absolute SQLite `backend/oxycarebd.db`; prod: `postgresql+psycopg://…` |
| `BASE_DOMAIN`, `PUBLIC_SCHEME` | `localhost:8000`/`http` locally; real domain/`https` in production |
| `APP_ENV` | `development` locally; `production` enables secret guard, hides docs, defaults 2FA+scheduler on |
| `BOOTSTRAP_ADMIN_*` | First-run super-admin (`admin@oxycarebd.local`); change the password immediately (flagged `must_change_password`) |
| `COMPANY_NAME/ADDRESS`, `SUPPORT_EMAIL/PHONE`, `SOCIAL_*` | Shown on public/legal pages; social icons render only when set — **fill real values before launch** |
| `SHOW_LANG_SWITCH` | `false` (Banglish is the default voice; switch hidden) |
| `TRANSLATE_PROVIDER` + API url/key/timeout | `none` by default (§15) |
| `PUBLISH_DIR` | `../published_sites` (Docker pins `/app/published_sites`) |
| `SMTP_HOST/PORT/USER/PASS/FROM` | Blank = dev outbox (mail logged, not sent) |
| `PAYMENT_MODE` | `manual` (manual orders always available) |
| `SSLCOMMERZ_STORE_ID/PASSWORD/SANDBOX` | BDT gateway keys (server-only) |
| `STRIPE_SECRET_KEY/WEBHOOK_SECRET/PUBLISHABLE_KEY` | USD gateway keys (server-only) |
| `PADDLE_*` | Present in config but **not implemented** |
| `AUTO_MIGRATE`, `SCHEDULER_ENABLED`, `REQUIRE_ADMIN_2FA` | Wave 2/3 ops switches (§12.3, §16, §14) |
| `SITE_ROUTING` | `path` (default) or `subdomain` |
| `DISPLAY_TIMEZONE`, `REQUEST_BODY_LIMIT_MB` | `Asia/Dhaka`, `6` |

Full annotated template: `.env.example` (84 lines, in this folder).

---

## 20. Deployment (Docker / Caddy / production)

- **`Dockerfile`** — `python:3.12-slim`, installs `backend/requirements.txt`, copies app +
  Alembic + frontend, runs as non-root `appuser`, `HEALTHCHECK` on `/api/health`, pins
  `PUBLISH_DIR=/app/published_sites`. The app image is build- and run-tested (bare
  `docker run` boots healthy, serves `/`, `/app`, admin login).
- **`docker-compose.yml`** — three services: `db` (Postgres 16-alpine, healthcheck
  `pg_isready`), `app` (builds the image, `AUTO_MIGRATE=true`, waits for healthy DB,
  refuses to start without `POSTGRES_PASSWORD`), `caddy` (auto-HTTPS reverse proxy).
  Volumes: `db_data`, `published_sites`, `caddy_data`. **Honest note (also in the file
  header): the full compose stack is config-only and has not been run end-to-end yet** —
  first launch must include a full-stack smoke test.
- **`Caddyfile`** — placeholder `yourdomain.com` → `app:8000` with gzip. For launch:
  replace with the real domain; for subdomain sites add a `*.yourdomain.com` block +
  wildcard DNS (`A *` → server IP) + wildcard TLS (DNS-01 via registrar) — operator's
  responsibility per `docs/RUNBOOK.md:58-79`.
- **Server sizing guidance:** VPS 1–2 GB RAM class (Hetzner/DigitalOcean ~$6–24/mo),
  domain ~$10–20/yr — check provider prices when buying.

---

## 21. Honest status: ready today vs not yet

### ✅ Built, tested, demonstrable today

- Full core loop (§2.4): auth with rotating refresh + 2FA options, site draft/preview/publish/rollback/soft-delete, media library with quotas, **manual payments end-to-end** (order → admin verify/reject → subscription + invoice), online checkout/webhook code paths with currency matrix enforced, support tickets v2, notifications, announcements, contact inbox.
- Admin analytics from real data (MRR, revenue, conversion, churn, funnel — per currency), reconciliation view, audit log + CSV exports, system health page.
- Banglish-default bilingual UI + customer sites, responsive/light/dark, zero-dead-controls link audit, contrast gates.
- Backups before migration, restore drill = replace DB file + restart (documented in `docs/RUNBOOK.md`).

### ⚠️ Not yet / needs owner input before public launch

| Item | State | What's needed |
|---|---|---|
| Online payments live | Code-complete, sandbox-ready | SSLCommerz merchant account (trade licence, bank, TIN — give to provider only) + Stripe verification; keys into server `.env`; sandbox proof payment |
| Public domain/HTTPS | Config-ready | Buy domain, VPS, point DNS (`A @`, `A *`), replace `Caddyfile` domain, full compose smoke test |
| Real email | Dev outbox fallback works | SMTP provider account + keys in `.env`; test verification mail delivery |
| Legal pages | Drafts exist | Real company name/address/support contacts + lawyer review |
| Subdomain sites on real DNS | Flag + rewrite implemented, **untested with real DNS/TLS** | Wildcard DNS + proxy + wildcard cert (§20) |
| Custom domains for customers | Plan field only | Future feature (Step 13) |
| Yearly billing / auto-renewal / refunds / proration | Not implemented | Future features; today each payment = fresh 30-day period |
| Paddle | Stub (501) | Build only if a paying segment needs it |
| Drag-and-drop builder / AI site maker / shop add-on / reseller panel | Roadmap Steps 13+ | Build only after paying users ask |

Known documentation discrepancy (kept honest on purpose): an old commit message claimed
Redis caching, `/healthz`, `/api/langs` — none exist; the corrections are recorded in
`docs/KNOWN_DISCREPANCIES.md`. The real health route is `GET /api/health`.

---

## 22. Roadmap & launch checklist

Golden rule from `OXYCAREBD_BLUEPRINT.md`: never move to a step until the previous
step's proof passes; secrets never go in chat — only into the server `.env`, typed by
the owner.

```mermaid
flowchart LR
    S1[1 · Demo ✓<br/>publish + manual pay] --> S2[2 · Keys + domain<br/>gateways · SMTP · VPS · DNS]
    S2 --> S3[3 · Sandbox proof<br/>real test payment → auto-upgrade<br/>duplicate webhook safe]
    S3 --> S4[4 · Soft launch<br/>10 free users → 3+ paid<br/>support rota · feedback]
    S4 --> S5[5 · Scale<br/>only what paying users ask:<br/>builder · AI · shop · reseller]
```

| Step | Owner provides | Proof it's done | Approx. cost* |
|---|---|---|---|
| 4 · Online payments | SSLCommerz trade licence/bank/TIN (to provider only); Stripe identity + bank | Sandbox payment upgrades plan with no admin click; duplicate callback doesn't double-extend | % per transaction |
| 5 · Go live | GitHub repo (done), domain purchase, VPS account, DNS `A @` + `A *`, `.env` secrets typed on server | `https://<domain>/api/health` answers publicly; new user publishes on real subdomain over HTTPS | Domain ~$10–20/yr · VPS ~$6–24/mo |
| 6 · Templates | Logo + 3–5 sample photos/texts, target business types | Each template publishes correctly on phone + desktop | Starting budget ~$20–40 total |
| 7–8 · Editor/analytics upgrades | Design approval only | Add section → preview → publish → live; stats next-day view | — |
| 9 · Email | SMTP provider account (keys into server `.env` by owner) | Test signup receives real mail | Free tier exists |
| 10–11 · Staff/security/legal | Staff list + commission rule; legal name/address/contacts | Employee closes a ticket unaided; restore drill succeeds; monitor alerts on stopped server | — |
| 12 · Launch & earn | Confirm final prices (draft: ৳0/499/1,499), support hours, first customer type | First 10 paying users; revenue visible in Admin Panel | — |
| 13 · Scale | — (only when paying users ask) | Each feature gated on demand | — |

\*Provider prices — verify when buying.

---

## 23. How to run, stop & test

**One double-click (Windows):** `START_HERE.bat` in this folder — finds Python, creates
`.venv` + installs deps only when changed, copies `.env.example`→`.env` and generates a
random `JWT_SECRET` if the template default is still present (never printed), starts the
server in its own window, polls `/api/health` (30 s max), then opens the homepage.
A second double-click just reopens the homepage. **Stop:** `STOP_SERVER.bat`.

- Home `http://127.0.0.1:8000/` · Panel `http://127.0.0.1:8000/app` ·
  Sign up `/app?mode=register` · API docs `/docs` (dev only)
- First admin: `admin@oxycarebd.local` (password from `.env`
  `BOOTSTRAP_ADMIN_PASSWORD` — **change it on first login**)

**Manual (any platform):**

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Verify:**

```bash
python -m pytest tests/ -q            # 116 tests
python ../scripts/check_banglish.py   # Banglish quality gates
python ../scripts/check_links.py      # live zero-dead-controls audit (server must be up)
python ../scripts/check_contrast.py   # WCAG contrast gate
```

**Production:** `cp .env.example .env` (strong `JWT_SECRET` + admin password +
`POSTGRES_PASSWORD`) → `docker compose up -d --build`. See §20 and `docs/RUNBOOK.md`
for backups, restores, secret rotation, and subdomain DNS setup.

---

## Appendix A — all routes grouped

Source of truth: `docs/ROUTES.md` (generated from OpenAPI). **121 routes total.**

**Auth & account (21):** `POST /api/auth/register|login|mfa|refresh|logout|logout-all|verify-email|resend-verification|forgot-password|reset-password|change-password|2fa/enroll|2fa/verify|2fa/disable` · `GET /api/auth/me|sessions` · `DELETE /api/auth/sessions/{id}` · `GET /api/me/usage|export|activity` · `PUT /api/me/preferences` · `GET /api/dev/outbox`

**Sites & media (13+2):** `POST|GET /api/sites` · `PUT /api/sites/{id}|…/draft` · `POST …/publish|unpublish|preview|restore|rollback/{version}` · `GET …/versions|stats` · `GET /api/sites/{id}/preview/{token}` · `DELETE /api/sites/{id}` · `GET|POST /api/media` · `PUT|DELETE /api/media/{id}` · `GET /media/{public_id}`

**Billing (15):** `GET /api/plans` · `POST /api/payments/manual-orders|checkout` · `GET /api/payments/manual-orders/{id}` · `POST /api/payments/webhook/sslcommerz|stripe` · `GET /api/payments/invoices[/{id}]` (alias `/api/invoices`) · admin: `POST /api/admin/plans|…/{id}/archive`, `PUT /api/admin/plans/{id}`, `POST /api/admin/payments/{id}/verify|reject`, `POST /api/admin/subscriptions/expire-check|send-expiry-warnings`

**Tickets, notifications, inbox (15):** `POST|GET /api/tickets` · `POST …/replies|assign|resolve|reopen|close` · `GET …/replies` · `GET /api/notifications|unread-count` · `POST /api/notifications/read-all|{id}/read` · `GET /api/canned-replies` · `GET /api/announcements/active` · admin announcements CRUD + contact-messages list/read/status

**Admin & employee (28):** `GET /api/admin/dashboard|users|users/{id}|sites|payments|audit|audit/export.csv|analytics/overview|reconciliation|system|exports/users.csv|exports/invoices.csv|contact-messages|announcements` · `PATCH /api/admin/users/{id}` · `POST …/users/{id}/force-password-reset`, `GET …/users/{id}/sessions`, `DELETE …/sessions/{sid}` · `POST /api/admin/employees|sites/{id}/suspend|unsuspend|reconciliation/note|system/test-email|announcements|canned-replies` · `PUT …/announcements/{id}|canned-replies/{id}` · `DELETE …/canned-replies/{id}` · `GET /api/employee/dashboard|users`

**Public & pages (14):** `GET /api/health|debug/connections` · `POST /api/contact` · `GET /site/{subdomain}[/]` · `GET /templates/{template}/preview` · `GET /|landing|app|about|contact|terms|privacy|refund|cookies|_styleguide|sitemap.xml|robots.txt`

---

## Appendix B — database tables at a glance

| # | Table | Purpose | Key columns /notes |
|---|---|---|---|
| 1 | `plans` | Subscription tiers | name unique · price_bdt (৳ major) · price_usd (cents) · max_sites · storage_mb · custom_domain · is_active |
| 2 | `users` | All accounts | email unique · hashed_password · role · status · plan_id FK · must_change_password · email_verified_at · failed_login_count/locked_until · totp_* · last_login_at |
| 3 | `sites` | Customer websites | owner FK · subdomain unique · template · title/hero_text/color · hero_image_id FK · status draft/published/suspended · source_lang + translations JSON · draft JSON + has_unpublished_changes · deleted_at (soft delete) · published_at |
| 4 | `media` | Uploaded images | owner FK · stored_name/thumb_name · public_id unique · content_type · size_bytes · alt_text |
| 5 | `payment_orders` | Manual payments | user/plan FK · amount_bdt · method · txn_id · status pending/verified/rejected · reject_reason · verified_at/rejected_at |
| 6 | `payment_sessions` | Online checkout attempts | gateway · session_id unique · amount · currency · status initiated/paid/failed/expired · paid_at/expires_at |
| 7 | `webhook_events` | Gateway callbacks (idempotent) | gateway · event_id unique · event_type · payload · processed · error · processed_at |
| 8 | `subscriptions` | Current plan period per user | user_id unique FK · plan FK · gateway(+subscription id unique) · status · current_period_start/end · canceled_at |
| 9 | `translations` | Auto-translation cache | unique(source_hash, source_lang, target_lang) · text · provider |
| 10 | `contact_messages` | Public contact form | name/email/subject/message · ip_address · status new/read/done |
| 11 | `tickets` | Support tickets v2 | user FK · subject/message · status open/pending/resolved/closed · category · priority · assignee_id FK · first_response_at (SLA) · resolved_at |
| 12 | `ticket_replies` | Ticket conversation | ticket FK · author FK + author_role · message · is_internal (staff-only notes) |
| 13 | `refresh_sessions` | Rotating refresh tokens | user FK · family_id · token_hash unique · last_used_at · expires_at · revoked_at · ip_prefix · user_agent |
| 14 | `auth_tokens` | Verify/reset tokens | user FK · purpose · token_hash unique · expires_at · used_at |
| 15 | `audit_logs` | Append-only admin/security trail | actor FK · action · target_type/id · ip_prefix · meta JSON |
| 16 | `security_events` | Security event stream | user FK nullable · event_type · ip_prefix · meta |
| 17 | `invoices` | Unified billing documents | number unique `OXY-YYYY-000001` · user/plan FK · amount_minor · currency · method/gateway · status · unique(source_type, source_id) · company_snapshot |
| 18 | `notifications` | In-app inbox | user FK · type · params JSON · dedupe_key unique · read_at |
| 19 | `site_stats_daily` | Daily visitor aggregates | unique(site_id, day) · views · uniques · bots · referrers/devices JSON |
| 20 | `visitor_hashes` | Cookieless unique visitors | unique(site_id, day, hash) |
| 21 | `site_versions` | Publish snapshots/rollback | site FK · version · snapshot JSON · created_by FK |
| 22 | `job_runs` | Scheduler run history | job_name · started/finished · status · counts JSON · error |
| 23 | `job_locks` | Scheduler single-run lock | name PK · locked_by · locked_until |
| 24 | `activity_events` | Per-user activity feed | user FK · type · meta JSON |
| 25 | `announcements` | Admin banners | text · severity · start_at/end_at window · is_active · created_by |
| 26 | `canned_replies` | Staff reply templates | title · body · is_active |
| + | `alembic_version` | Migration state (Alembic-owned) | single row: current revision (head = 0003) |

---

## Appendix C — key source files

| File | Lines | Role |
|---|---:|---|
| `backend/app/main.py` | 142 | App factory, middleware, error handlers, lifespan |
| `backend/app/config.py` | 321 | `Settings` from `.env` + production secret guard |
| `backend/app/models.py` | 369 | 26 SQLAlchemy tables (above) |
| `backend/app/routers/auth.py` | 570 | Auth, sessions, 2FA, account endpoints |
| `backend/app/routers/admin.py` | 568 | Admin/employee management + analytics |
| `backend/app/routers/billing.py` | 367 | Plans, manual orders, checkout, webhooks, invoices |
| `backend/app/routers/sites.py` | 356 | Site lifecycle: draft/preview/publish/rollback |
| `backend/app/services/security_ops.py` | 295 | Token families, TOTP, lockout, rate-limit, audit |
| `backend/app/services/jobs.py` | 242 | Scheduler: expiry, warnings, analytics flush |
| `backend/app/translate.py` | 227 | Translation cache + provider (glossary-safe) |
| `backend/app/render.py` | 186 | 4-template customer-site renderer |
| `backend/alembic/versions/0001–0003.py` | ~580 total | Database migrations |
| `frontend/assets/js/panel/views/admin.js` | 372 | Admin panel screens |
| `frontend/assets/js/panel/app.js` | 314 | Panel bootstrap + view wiring |
| `frontend/landing.html` | 231 | Marketing homepage |
| `frontend/index.html` | 140 | Panel shell |
| `scripts/check_links.py` | 216 | Live zero-dead-controls audit |
| `docs/ROUTES.md` | 125 | Generated route inventory (121 routes) |
| `docs/DECISIONS.md` | 207 | Architecture decisions D1–D11 |
| `docs/RUNBOOK.md` | 94 | Operations: start/backup/migrate/rotate/DNS/Docker |

---

*Final report generated 15 December 2026 from live code analysis of this folder:
source read across `backend/app`, `backend/tests`, `frontend`, `scripts`, `docs`;
SQLite database introspected (schema + row counts, secrets never printed);
full test suite executed (116 passed). Companion slide deck: `CLIENT_PRESENTATION.html`.*
