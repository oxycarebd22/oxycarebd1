# OxyCare BD — Complete Project Analysis Report

**Project:** OxyCare BD — multi-user website publisher / SaaS control panel
**Path:** `C:\Users\windows11\Downloads\New folder\oxycarebd`
**Analyzed:** 2026-12-15 (UTC 21:37; local +06:00)
**Git HEAD:** `447a0b927b2189314a3895dc90d966928d143f14` — "Add backend modifications and payment tests"
**Branch:** `main`, in sync with `origin/main` (`https://github.com/oxycarebd22/oxycarebd1.git`)
**Working tree:** dirty — staged and unstaged changes exist; the committed tree is not the same as the files on disk
**Report purpose:** a complete, evidence-based explanation of what this project is, what was built, what actually happens in the database and over the network, every file and connection, what is broken or undocumented, and what to do next

> **Bottom line:** This is a working prototype of a multi-user website-publishing SaaS. The core loop (register → create site → publish generated HTML → view it → buy/verify a plan → support users) is implemented and 18 tests pass. It is **not production-ready**. The committed code is older than the files on disk, the docs claim features that do not exist, there are two stale SQLite databases, `.env` is not loaded by application code, plan limits are not enforced, the gateway/currency combinations can charge the wrong currency, and a pre-existing database has zero USD prices so USD checkout fails. The most important fixes are listed in sections 14 and 16.

---

## 0. How this report was produced, and its limits

### 0.1 Evidence used

- Every project source, documentation, script, configuration, test, and frontend file was read (`backend/app/*.py`, `backend/tests/*.py`, `frontend/*.html`, root docs/scripts, `.vscode/*`, `docker-compose.yml`, `Dockerfile`, `Caddyfile`, `.env.example`, `.gitignore`).
- Both SQLite databases were introspected: schema, table names, column types, row counts, and actual rows (password hashes redacted).
- The full test suite was run: **18 passed, 31 warnings, 3.23 s**.
- Runtime probes were run against the real code with temporary databases and mocked gateway calls to verify:
  - whether `.env` is loaded,
  - whether plan limits are enforced,
  - whether unpublishing removes the published file,
  - what happens when a pre-existing database has zero USD prices,
  - which currency/amount the gateway receives for each gateway/currency combination.
- Git history, diffs, staged/unstaged state, tracked files, and line counts were inspected.
- The running application was not deployed, Docker was not run, PostgreSQL was not started, and no live SSLCommerz/Stripe/Paddle/SMTP account was used. Gateway behavior was checked with mocks and by reading the code.

### 0.2 Limitations

- "Every file" means every project file outside the virtualenv, Git objects, `__pycache__`, and pytest caches. `.venv` contains installed third-party packages, not project source; those are summarized by version instead.
- The local SQLite databases contain only the bootstrap admin and seeded plans. They contain no real customer data, so the database section describes both the schema and the fact that the product has no local usage data.
- Secrets are not reproduced. `.env` values were inspected only as set/empty, custom/default, and length where needed. Password hashes and keys are redacted.
- The test suite has known isolation weaknesses (section 12.4); a green run does not prove the findings below are covered.

### 0.3 Plain-English map of the system

A visitor can open a published website. The site owner logs into a control panel, creates a site, edits a few fields, and publishes it. The server generates a single HTML file and stores it under a folder named after the site's subdomain. The panel also handles plans and payments, support tickets, media uploads, and an admin/employee area. The database stores users, plans, sites, orders, payment sessions, subscriptions, tickets, replies, and uploaded-media records. This report explains all of those pieces and the connections between them.

---

## 1. Executive summary

### 1.1 What the project is

OxyCare BD is intended to be a Bangladesh-focused website builder/SaaS:

- A person signs up, chooses a plan, creates a website with a subdomain such as `myshop.oxycarebd.com`, edits the title/hero text/color/hero image/template, and publishes it.
- The public gets a generated HTML page at `/site/<subdomain>/` in the current code (production subdomain routing is documented but not implemented).
- The owner can manage sites, images, invoices, and support tickets.
- An admin can see counts/revenue, suspend users/sites, change plans/status, verify manual payments, and create employee accounts.
- An employee can see counts, list users, and reply to/close tickets.
- Plans are Free (৳0), Pro (৳499/mo or $9.00/mo), and Business (৳1,499/mo or $25.00/mo), with limits on sites and storage.
- Payments can be manual (customer sends money, admin verifies a transaction ID) or online through SSLCommerz (BDT) or Stripe (USD). Paddle is configured as an option but returns 501.

### 1.2 What is genuinely working

- FastAPI backend with SQLAlchemy models and SQLite by default; PostgreSQL is supported by configuration/Docker.
- Register/login/logout (client-side), JWT bearer auth, PBKDF2-SHA256 password hashing, role checks (`user`, `employee`, `admin`, `super_admin`), suspended-user blocking.
- Site creation with slugified subdomains, validation, ownership checks, draft/published/suspended states.
- Publish engine: generates a self-contained HTML page from title/hero text/color/optional hero image, writes it to `published_sites/<subdomain>/index.html`, and serves it at `/site/<subdomain>/`.
- Editor edits that immediately re-publish a live site; validation for template names and hex colors; media upload/serve/delete; deleting a hero image clears and republishes affected sites.
- Manual payment orders and admin verification; online checkout for SSLCommerz and Stripe with webhook handling and idempotency tests; invoice listing for paid online sessions; subscription rows and an expiry/downgrade function.
- Tickets: user opens, staff replies, staff closes, users can read replies.
- Admin dashboard counts and verified revenue; employee dashboard counts; admin user/site/payment/employee management.
- 18 automated tests covering the main flows, authorization 403s, media type checks, editor republishing, webhook idempotency, and expiry downgrade.

### 1.3 What is not working or not real

- The committed HEAD does not contain the landing page, the `/` and `/landing` routes, the SQLite `price_usd` migration, or the SSLCommerz major-units fix. Those changes exist only in the index/working tree (some staged, some unstaged). A deployment of HEAD would lack them.
- `.env` is not read by the Python application (`load_dotenv` is absent). Direct `python -m uvicorn` and `START_HERE.bat` therefore use built-in defaults, including the default JWT secret and default admin password. Docker uses `env_file: .env`, so Docker behaves differently. VS Code's integrated terminal may inject `.env` because `python.terminal.useEnvFile` is true, but that is not a guarantee for every launch method.
- Both local databases contain only the bootstrap admin and three plans. There are no users, sites, orders, sessions, subscriptions, tickets, replies, media, or webhook events.
- The backend database was migrated to add `plans.price_usd`, but existing plans keep `price_usd = 0`. A Stripe USD checkout against that database returns HTTP 400 "Plan not available in USD". The root database is older still (no `price_usd`, no payment/subscription/webhook tables).
- Plan limits are not enforced. A Free user can create unlimited sites; per-file media is capped at 5 MB but total storage and plan site limits are never checked.
- The gateway/currency matrix is not enforced. Stripe + BDT sends USD currency with amount 499 (effectively $4.99); SSLCommerz + USD sends BDT currency with amount 900 (effectively ৳900). The UI lets the user choose any gateway with any currency.
- The invoice display divides every amount by 100, so a BDT invoice of 499 is shown as ৳4.99.
- Unpublishing sets the site to draft but leaves `index.html` on disk; the public URL returns 404, but the stale file remains.
- There is no auto-renewal, recurring billing, refund, cancellation, receipt for manual payments, or scheduled expiry warning. Subscriptions are simulated rows with a fresh 30-day period on each payment.
- Paddle is a stub (501). `PAYMENT_MODE` is only reported, never used. `expires_at` and `WebhookEvent.processed_at` are defined but never written.
- The marketing landing page claims features that do not exist: AI suggestions, multi-page building, 10+ templates, contact-form inbox, analytics, sitemap/robots, automatic backups/rollback, white-label, team/client management, custom domains, and automatic SSLCommerz/Stripe renewals. It also shows fabricated metrics (500+ sites, 50+ users, 99.9% uptime).
- The docs disagree with each other and with the code: README says 4 then 8 tests, the blueprint says 12/12 and claims Step 3 is done, the connection guide says 4 tests and Docker untested. The roadmap even says no source code existed, which is no longer true.
- The panel links to `/app#signup`, but the panel has no element with `id="signup"`, so that anchor is dead.
- The panel's published-site URLs use `http://` and, for non-local domains, assume subdomain routing that the current app/Caddy do not provide; the actual route is `/site/<subdomain>/`.
- Docker is untested, the Caddyfile is a placeholder for one apex domain with no wildcard/subdomain routing, the compose file has a default `POSTGRES_PASSWORD` fallback, the image runs as root, and there is no healthcheck, migration step, backup, or monitoring.

### 1.4 Highest-priority fixes

1. Make secret/config loading explicit and safe: load `.env` deliberately (or stop documenting it as automatic), set a strong unique `JWT_SECRET`, change the bootstrap admin password, and refuse to start with default secrets in production.
2. Standardize on one database path and migrate/backfill it: add `price_usd` values (900/2500 cents) to existing plans, add any missing columns on PostgreSQL, and delete or archive the stale root database.
3. Fix the payment currency/amount logic: enforce SSLCommerz↔BDT and Stripe↔USD, use correct units per gateway, and stop the UI from offering invalid combinations.
4. Enforce plan limits and storage (sites, media, paid features) or clearly label the product as unlimited during beta.
5. Fix invoice formatting and add tests for the currency matrix, stale-DB migration, plan limits, and invoice BDT amounts.
6. Decide the deployment model: either implement subdomain routing/Caddy wildcard and HTTPS URLs, or document and use `/site/<subdomain>/` everywhere.
7. Update the docs and landing page to match reality, remove fabricated metrics, and add the missing Step 3 features or move them to the roadmap.
8. Before any public launch: backups/restore drill, monitoring, rate limiting, email verification/reset, admin 2FA, audit log, Docker hardening, and live sandbox payment tests.

---

## 2. Product and business overview

### 2.1 Intended product

A single platform where many users each publish one or more websites. The operator (you) earns subscription revenue; employees support users; an admin controls users, sites, payments, and plans. The four audiences are:

| Audience | Goal | Current UI |
|---|---|---|
| Public visitor | View a published site or learn about the platform | `/site/<sub>/` for a site; `/` landing (working tree only) |
| User/customer | Create/edit/publish a site, buy a plan, open tickets | `/app` control panel |
| Employee/staff | Support users, reply to tickets, see counts | Same panel, employee section |
| Admin/owner | Manage everything, verify payments, see revenue | Same panel, admin section |

### 2.2 Plans and pricing

Seeded in `init_db` (`backend/app/main.py:104-109`) and present in both databases:

| Plan | BDT/month | USD/month (stored as cents) | Max sites | Storage | Custom domain |
|---|---:|---:|---:|---:|---|
| Free | 0 | 0 | 1 | 100 MB | no |
| Pro | 499 | 900 ($9.00) | 5 | 5,120 MB (5 GB) | yes |
| Business | 1,499 | 2,500 ($25.00) | 25 | 25,600 MB (25 GB) | yes |

Important unit inconsistency: `price_bdt` is in major BDT units (499 = ৳499), while `price_usd` is in cents (900 = $9.00). The code uses `price_usd` directly as a Stripe `unit_amount` (cents, correct) but `price_bdt` directly as an SSLCommerz `total_amount` (major units, correct after the uncommitted fix). Mixing currencies without transforming units produces the wrong charge (section 10.4).

The docs suggest yearly pricing at 10 months' price (about 17% off), and the landing page implements a BDT-only yearly toggle. There is no billing-period column, no proration, and no renewal logic.

### 2.3 Intended user journey

1. Visitor lands on `/` (working tree) or `/app` (committed behavior).
2. User registers/logs in; receives a JWT.
3. User creates a site with a name, subdomain, template, title, hero text, color, and optional hero image.
4. User publishes; the server writes `index.html`.
5. Visitor opens the published URL.
6. User edits; if published, the page is regenerated immediately.
7. User buys a plan: manual order (admin verifies) or online checkout (gateway webhook activates).
8. User opens support tickets; staff reply/close.
9. Admin monitors counts/revenue, suspends bad users/sites, and manages employees.

The current implementation supports most of this mechanically, but not the paid-feature gating, renewals, or production subdomain hosting.

---

## 3. Repository state, history, and every project file

### 3.1 Git state

- Remote: `https://github.com/oxycarebd22/oxycarebd1.git` (fetch and push).
- Branch: `main`, up to date with `origin/main`.
- Two commits, both by `User Name <user@example.com>`:
  1. `1dfada4` — 2026-12-15 02:58:40 +06:00 — "Initial commit: OxyCareBD project setup"
  2. `447a0b9` — 2026-12-15 02:59:21 +06:00 — "Add backend modifications and payment tests"
- The two commits are **41 seconds apart**, which indicates rapid/automated saving rather than a reviewed development history. There are no branches, tags, releases, or CI configuration.
- HEAD is 880 lines of `backend/app/main.py` and 207 lines of `frontend/index.html`. The working tree is 1,082 lines of `main.py` and includes `frontend/landing.html` (545 lines).
- `git status` summary:

| State | File | Meaning |
|---|---|---|
| Staged modification | `backend/app/main.py` | Adds `SQLITE_MIGRATIONS`, `_migrate_sqlite()`, and the call in `init_db()` |
| Staged new file | `frontend/landing.html` | New marketing landing page, not in HEAD |
| Unstaged modification | `.env.example` | Renames `SSLCOMMERCE_*` to `SSLCOMMERZ_*`, adds sandbox/Stripe webhook/publishable/Paddle keys |
| Unstaged modification | `START_HERE.bat` | Opens `/` instead of `/app`, prints Home/Control panel/Admin login |
| Unstaged modification | `backend/app/main.py` | Fixes SSLCommerz `total_amount` from `amount / 100` to `float(amount)`; adds `_resolve_frontend()`, `/` and `/landing` routes |

Consequences:

- If you run `git push` without committing the staged/unstaged work, the remote stays at the older HEAD: no landing page, no root route, no migration, no amount fix, no `.env.example`/START_HERE fixes.
- If you commit only staged files, you get the landing page and migration but still miss the amount fix, root/landing routes, and the `.env.example`/START_HERE edits.
- The SSLCommerz major-units fix is **not** in HEAD. HEAD still sends `amount / 100.0`, which would undercharge SSLCommerz BDT by 100x for a 499-taka plan.
- The migration that adds `price_usd` is **not** in HEAD. HEAD's `init_db()` only calls `create_all()`, so an existing old SQLite database would not get the column at all on a fresh checkout; the working-tree migration is what added it (with zeros) to the backend database.
- `frontend/landing.html` is staged but not committed. The root `/` route that serves it is unstaged. HEAD has no `/` route, so HEAD's root would 404 (only `/app` exists).

### 3.2 Reconstructed timeline

All times are local (+06:00) as shown by the files/git; UTC is 6 hours earlier.

| Time | Event | Evidence |
|---|---|---|
| 2026-12-14 ~20:19:53 UTC (2026-12-15 02:19:53 local) | Root `oxycarebd.db` and `backend/oxycarebd.db` created/initialized with the bootstrap admin and three plans | DB file mtimes and `created_at`; root has the old 7-table schema, backend has 10 tables after a later migration |
| 2026-12-15 02:58:40 | Initial commit: foundation, docs, 8 tests, manual payments, panel | `git show --stat 1dfada4` |
| 2026-12-15 02:59:21 | Second commit: online-payment models/config/code, 10 payment tests, index.html checkout/invoice UI | `git show --stat 447a0b9`; 18 tests total afterward |
| 2026-12-15 03:17:32 | Backend DB modified after the second commit: `price_usd` column added with zeros | Backend DB mtime and schema |
| 2026-12-15 ~21:37 | This analysis; working tree contains landing/migration/amount/route/docs edits not in HEAD | `git status`, diffs, file mtimes |

The planning documents (`OXYCAREBD_ROADMAP.md`, `OXYCAREBD_BLUEPRINT.md`, `CONNECTION_GUIDE.md`, `README.md`) describe a larger, phased product. The code is a compact implementation of the early phase. The roadmap even states "no source code was found in the workspace (only planning documents)" — that was true when it was written, but the repo now contains code. The docs were not updated after the later commits, which is the main source of documentation drift.

### 3.3 Every project file (excluding virtualenv/Git/cache)

Sizes are bytes; line counts are text lines (binary databases are noted separately).

#### Root files

| File | Bytes | Lines | Role |
|---|---:|---:|---|
| `.env` | 1,248 | 42 | Local environment file (ignored by Git). Contains a custom 33-char JWT secret; all other values are defaults (including the default admin password). Not loaded by app code. |
| `.env.example` | 1,248 | 42 | Template for `.env`; documents every key. Working tree fixes the SSLCommerz spelling and adds keys; HEAD has the old typo. |
| `.gitignore` | 96 | 7 | Ignores `.env`, `*.db`, caches, `__pycache__`, `published_sites/*` (except a nonexistent `.gitkeep`), `node_modules`. |
| `Caddyfile` | 260 | 6 | Reverse proxy for a single placeholder `yourdomain.com` to `app:8000`, gzip. No wildcard/subdomain block, no HTTPS redirect/HSTS extras. |
| `Dockerfile` | 355 | 10 | Python 3.12-slim, installs backend requirements, copies `backend/app` and `frontend`, exposes 8000, runs uvicorn. No non-root user, healthcheck, or pinned base digest. |
| `OPEN_IN_VSCODE.bat` | 405 | 15 | Opens the folder in VS Code if `code` is installed; no dependency setup. |
| `OXYCAREBD_BLUEPRINT.md` | 9,915 | 125 | Long-range plan: 13 steps, information lists, costs, success criteria. Claims 12/12 tests and Step 3 done; overstated. |
| `OXYCAREBD_ROADMAP.md` | 12,509 | 215 | Full product roadmap, P0/P1/P2, permission matrix, database entities, pricing, phases, launch checklist. Says no source existed at the time; now stale. |
| `README.md` | 2,524 | 41 | Short run instructions and status. Says 4 tests, then 8 tests; lists Step 2 features; next steps. |
| `SIMPLE_STEPS.txt` | 1,078 | 28 | Three-step local instructions referencing `D:\Projects\oxycarebd` and a zip that is not in the repo. Outdated. |
| `START_HERE.bat` | 1,215 | 40 | One-click local launcher: checks Python, creates `.venv`, installs requirements, copies `.env.example` to `.env` if missing, opens `/`, runs uvicorn from `backend`. Does not load `.env` itself. |
| `VSCODE_SETUP.md` | 1,616 | 28 | VS Code setup instructions referencing a zip attachment; F5/tasks overview. |
| `docker-compose.yml` | 1,016 | 41 | Postgres 16, app build, Caddy; volumes for DB/published sites/Caddy; `POSTGRES_PASSWORD` fallback `change-me-strong`; no healthchecks/resources. |
| `oxycarebd.db` | 49,152 | binary | Root-level legacy SQLite DB: 7 tables, 1 admin, 3 plans, no `price_usd`, no payment sessions/subscriptions/webhook events. Not tracked by Git. |
| `frontend\index.html` | 19,462 | 207 | Control panel (login/register, plans, create/site editor, media, online + manual checkout, invoices, tickets, admin/employee sections). |
| `frontend\landing.html` | 36,888 | 545 | Marketing landing page (working tree/staged, not HEAD): hero, features, 6 template cards, pricing with yearly toggle, CTA, footer. |

#### Backend

| File | Bytes | Lines | Role |
|---|---:|---:|---|
| `backend\app\__init__.py` | 0 | 0 | Package marker. |
| `backend\app\config.py` | 2,188 | 51 | Environment constants: JWT, database URL, base domain, APP_ENV, publish/media paths, media size, bootstrap admin, SMTP, payment/gateway keys. Creates publish/media directories at import. |
| `backend\app\database.py` | 694 | 26 | SQLAlchemy engine, `SessionLocal`, declarative `Base`, `get_db` dependency, `db_ok()` health check. SQLite gets `check_same_thread=False`. |
| `backend\app\main.py` | 41,823 | 1,082 | The whole application: email scaffold, startup/migrations/seeding, schemas, auth, sites/publish engine, media, manual/online payments, webhooks, subscriptions/expiry, employee/tickets, admin APIs, static frontend routes. Working tree; HEAD is 880 lines. |
| `backend\app\models.py` | 6,561 | 144 | ORM tables: User, Plan, Site, PaymentOrder, Ticket, Media, TicketReply, PaymentSession, WebhookEvent, Subscription; relationships and UTC timestamps. |
| `backend\app\security.py` | 2,037 | 65 | PBKDF2 password hash/verify, JWT creation/decode, `get_current_user`, `require_role`. |
| `backend\requirements.txt` | 191 | 10 | FastAPI, Uvicorn, SQLAlchemy, Pydantic, PyJWT, python-multipart, psycopg, pytest, httpx, Stripe (ranges, no lock file). |
| `backend\tests\conftest.py` | 604 | 13 | Sets default test env (temporary DB/publish dir, JWT, gateway keys) before imports. |
| `backend\tests\test_flow.py` | 2,659 | 69 | 4 tests: health/debug, full register/create/publish/serve, user blocked from admin/employee, bootstrap admin verifies a manual payment. |
| `backend\tests\test_payments.py` | 10,197 | 297 | 10 tests: plan USD prices, checkout auth/free/invalid gateway, mocked Stripe/SSLCommerz checkout, Stripe/SSLCommerz webhook idempotency, invoice after payment, expiry downgrade. |
| `backend\tests\test_step2.py` | 5,455 | 122 | 4 tests: editor edit/republish, validation/ownership, media upload/serve/delete/type check, admin suspend + employee ticket flow. |
| `backend\oxycarebd.db` | 86,016 | binary | Current-ish SQLite DB: 10 tables, 1 admin, 3 plans with `price_usd = 0`, no business rows. Not tracked by Git. |

#### Frontend and editor/config

| File | Bytes | Lines | Role |
|---|---:|---:|---|
| `frontend\index.html` | 19,462 | 207 | The panel. Vanilla HTML/CSS/JS in one file, no build step, no framework. Token in `localStorage["hy_token"]`. |
| `frontend\landing.html` | 36,888 | 545 | Static marketing page. No API calls; pricing and stats hardcoded. |

#### VS Code / tooling

| File | Bytes | Lines | Role |
|---|---:|---:|---|
| `.vscode\extensions.json` | 151 | 8 | Recommended Python/Pylance/Docker/ESLint extensions. |
| `.vscode\launch.json` | 637 | 25 | Debug configs: run server (uvicorn from `backend`) and run tests (pytest). |
| `.vscode\settings.json` | 470 | 14 | Python interpreter, pytest enabled, pytestArgs `backend/tests`, excludes DB/caches, terminal cwd `backend`, `python.terminal.useEnvFile: true`. |
| `.vscode\tasks.json` | 739 | 27 | Tasks: install dependencies, run server, run tests (cwd `backend`). |

#### Ignored/generated/local-only

| Path | Why it matters |
|---|---|
| `.venv/` | Python virtualenv with FastAPI 0.168.1, Starlette 1.10.0, Uvicorn 0.57.0, SQLAlchemy 2.1.10, Pydantic 2.14.4, PyJWT 2.15.1, Stripe 17.1.0, httpx 0.29.0, pytest 9.2.0, psycopg 3.3.10, python-multipart 0.0.34 (Python 3.15.2). Not project source. |
| `__pycache__/`, `.pytest_cache/` | Transient bytecode/test caches; not source. |
| `published_sites/_media/` | Local media storage directory (empty in this checkout). Generated at config import. |
| `oxycarebd.db`, `backend/oxycarebd.db` | Runtime SQLite databases; ignored by `*.db`. Two divergent copies. |
| `.git/` | History/objects; not project source. `.git/kilo` is tool state, not application code. |

The `.gitignore` does not ignore `.env.example` (good) or `frontend/landing.html` (tracked/staged). It ignores all `published_sites/*` but has no `.gitkeep`, so a fresh clone may not create the directory; the app creates it at startup anyway.

### 3.4 Tracked files and delivery state

`git ls-files` tracks 28 files: the root docs/scripts/config, `.vscode/*`, `backend/app/*`, `backend/tests/*`, `backend/requirements.txt`, `docker-compose.yml`, `Dockerfile`, `Caddyfile`, and both frontend HTML files. It does **not** track `.env`, either SQLite database, `__pycache__`, `.pytest_cache`, or `published_sites` contents.

The staged landing page and migration are in the index but not HEAD. The amount fix and root/landing routes are unstaged. The `.env.example`/START_HERE fixes are unstaged. A clean clone of `origin/main` would therefore have:

- No `frontend/landing.html`.
- No `/` or `/landing` route (only `/app`).
- No SQLite `price_usd` migration (and no `price_usd` backfill).
- The old SSLCommerz `amount / 100` behavior.
- The old `.env.example` spelling (`SSLCOMMERCE_*`) and the old START_HERE URL (`/app`).
- No `.env`, no databases.

This is the single most important "what actually happened" fact for deployment: **the files you can run are ahead of the committed repository.**

---

## 4. Architecture

### 4.1 High-level diagram

```text
                         ┌──────────────────────────────┐
                         │ Browser / VS Code / curl     │
                         │ panel JS, landing, public    │
                         └──────────────┬───────────────┘
                                        │ HTTP/HTTPS (same origin in local/Docker)
                         ┌──────────────▼───────────────┐
                         │ FastAPI app (uvicorn)        │
                         │ /api/*, /app, /, /landing    │
                         │ /site/<sub>/, /media/<id>     │
                         └───┬───────────┬──────────┬───┘
                             │           │          │
                 SQLAlchemy  │           │          │  outbound HTTP
                     ┌───────▼─────┐ ┌───▼────────┐ │
                     │ SQLite dev │ │ Postgres  │ │ └─ SSLCommerz API/validation
                     │ file/       │ │ (compose) │ │   Stripe API/webhook
                     │ DATABASE_URL│ │ DATABASE_URL│ │   Paddle stub
                     └────────────┘ └───────────┘ │
                                             ┌───▼──────────┐
                                             │ published_sites│
                                             │ /<sub>/index.html│
                                             │ /_media/<uid>/ │
                                             └──────────────┘
       Docker: caddy:80/443 → app:8000; db:5432; volumes for db_data,
       published_sites, caddy_data. GitHub → server → docker compose.
       SMTP (optional), Google Fonts (landing only).
```

There is no separate frontend build/serving process, no Redis/Celery, no queue, no object storage, no CDN, and no reverse proxy in local dev. The same FastAPI process serves the panel, landing page, API, generated sites, and media.

### 4.2 Technology and versions

| Layer | Choice | Notes |
|---|---|---|
| Language/runtime | Python 3.15.2 in `.venv` | `requirements.txt` uses ranges, not a lock file |
| Web framework | FastAPI 0.168.1 (range `>=0.115,<1.0`) | Async framework; sync DB endpoints run in a threadpool |
| ASGI server | Uvicorn 0.57.0 (`[standard]`) | Single worker in Docker/local; no reload in production |
| ASGI/Starlette | Starlette 1.10.0 | TestClient deprecation warning mentions `httpx2` |
| ORM | SQLAlchemy 2.1.10 | Sync ORM, sessions per request |
| Validation | Pydantic 2.14.4 | Request models; no response models (dicts returned) |
| Auth | PyJWT 2.15.1, HS256, 7-day tokens | PBKDF2-SHA256 200k for passwords |
| HTTP client | httpx 0.29.0 | SSLCommerz calls; tests |
| Payments | Stripe 17.1.0 | Checkout Sessions + webhooks; Paddle stub only |
| DB driver | psycopg 3.3.10 / psycopg-binary | PostgreSQL support |
| File upload | python-multipart 0.0.34 | `UploadFile` |
| Tests | pytest 9.2.0 + FastAPI TestClient | 18 tests |
| Frontend | Vanilla HTML/CSS/JS | No React/build; two static files |
| Deployment | Docker/Compose + Caddy (optional) | Not executed here |

### 4.3 Process and runtime model

- One Uvicorn process hosts everything. The Docker `CMD` is `uvicorn app.main:app --host 0.0.0.0 --port 8000` with no `--workers`; production scaling would require multiple workers/replicas and a shared database (SQLite would not scale well).
- Startup (`lifespan` → `init_db`) calls `Base.metadata.create_all`, runs the SQLite `price_usd` migration if applicable, seeds plans if the `plans` table is empty, and creates the bootstrap admin if its email is absent. This runs on every process start.
- The app is synchronous inside async endpoints (`def`, not `async def` for most routes), so SQLAlchemy runs in Starlette's threadpool. There is no async DB driver.
- Static files are served with `FileResponse` for `/`, `/landing`, and `/app`; generated sites with `FileResponse` for `/site/<sub>/`; media with `FileResponse` for `/media/<id>`. There is no `StaticFiles` mount (the import is unused), no directory listing, and no cache-control headers.
- The frontend is a single HTML file with inline CSS/JS. There is no bundler, TypeScript, transpilation, or component build. Changes require a browser refresh (and no cache headers are set).
- CORS middleware is absent. Same-origin requests (panel/landing/API on the FastAPI origin) work; a separately hosted frontend would be blocked by the browser unless CORS is added.
- There is no request body size limit, rate limiting, compression middleware in the app (Caddy does gzip), or security-header middleware.

### 4.4 Request lifecycle and database connections

1. **Process start:** Uvicorn imports `app.main`; `config` reads environment and creates `PUBLISH_DIR`/`MEDIA_DIR`; `lifespan` calls `init_db`.
2. **Init:** `create_all` creates missing tables; `_migrate_sqlite` adds `plans.price_usd` if missing (working tree only); seed plans if none; create bootstrap admin if email missing.
3. **Request:** FastAPI resolves dependencies. Most authenticated routes call `get_current_user`, which decodes the JWT, loads the user by `sub`, and rejects missing/suspended users with 401. `require_role` adds a role check with 403.
4. **Database session:** `get_db` opens a `SessionLocal` session, yields it, and closes it in `finally`. The engine is process-wide; SQLAlchemy manages the pool. `db_ok()` opens a short connection for `/api/health`.
5. **Business logic:** The endpoint validates Pydantic input, queries/writes the session, commits, and returns a dict/dto. File side effects (write `index.html`, write media bytes) happen alongside/before the DB commit in some paths.
6. **Response:** JSON, a generated HTML file, or an image file. Errors are HTTPException with a `detail` string; unhandled exceptions become 500 (no custom handler).

Connection details:

- **SQLite default:** `sqlite:///./oxycarebd.db` is relative to the process working directory, not the project root. Started from `backend/` (as `START_HERE.bat` does), it uses `backend/oxycarebd.db`; started from the project root, it uses `oxycarebd.db`. This is why two DBs exist. `check_same_thread=False` allows the threadpool to use the connection across threads; SQLite concurrency is limited and writes can lock.
- **PostgreSQL:** `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@host:5432/db` in Docker/compose. The compose app service overrides it with `db:5432/oxycarebd`. No connection pool size/max overflow/retry/timeout is configured; SQLAlchemy defaults apply. No healthcheck or retry loop means the app can start before Postgres is ready.
- **Publish/media paths:** `PUBLISH_DIR` defaults to `../published_sites` relative to `backend/` (project root), resolved absolutely at import. `MEDIA_DIR` is `PUBLISH_DIR/_media`. Docker sets `/app/published_sites` (a named volume). These paths are robust to cwd, unlike the DB URL.
- **Test database:** `conftest.py` and each test module set `DATABASE_URL`/`PUBLISH_DIR` to temp paths before importing `app.main`. Because the engine/config are created once on first import and later modules do not reload them, the suite effectively shares the first module's temp DB (section 12.4). The separate paths are not fully isolated.
- **No connection pooling config, no `pool_pre_ping`, no SSL for Postgres, no backups.** The engine is not disposed explicitly; it lives for the process.

### 4.5 Frontend architecture

- `frontend/index.html` is the control panel. It has inline CSS and one large `<script>`. State: `token` from `localStorage["hy_token"]`, `me` (current user), arrays for sites/media/tickets. All API calls go through `api(path, opts)`, which prefixes `location.origin`, sends `Authorization: Bearer <token>` and `Content-Type: application/json` for JSON, and throws on non-2xx with `detail`.
- Sections: login/register, plans, create website, my sites/editor, media, online + manual checkout, invoices, tickets, admin panel, employee panel. The admin/employee sections are hidden only by UI logic (`isStaff`/role checks in the JS); the server also enforces roles.
- The panel has no router; `/#/...` anchors are mostly cosmetic. `/app#signup` is referenced by the landing page but no element has `id="signup"`.
- `frontend/landing.html` is a static marketing page with inline CSS/JS. It calls no backend API. It has a billing-period toggle that rewrites BDT prices, scroll smoothing, and an IntersectionObserver scroll-in animation.
- There is no autosave, preview route, publish history, or drag-and-drop. Editor changes are saved with `PUT /api/sites/{id}` and, if published, re-published server-side.

### 4.6 Publish pipeline

1. `POST /api/sites` validates the template against `{"business","portfolio","shop","landing"}`, slugifies the subdomain, checks uniqueness, and inserts a draft site. It does not check the owner's plan site limit.
2. `POST /api/sites/{id}/publish` checks ownership/suspension, calls `write_published`, sets status `published` and `published_at`, and commits.
3. `write_published` creates `PUBLISH_DIR/<subdomain>/` and writes `render_site(s)` to `index.html`.
4. `render_site` produces one generic layout: escaped title/hero, validated hex color or default, optional `<img src="/media/<id>">`, an About section, and a "Powered by OxyCare BD" footer. The stored `template` is not used to select a layout.
5. `GET /site/<sub>/` looks up the site, requires `status == "published"` and the file to exist, and returns the HTML. `GET /site/<sub>` (no slash) is an alias.
6. `PUT /api/sites/{id}` updates fields, validates, and if published immediately rewrites `index.html` and returns `republished: true`.
7. Media files live in `PUBLISH_DIR/_media/<owner_id>/<user_id>_<uuid><ext>` and are served by `/media/<id>`; the generated page references `/media/<id>`. Deleting media clears the site's `hero_image_id` and republishes published sites.

There is no build step, asset pipeline, CDN, cache invalidation, versioning, or rollback. Publishing overwrites one file. Unpublishing does not delete it (the URL 404s because the status is draft, but the file remains). Suspending also leaves the file but the URL 404s because the status is suspended.

---

## 5. Database deep dive

### 5.1 Actual database files

| File | Size | Tables | Schema state |
|---|---:|---:|---|
| `oxycarebd.db` (project root) | 49,152 bytes | 7 | Older: users, plans, sites, payment_orders, tickets, media, ticket_replies. No `price_usd` on plans; no `payment_sessions`, `subscriptions`, or `webhook_events`. |
| `backend/oxycarebd.db` | 86,016 bytes | 10 | Current-ish: the same 7 plus `payment_sessions`, `subscriptions`, `webhook_events`; `plans.price_usd` exists but is 0 for all plans. |

Both contain exactly one user (the bootstrap super admin) and three plans. All other tables are empty. The root DB was created before the online-payment schema/migration; the backend DB was touched later and gained the new tables/columns, but the seed rows were not updated with USD prices. The two files are not interchangeable: pointing the app at the root DB gives it the old schema (it would create the missing tables on startup via `create_all` and add `price_usd` with zeros via the working-tree migration), while pointing it at the backend DB gives the new tables but zero USD prices.

The root DB is likely the result of running from the project root (relative SQLite URL); the backend DB is the result of running from `backend/` (`START_HERE.bat`). The app has no code that moves or reconciles them.

### 5.2 Current schema (backend/oxycarebd.db)

All timestamps are `DATETIME` with SQLite storing text; SQLAlchemy models use `DateTime(timezone=True)` but SQLite does not preserve tz data. Booleans are integers (`processed`). There are no foreign-key enforcement pragmas, no check constraints, and no explicit indexes beyond primary keys/unique constraints.

**users** (1 row)

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| name | VARCHAR(120) NOT NULL | |
| email | VARCHAR(255) UNIQUE NOT NULL | indexed |
| hashed_password | VARCHAR(512) NOT NULL | PBKDF2 string |
| role | VARCHAR(30) NOT NULL | default `user`; values `super_admin/admin/employee/user` |
| status | VARCHAR(30) NOT NULL | default `active`; `active/suspended` |
| plan_id | INTEGER NULL FK → plans.id | |
| created_at | DATETIME | app default UTC |

**plans** (3 rows)

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| name | VARCHAR(80) UNIQUE NOT NULL | Free/Pro/Business |
| price_bdt | INTEGER NOT NULL default 0 | major BDT units |
| price_usd | INTEGER NOT NULL default 0 | USD cents; **0 in the existing DB** |
| max_sites | INTEGER NOT NULL default 1 | not enforced |
| storage_mb | INTEGER NOT NULL default 100 | not enforced |
| custom_domain | VARCHAR(10) NOT NULL default `no` | not enforced |

**sites** (0 rows)

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| owner_id | INTEGER NOT NULL FK → users.id | |
| name | VARCHAR(160) NOT NULL | |
| subdomain | VARCHAR(120) UNIQUE NOT NULL | indexed |
| template | VARCHAR(60) NOT NULL default `business` | one of four keys; render ignores it |
| title | VARCHAR(200) default `''` | |
| hero_text | TEXT default `''` | |
| color | VARCHAR(20) default `#2563eb` | validated hex on update/create via schema/render |
| hero_image_id | INTEGER NULL FK → media.id | |
| status | VARCHAR(30) NOT NULL default `draft` | `draft/published/suspended` |
| created_at | DATETIME | |
| published_at | DATETIME NULL | |

**payment_orders** (0 rows)

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| user_id | INTEGER NOT NULL FK → users.id | |
| plan_id | INTEGER NOT NULL FK → plans.id | |
| amount_bdt | INTEGER NOT NULL | |
| method | VARCHAR(40) default `manual_bkash` | |
| txn_id | VARCHAR(120) default `''` | no uniqueness/non-empty enforcement |
| status | VARCHAR(30) NOT NULL default `pending` | `pending/verified/rejected` (no reject endpoint) |
| created_at | DATETIME | |

**tickets** (0 rows): id PK, user_id FK users, subject VARCHAR(200) NOT NULL, message TEXT default '', status VARCHAR(30) default `open` (`open/closed`), created_at.

**media** (0 rows): id PK, owner_id FK users, stored_name VARCHAR(255) NOT NULL, original_name VARCHAR(255) default '', content_type VARCHAR(80) default octet-stream, size_bytes INTEGER default 0, created_at.

**ticket_replies** (0 rows): id PK, ticket_id FK tickets indexed, author_id FK users, author_role VARCHAR(30) default `user`, message TEXT NOT NULL, created_at.

**payment_sessions** (0 rows): id PK, user_id FK users, plan_id FK plans, gateway VARCHAR(20) NOT NULL (`sslcommerz/stripe/paddle`), session_id VARCHAR(120) UNIQUE NOT NULL (gateway transaction/session id), amount INTEGER NOT NULL (units inconsistent: cents for Stripe, major BDT for SSLCommerz), currency VARCHAR(3) default `BDT`, status VARCHAR(30) default `initiated` (`initiated/paid/failed/expired`; no endpoint sets failed/expired), gateway_response TEXT default '', created_at, paid_at NULL, expires_at NULL (never written).

**webhook_events** (0 rows): id PK, gateway VARCHAR(20) NOT NULL, event_id VARCHAR(120) UNIQUE NOT NULL (idempotency key), event_type VARCHAR(50) NOT NULL, payload TEXT NOT NULL (raw JSON/form, may include PII), processed BOOLEAN default false, error TEXT default '', created_at, processed_at NULL (never written).

**subscriptions** (0 rows): id PK, user_id FK users UNIQUE (one per user), plan_id FK plans, gateway VARCHAR(20) NOT NULL, gateway_subscription_id VARCHAR(120) UNIQUE NULL (actually stores the gateway transaction/session id, not a recurring subscription id), status VARCHAR(30) default `active` (`active/past_due/canceled/expired`), current_period_start/default, current_period_end NOT NULL, canceled_at NULL, created_at, updated_at (onupdate).

### 5.3 Legacy/root schema differences

The root DB lacks:

- `plans.price_usd` (the working-tree migration would add it with default 0).
- `payment_sessions`, `subscriptions`, `webhook_events`.

It has the other seven tables with equivalent columns. If the app starts against it with the working-tree code, `create_all` creates the three missing tables and the migration adds `price_usd`; the existing plans remain 0. With HEAD code (no migration), the new tables are still created by `create_all`, but `price_usd` would not exist and `list_plans`/checkout that selects it would fail on SQLite (`no such column`) — unless the DB was already migrated. This is another reason the committed tree is not deployable as-is against the old DB.

### 5.4 Entity relationship summary

```text
users 1---* sites
users 1---* media
users 1---* payment_orders
users 1---1 subscription
users 1---* tickets 1---* ticket_replies
users 1---* payment_sessions
plans 1---* sites (via owner's plan_id, not a site.plan_id)
plans 1---* payment_orders
plans 1---* payment_sessions
plans 1---1 subscription
media 1---* sites (hero_image_id, nullable)
sites -- /media/<id> references at render time (no FK from generated HTML)
```

There is no `site.plan_id`; a site inherits the owner's current plan implicitly. There is no table for pages, content blocks, form submissions, analytics, custom domains, coupons, audit logs, tasks, departments, or emails. The roadmap's entity list is only partially implemented.

### 5.5 Actual data

| Table | Rows | Notes |
|---|---:|---|
| users | 1 | `Super Admin`, `admin@oxycarebd.local`, role `super_admin`, status `active`, plan_id 1 (Free), created 2026-12-14 20:19:54 (root) / 20:19:53 (backend). Password hash present but redacted. |
| plans | 3 | Free 0/0/1/100/no; Pro 499/0/5/5120/yes; Business 1499/0/25/25600/yes (the backend DB shows price_usd 0 for all). |
| sites | 0 | |
| payment_orders | 0 | |
| payment_sessions | 0 | |
| subscriptions | 0 | |
| webhook_events | 0 | |
| tickets | 0 | |
| ticket_replies | 0 | |
| media | 0 | |

There is no real customer data in either database. The product has not been used locally beyond seeding/admin creation. This also means no data migration or backfill has been performed beyond adding the empty `price_usd` column.

### 5.6 Write paths, invariants, and gaps

Write paths:

- **Register:** insert user with role `user`, Free plan if found, PBKDF2 hash, lowercase email, JWT. No email verification, no duplicate-order concern (email unique), no welcome email.
- **Create site:** insert draft with owner, slugified subdomain, template/title/hero/color/hero image. No plan limit, no custom domain, no content pages. Media ownership checked only for `user` role; staff can attach any media.
- **Publish/update:** write HTML file and/or update DB fields; commit. If the DB commit fails after the file is written, the file can be newer than the DB status (or vice versa) because there is no transaction spanning filesystem and DB. This is a consistency gap.
- **Media upload:** validate extension/size/empty, write bytes under a generated name, insert Media row. If the DB insert fails, an orphan file remains. No total storage accounting.
- **Media delete:** delete file, clear hero references and republish published sites, delete row. If republishing fails, the DB/file state can diverge; the media row deletion happens after the loop in the same request but without a DB transaction spanning the file work.
- **Manual order:** insert pending order with plan price at that moment. No duplicate pending check, no non-empty txn requirement, no Free-plan rejection.
- **Verify order:** set order verified, set user.plan_id. No subscription row, no period, no invoice, no audit, no email. Re-verifying is idempotent in effect (same plan) but creates no additional records.
- **Checkout:** validate plan/gateway/currency, reject Free, reject an active subscription for the same plan, create a gateway session/redirect, insert a `PaymentSession` with status `initiated`. If the gateway call succeeds but the DB insert fails, the user has a gateway session with no record (orphan charge risk). If the DB insert succeeds but the user never pays, the session stays `initiated` forever.
- **Webhook:** record a `WebhookEvent` keyed by gateway event/val_id, verify with the gateway where applicable, mark the session paid, call `_upgrade_user_plan` (set user plan, upsert subscription with a new 30-day period), commit. Duplicate events return `already_processed` if the event id exists. Events that fail verification are still committed with `processed=false` and an error; the endpoint returns 200, so the gateway may not retry. There is no retry/dead-letter/alert path.
- **Expiry check:** set expired subscriptions to expired and users to Free; commit. No site suspension, no file cleanup, no gateway cancellation, no email.
- **Expiry warnings:** send emails for subscriptions in the (mis-computed) windows; no dedup, no scheduler, no log of what was sent.
- **Tickets/replies/close:** insert rows; no status transitions beyond close, no reopen, no user replies, no notifications.

Invariants/gaps:

- No foreign-key enforcement in SQLite (SQLite defaults OFF unless `PRAGMA foreign_keys=ON`; SQLAlchemy does not enable it here). No `ON DELETE` cascades. There are no user/site/media delete endpoints, so orphans are not currently created by deletes, but the schema is not safe for future deletes.
- No `CHECK` constraints on roles/statuses/templates/currencies; validation is in Python/Pydantic and some routes, not the DB.
- No unique constraint on one active subscription per plan/user (subscriptions.user_id is unique, so one subscription per user; upgrading updates it). No unique constraint on active payment sessions beyond `session_id`.
- No `updated_at` on users/sites/orders/tickets/media/replies; only subscriptions have it.
- No audit log of admin actions (role/status/plan changes, suspensions, verifications, employee creation).
- No pagination anywhere; `/api/admin/users`, `/api/admin/sites`, `/api/admin/payments`, `/api/media` (staff) return all rows.
- No soft delete/retention; no data export/privacy erasure.
- No sequence/ID customization; auto-increment integers.

### 5.7 Schema migration story

- There is no Alembic/Flask-Migrate/dotenv migration framework. `create_all` only creates missing tables; it never alters existing tables.
- The only migration is a hardcoded SQLite `ALTER TABLE plans ADD COLUMN price_usd INTEGER DEFAULT 0` in `SQLITE_MIGRATIONS`, run only when the database URL starts with `sqlite`, and only if the column is absent. It does not backfill values and does not run on PostgreSQL.
- Existing databases therefore get `price_usd = 0`, which breaks USD checkout. The backend DB is exactly this case.
- PostgreSQL deployments with an old schema would not get `price_usd` at all; queries selecting it would fail. A fresh PostgreSQL gets the column from models, but an existing one needs a manual/tooled migration.
- There is no migration test, no backup before migration, and no rollback plan. The working-tree migration is staged but not in HEAD, so a deployment of HEAD would not even add the column.
- Recommended: introduce Alembic (or a simple versioned migration runner), add an initial migration matching the models, backfill prices, and run it on both SQLite/Postgres before deploying.

### 5.8 Connection summary

- One process-wide SQLAlchemy engine per process; one session per request via `get_db`; sessions closed in `finally`.
- SQLite file path is cwd-relative; Postgres URL is configured via `DATABASE_URL` (compose overrides it).
- Publish/media directories are filesystem paths, not DB connections; they are created at import and written by the publish/upload/delete paths.
- The test suite shares the first-imported engine because modules do not reinitialize config; see section 12.4.
- No connection to Redis, RabbitMQ, S3, or a queue. External connections are HTTP (gateways) and SMTP, described in section 11.

---

## 6. Feature implementation map: what exists versus what the docs/landing page claim

### 6.1 Capability matrix

| Capability | Status | Evidence / notes |
|---|---|---|
| Register/login/logout, JWT, roles | Working | `security.py`, `main.py:257-279`, 403 tests |
| PBKDF2 password hashing | Working | 16-byte salt, 200k SHA-256, `pbkdf2$salt$hash` |
| Email verification | Missing | Register immediately returns a token; no verification token/endpoint |
| Password reset/change | Missing | No routes; admin cannot set passwords either |
| Admin 2FA | Missing | No TOTP/backup codes |
| Audit log | Missing | No table/endpoint; admin actions are not recorded |
| Account suspension blocks auth | Working | `get_current_user` checks `status == active` |
| Role change only super_admin | Working | `update_user` 963-968 |
| Plans seeded, create plan | Working | 3 plans; `POST /api/admin/plans`; no update/delete |
| Plan limits (sites/storage) | Not enforced | `create_site`/media never compare to plan; verified Free can create 2+ sites |
| Manual orders + admin verify | Working | `main.py:392-414` |
| Manual payment creates subscription/invoice/period | Missing | Verify only sets order status and user.plan_id |
| Online checkout SSLCommerz/Stripe | Code exists, mocked/tested | `main.py:541-631`; live gateway not tested |
| Paddle | Stub 501 | `main.py:634-639` |
| Checkout webhook idempotency | Working in tests | Stripe event id / SSLCommerz val_id; `test_payments.py` |
| Gateway signature/validation | Implemented | Stripe signature; SSLCommerz validation API call |
| Subscription row/period | Simulated | `_upgrade_user_plan` sets a fresh 30-day period; no recurring billing |
| Auto-renewal/expiry scheduling | Missing | No scheduler/cron; manual admin endpoints only |
| Expiry downgrade | Function + endpoint | `_downgrade_expired_subscriptions`; test passes |
| Expiry warnings | Function + manual endpoint | Off-by-one/no dedup/no scheduler (section 10.4) |
| Invoices (online paid) | Working | `GET /api/payments/invoices...` |
| Receipts/manual invoices | Missing | Manual orders are not invoices; no receipt endpoint |
| Refunds/cancellations | Missing | No endpoints/state transitions |
| Site create/publish/unpublish/suspend/unsuspend | Working | `main.py:305-388`, admin routes |
| Plan-based site limit | Missing | No check; Free can create unlimited sites |
| Templates (4 keys) | Stored but not rendered differently | `TEMPLATES` 4 values; `render_site` ignores `template` |
| Editor fields (title/hero/color/template/hero image) | Working | `PUT /api/sites/{id}`; immediate republish |
| Multi-page/editor sections/drag-drop | Missing | Single generic page |
| Custom domain/DNS/SSL | Missing | No domain field/route/check; Caddy has no wildcard |
| SEO meta/sitemap/robots | Missing | No fields/routes; landing claims them |
| Contact-form inbox | Missing | No form submissions table/route/endpoint |
| Analytics/visits | Missing | No tables/routes |
| Publish history/rollback | Missing | Overwrites one `index.html` |
| Site deletion | Missing | No `DELETE /api/sites/{id}`; subdomains are permanent |
| Media upload/serve/delete | Working | Extension whitelist, 5 MB/file, generated names, hero clearing |
| Media content-type sniffing | Missing | Extension only; no magic bytes |
| Per-plan total storage | Missing | Only per-file 5 MB |
| Public media by sequential ID | Working but privacy risk | `/media/{id}` has no auth; enumerable |
| Tickets create/list/replies/close | Partial | Staff can reply/close; users cannot reply; no reopen/notifications |
| Employee dashboard/users | Working | Also exposes pending payment count (docs say no payments) |
| Admin dashboard/users/sites/payments/employees | Working | Counts/revenue; no reports/export/audit |
| Admin plan edit/delete | Missing | Create only |
| Admin role/status/plan changes | Working | Role only super_admin; no self-lock prevention/last-superadmin guard |
| Email scaffold/SMTP/dev logging | Working as a scaffold | Only expiry warnings use it; no verification/payment/ticket mail |
| Docker/Compose/Caddy | Written, untested | No healthcheck/non-root/migrations/backups; Caddy placeholder/no wildcard |
| Backups/restore/monitoring/legal | Missing | No scripts/pages |

### 6.2 Authentication and roles in detail

- **Registration** (`main.py:257-266`): requires name ≥2, email, password ≥8; lowercases email; rejects duplicate with 409; assigns role `user` and the Free plan if present; returns a token and public user object. No verification, no terms acceptance, no invite code.
- **Login** (`269-274`): looks up lowercase email, verifies PBKDF2, returns token/user; generic 401 "Invalid email or password". No lockout/rate limit.
- **Token** (`security.py:33-40`): JWT HS256 with `sub` (user id), `email`, `role`, `exp` = now + 7 days. The role/email claims are not used for authorization; the DB user is reloaded, so role/status changes take effect even if the token is old (suspended users are rejected). There is no logout/revocation endpoint; logout only deletes the client token.
- **Current user** (`security.py:43-56`): requires `Authorization: Bearer`; decodes; loads user; rejects missing/suspended with 401. No audience/issuer, no token version, no device/session tracking.
- **Role guard** (`59-65`): `require_role(*roles)` returns 403 if the DB role is not listed. Routes use combinations: admin/super_admin for admin functions; employee/admin/super admin for staff ticket/employee functions; any authenticated user for own-site/media/ticket creation.
- **Actual permission matrix** (code reality):

| Action | User | Employee | Admin | Super admin |
|---|---|---|---|---|
| Create/manage own site | ✅ | ✅ (creates own; can edit any site) | ✅ any | ✅ |
| Edit any site | ❌ | ✅ | ✅ | ✅ |
| Publish/unpublish own site | ✅ | ✅ any | ✅ | ✅ |
| See all sites | ❌ | ✅ | ✅ | ✅ |
| See all users | ❌ | ✅ (`/api/employee/users`) | ✅ | ✅ |
| Suspend/change user status/plan | ❌ | ❌ | ✅ | ✅ |
| Change user role | ❌ | ❌ | ❌ (403) | ✅ |
| Verify manual payment | ❌ | ❌ | ✅ | ✅ |
| Create employee | ❌ | ❌ | ✅ | ✅ |
| Reply/close ticket | ❌ (can read) | ✅ any | ✅ any | ✅ any |
| See pending payment count | ❌ | ✅ (employee dashboard) | ✅ | ✅ |
| Checkout/invoices | ✅ own | ✅ own | ✅ own | ✅ own |
| Platform settings/secrets | ❌ | ❌ | ❌ | ❌ (no settings endpoint exists) |

Notes: employees can create/own sites and edit any site, broader than the docs' "assist if assigned"; there is no assignment system. Admins can change any user's plan/status, including themselves (self-lock risk), and can change plans without payment. There is no explicit "employee cannot see payments" enforcement beyond the dashboard count; `GET /api/admin/payments` is admin-only.

### 6.3 Plans and billing in detail

- **Plans** are seeded once if the table is empty. `POST /api/admin/plans` creates a plan with name/BDT/USD cents/max sites/storage/custom domain. There is no update/delete, so pricing changes require manual SQL/new plans; the landing page prices are hardcoded and will not follow API changes.
- **Manual order** (`main.py:392-399`): any authenticated user creates a pending order for any plan (including Free, amount 0) with a method/txn id. The amount is snapshotted from the plan at order time. No duplicate pending order, no idempotency key, no amount-vs-plan recheck.
- **Verify** (`403-414`): admin/super_admin sets the order `verified` and the user's `plan_id`. It does not create a `Subscription`, set a period, create an invoice/receipt, record gateway, or audit. Re-verification is harmless but redundant. There is no reject endpoint despite the `rejected` status value.
- **Online checkout** (`507-538`): any authenticated user selects a plan, gateway (`sslcommerz`/`stripe`/`paddle`), and currency (`BDT`/`USD`). Free is rejected; unknown gateway is 400; an active subscription for the same plan is 409. The amount is `price_usd` for USD or `price_bdt` for BDT, with no currency/gateway compatibility check. Paddle returns 501. The route dispatches to gateway-specific functions.
- **SSLCommerz** (`541-591`): requires store id/password (else 503); builds a tran_id, posts to `/gwprocess/v4/api.php` with 15 s timeout, stores the raw response, and on SUCCESS inserts a `PaymentSession` (initiated) and returns the gateway URL. The working-tree fix sends `float(amount)` (major BDT); HEAD sends `amount / 100.0`. `cus_phone` is hardcoded, `expires_at` is not set, and no failed/cancelled session is recorded.
- **Stripe** (`594-631`): requires a secret key (else 503); creates a Checkout Session in `payment` mode with a dynamic product/price, `unit_amount = amount` (cents for USD), success/cancel URLs to `/app#payment-success`/`#payment-cancelled`, and metadata user/plan. It inserts a PaymentSession with currency hardcoded `"USD"` and returns the session URL. It does not create a Stripe Customer/Subscription or use recurring billing; each payment is a one-time session. BDT selections are mislabeled/sent as USD (section 10.4).
- **Paddle** (`634-639`): checks keys then returns 501; no implementation.
- **Webhooks**:
  - SSLCommerz (`642-696`): reads form data, builds an idempotency key from `val_id`/tran_id, checks `WebhookEvent`, and if new verifies with the validator API using store credentials and checks `status == VALID` and tran_id match. It logs the event (processed/error), and if verified and the session exists and isn't paid, marks it paid and upgrades the plan. It does not set `expires_at`, update `gateway_response`, or handle failed/cancelled status distinctly; unverified events return 200 after logging.
  - Stripe (`699-743`): requires a webhook secret (else 503), verifies the Stripe signature over the raw body, dedupes by `stripe_<event.id>`, logs the event, and on `checkout.session.completed` finds the PaymentSession by session id, marks it paid, and upgrades. It does not check `payment_status`/amount/currency against the session, does not handle other event types, and would error if metadata is missing. It sets `processed` but never `processed_at`.
- **Upgrade** (`442-479`): sets the user's plan, finds/creates the user's single subscription, and resets plan/gateway/subscription id/status/period start/end/canceled/updated to a new active 30-day period. It stores the gateway transaction/session id in `gateway_subscription_id`, not a real recurring subscription id. It commits but does not send a receipt/email or audit.
- **Downgrade** (`482-504`): finds active subscriptions past `current_period_end`, marks them expired, sets the user to Free, commits. It does not cancel at the gateway, suspend sites, delete published files, or notify. `past_due`/`canceled` subscriptions are not processed.
- **Invoices** (`746-781`): lists paid `PaymentSession` rows for the current user; get one if owned. Returns amount/currency/gateway/status/timestamps and plan id (not plan name in the list; the single invoice includes plan name). Manual orders are excluded.
- **Expiry endpoints** (`784-795`): admin-only manual triggers for downgrade and warning emails. No scheduler, no dedup, no per-user delivery log.

Payment states actually reachable:

| Entity | States | Transitions |
|---|---|---|
| PaymentOrder | pending → verified (no reject endpoint) | manual |
| PaymentSession | initiated → paid (webhook); failed/expired are defined but unreachable | online |
| Subscription | active → expired (downgrade); past_due/canceled defined but unreachable | online |
| WebhookEvent | processed true/false; processed_at never set | webhook |

### 6.4 Sites, publishing, and media in detail

- **Create** (`305-320`): template must be in `TEMPLATES` (4 values); hero image must exist and, for users, belong to them; subdomain is slugified (lowercase, non-alnum → hyphen, collapse hyphens, max 63, fallback `mysite`); duplicate subdomain → 409; inserts a draft. No plan max-sites check, no reserved-name check, no custom domain, no pages/content, no SEO fields, no contact-form config.
- **List** (`323-328`): users see only their sites; employees/admins/super admins see all. `site_out` builds a URL using `http://` and, when `BASE_DOMAIN != localhost:8000`, assumes `subdomain.BASE_DOMAIN/` (not `/site/sub/`), which the current app/Caddy do not serve.
- **Update** (`824-846`): `SiteUpdateIn` allows name/template/title/hero_text/color/hero_image_id; validates template/hex/ownership/media; sets provided fields; if published, rewrites the HTML and returns `republished: true`. It cannot clear a hero image by sending 0 (falsy check), and changing the template has no visual effect. It does not update `published_at`.
- **Publish/unpublish** (`358-378`): publish writes the file, sets published/published_at; unpublish sets draft only, leaving the file. Suspended sites cannot be published (403). Admin suspend/unsuspend (`936-953`) sets suspended/draft; unsuspend does not auto-publish.
- **Serve** (`381-388`): public; looks up the subdomain, requires published and file existence, returns `index.html` as `text/html`. Missing/suspended/draft returns 404 JSON. The subdomain is used directly in a filesystem path after a DB lookup; API-created subdomains are slug-safe, but a malicious DB row could contain path separators (latent, not reachable through the API).
- **Render** (`344-355`): one layout; escapes title/hero; validates color with a six-digit hex regex (otherwise blue); includes an optional image by numeric id; fixed About/footer. No template-specific markup, no SEO meta, no favicon, no custom domain, no contact form, no analytics, no footer-credit removal based on plan.
- **Media upload** (`859-877`): extension whitelist `.png/.jpg/.jpeg/.webp/.gif` mapped to MIME; reads the whole file, rejects >5 MB or empty; writes `PUBLISH_DIR/_media/<user_id>/<user_id>_<uuid><ext>`; inserts Media with original name/MIME/size. No magic-byte check, no per-user total, no deduplication, no antivirus.
- **Media list/serve/delete** (`880-913`): users see/delete their own; staff see/delete any; serve is public by numeric id. Delete removes the file, clears hero references on all sites, republishes published sites, and deletes the row. If the file is missing, it still clears/deletes; if republishing fails, DB/file state can diverge.
- **Storage layout:** `published_sites/<subdomain>/index.html` and `published_sites/_media/<owner_id>/<file>`. The `_media` folder is inside the publish volume, so Docker persists both. There is no separate media bucket or cleanup job.

### 6.5 Tickets, employees, and admin in detail

- **Create ticket** (`808-812`): any authenticated user; subject ≥3, message default; status open. No email/notification, no priority/category/attachment.
- **List tickets** (`815-820`): users see their own; staff see all. Returns id/subject/status/user_id, not messages.
- **Replies** (`1013-1030`): anyone can list replies if they own the ticket (users) or are staff; staff (employee/admin/super admin) can add a reply; users get 403. There is no user reply endpoint, so customers cannot answer a staff reply. Closing (`1033-1040`) is staff-only; there is no reopen or status update from open to pending.
- **Employee dashboard** (`799-805`): counts users, sites, published sites, open tickets, pending payments. It is available to employee/admin/super admin. The pending-payment count is payment information, contrary to the roadmap's "employees cannot see payments"; it is only a count, not amounts.
- **Employee users** (`1043-1048`): staff/admin see all users' id/name/email/role/status/plan. No roles beyond that, no search/pagination.
- **Admin dashboard** (`917-927`): counts users/employees/sites/published/open tickets/pending payments and sums verified manual order amounts. It does not include online PaymentSession revenue, subscription MRR, refunds, or charts.
- **Admin users** (`298-301`): all users' public fields. **Update user** (`956-978`): admin/super_admin can change status (active/suspended) and plan_id; role changes require super_admin and a valid role. No self-protection, last-superadmin guard, password reset, or audit. **Admin payments** (`981-991`): all manual orders with user email/plan/amount/method/txn/status; no online sessions. **Create employee** (`994-1004`): admin/super_admin creates an employee with the supplied password; the response is `user_out` (no password), but the plaintext password is in the request. No email invitation/temp-password flow.
- **Admin sites** (`930-933`): all sites with owner_id/status/URL; suspend/unsuspend as above. No owner details, plan, content, or usage.

### 6.6 Email scaffold

`send_email` (`main.py:19-43`) supports SMTP host/port/user/pass/from; if no host, it prints a truncated dev log and returns true; otherwise it uses `smtplib.SMTP` + STARTTLS, optional login, and sends an HTML message. It has no timeout, no retry, no queue, and logs recipient/subject/body prefix (PII) to the console.

`send_expiry_warnings` (`46-73`) is the only caller. It iterates 7 and 1 day targets with an off-by-one window (section 10.4), sends to users with active subscriptions, and returns a count. It is exposed as a manual admin endpoint (`791-795`) but never scheduled and not called by registration/payment/ticket flows. There is no verification/receipt/ticket-mail integration.

### 6.7 Explicitly not implemented (despite claims/docs)

- Step 3 blueprint items: landing page is built (working tree), but SEO fields, contact-form inbox, custom-domain field + DNS check are not.
- Multi-page editing, section blocks, preview/rollback/history, 10+ distinct templates, drag-and-drop, AI generation.
- Custom domain connect/DNS verification/auto-SSL; wildcard serving; HTTPS URLs.
- Contact forms on published sites and an inbox; form submissions table.
- Analytics/visits/pages/referrers; sitemap.xml/robots.txt; social preview images.
- Email verification, password reset, receipts for manual payments, ticket/contact notification emails, expiry scheduling.
- Coupons, tasks, departments, commissions, reports/CSV, announcements, audit log, employee permissions beyond the current broad staff access.
- Auto-renewal/recurring subscriptions, cancellation, refunds, dunning, proration, tax, reconciliation.
- Backups/restore drills, monitoring/alerting, legal pages, admin 2FA, rate limiting, email verification, security headers.
- Paddle integration; any real gateway account usage.

---

## 7. API reference (all routes)

Base: the FastAPI app. Most JSON endpoints return 200 with a JSON body; there is no 201/204 convention. Errors are `{"detail": ...}` with 400/401/403/404/409/413/422/501/502/503 as noted. Auto-documented at `/docs` and `/openapi.json` (not mentioned in the README).

### 7.1 Public / system

| Method | Path | Auth | Purpose / behavior |
|---|---|---|---|
| GET | `/api/health` | Public | Returns `status`, `database` (ok/FAIL via `SELECT 1`), `env`, `payment_mode`. |
| GET | `/api/debug/connections` | Public | Returns DB type/connected, whether JWT secret is non-default, publish storage connected/path, SMTP configured, payment mode, base domain. Writes a temporary file to test storage. No secrets, but exposes paths/config. |
| GET | `/`, `/landing` | Public | Working tree: serves `landing.html` if present, else `index.html`. HEAD: only `/app` exists; `/` 404. |
| GET | `/app` | Public | Serves `frontend/index.html` (the panel). |
| GET | `/site/{subdomain}/` and `/site/{subdomain}` | Public | Returns the published `index.html` only if the site exists, status is `published`, and the file exists; otherwise 404 JSON. |
| GET | `/media/{media_id}` | Public | Serves an uploaded image by numeric id if the file exists; 404 otherwise. No auth/ownership. |
| GET | `/docs`, `/openapi.json` | Public (FastAPI default) | OpenAPI docs/schema. |

### 7.2 Auth / plans

| Method | Path | Auth | Purpose / behavior |
|---|---|---|---|
| POST | `/api/auth/register` | Public | name≥2, email, password≥8; lowercase email; 409 duplicate; creates `user` with Free plan; returns `{token, user}`. No verification. |
| POST | `/api/auth/login` | Public | email/password; 401 generic on failure; returns `{token, user}`. No lockout. |
| GET | `/api/auth/me` | Bearer | Current user's public fields; 401 if missing/invalid/suspended. |
| GET | `/api/plans` | Public | All plans with id/name/price_bdt/price_usd/max_sites/storage_mb/custom_domain. |
| POST | `/api/admin/plans` | Admin/Super admin | Creates a plan from `PlanIn`; duplicate name → 500 (integrity error, not handled); no update/delete. |

### 7.3 Sites / editor

| Method | Path | Auth | Purpose / behavior |
|---|---|---|---|
| POST | `/api/sites` | Bearer (any logged-in role) | Creates a draft: template in 4 values, subdomain slugified/unique, optional owned hero image; no plan limit. Returns site incl. URL. 409 duplicate subdomain, 422 unknown template, 404 bad hero image. |
| GET | `/api/sites` | Bearer | User: own sites; employee/admin/super admin: all. Returns `site_out` list. |
| PUT | `/api/sites/{site_id}` | Bearer (user owns; staff any) | Updates supplied fields (name/template/title/hero_text/color/hero_image_id); validates template/hex/ownership/media; if published, rewrites HTML and returns `republished`. 404 not owned/not found, 422 invalid template/color, 404 bad hero image. Cannot clear hero with 0. |
| POST | `/api/sites/{site_id}/publish` | Bearer (user owns; staff any) | Writes HTML, sets `published`/`published_at`; 403 if suspended, 404 missing/not owned. |
| POST | `/api/sites/{site_id}/unpublish` | Bearer (user owns; staff any) | Sets `draft`; leaves the HTML file; 404 missing/not owned. |
| POST | `/api/admin/sites/{site_id}/suspend` | Admin/Super admin | Sets `suspended`; existing HTML remains but `/site/...` 404s; 404 missing. |
| POST | `/api/admin/sites/{site_id}/unsuspend` | Admin/Super admin | Sets `draft` (does not auto-publish); 404 missing. |

### 7.4 Media

| Method | Path | Auth | Purpose / behavior |
|---|---|---|---|
| POST | `/api/media` | Bearer | Upload one image (`multipart/file`); extension whitelist, ≤5 MB, non-empty; writes under `_media/<user_id>/`; returns media JSON (id/original_name/content_type/size/url/owner_id). 422 bad type/empty, 413 too large. Orphan file if DB insert fails. |
| GET | `/api/media` | Bearer | User: own; staff: all; returns metadata/URLs, newest first. |
| DELETE | `/api/media/{media_id}` | Bearer (user owns; staff any) | Deletes file, clears hero references on all sites, republishes published sites, deletes row; 404 missing/not owned. Returns `{deleted}`. |

### 7.5 Manual payments / invoices / subscriptions

| Method | Path | Auth | Purpose / behavior |
|---|---|---|---|
| POST | `/api/payments/manual-orders` | Bearer | Creates a pending order for a plan (any plan incl. Free) with method/txn id; amount snapshot; returns id/amount/status/plan_id. No duplicate/non-empty txn/Free rejection. |
| POST | `/api/admin/payments/{order_id}/verify` | Admin/Super admin | Sets order verified and user.plan_id; returns id/status/user_plan_id. 404 missing. No subscription/invoice/period/audit/email. |
| GET | `/api/payments/invoices` | Bearer | Paid online `PaymentSession` rows for the user, newest first; amount/currency/gateway/status/timestamps/plan_id. |
| GET | `/api/payments/invoices/{invoice_id}` | Bearer | One session if owned; includes plan name; 404 if not found/not owned. It does not filter status, so an initiated session can be fetched by its owner. |

### 7.6 Checkout / webhooks / expiry

| Method | Path | Auth | Purpose / behavior |
|---|---|---|---|
| POST | `/api/payments/checkout` | Bearer | Body plan_id/gateway/currency. Rejects Free (400), unknown gateway (400), missing plan (404), non-positive amount in that currency (400), duplicate active subscription for same plan (409). Dispatches SSLCommerz/Stripe/Paddle; returns `{gateway, session_url, session_id}` or 503/502/501/400. No gateway/currency compatibility check; no expires_at. |
| POST | `/api/payments/webhook/sslcommerz` | Public gateway | Form POST; idempotency by `sslcommerz_<val_id or tran_id>`; verifies with SSLCommerz validator when credentials/val_id exist; logs `WebhookEvent`; on valid paid session marks paid/upgrades. Returns 200 `ok` or `already_processed`; unverified returns 200 with processed=false/error. |
| POST | `/api/payments/webhook/stripe` | Public gateway (Stripe signature) | Raw body + `stripe-signature`; verifies with webhook secret (503 if missing, 400 invalid); idempotency by `stripe_<event.id>`; handles `checkout.session.completed`, marks paid/upgrades; logs events; returns 200/400. Other event types are logged but unprocessed. |
| POST | `/api/admin/subscriptions/expire-check` | Admin/Super admin | Downgrades active subscriptions past period end to Free/expired; returns `{downgraded}`. No gateway cancellation/site suspension/email. |
| POST | `/api/admin/subscriptions/send-expiry-warnings` | Admin/Super admin | Sends 7/1-day-style warnings using the off-by-one logic; returns `{sent}`. No scheduler/dedup. |

### 7.7 Tickets / employee / admin

| Method | Path | Auth | Purpose / behavior |
|---|---|---|---|
| POST | `/api/tickets` | Bearer | Creates an open ticket for the user (subject≥3, message default). Returns id/subject/status. |
| GET | `/api/tickets` | Bearer | User: own; staff: all. Returns id/subject/status/user_id (no messages). |
| GET | `/api/tickets/{ticket_id}/replies` | Bearer (ticket owner or staff) | Lists replies oldest-first; 404 if not found/not owned. |
| POST | `/api/tickets/{ticket_id}/replies` | Employee/Admin/Super admin | Adds a staff reply; 404 missing, 403 for users. Returns reply JSON. |
| POST | `/api/tickets/{ticket_id}/close` | Employee/Admin/Super admin | Sets status closed; 404 missing. No reopen. |
| GET | `/api/employee/dashboard` | Employee/Admin/Super admin | Counts users/sites/published/open tickets/pending payments. |
| GET | `/api/employee/users` | Employee/Admin/Super admin | Lists all users' id/name/email/role/status/plan_id. |
| GET | `/api/admin/dashboard` | Admin/Super admin | Counts users/employees/sites/published/open tickets/pending payments and verified manual revenue BDT. |
| GET | `/api/admin/users` | Admin/Super admin | Lists all users' public fields. |
| PATCH | `/api/admin/users/{user_id}` | Admin/Super admin (role changes Super admin only) | Updates supplied role/status/plan_id; validates role/status/plan; 404 missing, 403 non-super-admin role change, 422 invalid role/status, 404 invalid plan. No self/last-admin guard/audit. |
| GET | `/api/admin/sites` | Admin/Super admin | Lists all sites with owner_id/status/URL. |
| GET | `/api/admin/payments` | Admin/Super admin | Lists all manual orders with user email/plan/amount/method/txn/status. |
| POST | `/api/admin/employees` | Admin/Super admin | Creates an employee user with the supplied password; 409 duplicate; returns public user. No invitation/email. |

### 7.8 API contract notes and gaps

- Request/response models are partial: most endpoints return dicts, not Pydantic response models, so the OpenAPI schema is looser than the code.
- No pagination/filtering/sorting parameters on list endpoints; no field selection.
- Ownership is often enforced with 404 rather than 403 (good for avoiding enumeration), but staff endpoints intentionally expose all data.
- The API has no versioning prefix (`/api/v1`), no correlation IDs, no custom error codes, and no rate-limit headers.
- Webhooks are publicly reachable and rely on gateway validation/signature; there is no IP allowlist, replay window beyond gateway event ids, or raw-body archive beyond `WebhookEvent.payload`.
- The checkout flow returns a gateway URL and relies on the user returning to `/app#payment-success`; the frontend does not poll or verify the return URL, and the backend has no return endpoint. Activation depends solely on the webhook.
- There is no endpoint to mark a payment failed/cancelled, expire a session, refund, or reconcile a manual order; those states/columns exist but are unused.

---

## 8. Frontend deep dive

### 8.1 Control panel (`frontend/index.html`, 207 lines)

**Structure:** A single dark-themed page with a header (API base, health test, login status) and cards for: login/register, plans, create website, my sites/editor, media, buy plan (online + manual), invoices, support tickets, admin panel, employee panel. There is no build step, router, CSS framework, or TypeScript; behavior is inline `onclick` handlers calling global functions.

**State:** `token` from `localStorage["hy_token"]` (an odd key name), `me` (current user), `mySites`, `myMedia`, `myTickets`. `api()` prefixes `location.origin`, sends `Authorization: Bearer` and JSON headers, parses JSON, and throws on non-2xx using `detail`. `esc()` uses DOM textContent→innerHTML to reduce XSS. `logout()` clears the token and lists. `refreshMe()` revalidates the token on load and logs out on failure.

**Function map (grouped):**

| Area | Functions | Behavior |
|---|---|---|
| Health/plans | `health`, `loadPlans` | Calls `/api/health` and `/api/plans`; renders plan names/BDT/USD/limits; fills online and manual plan selects (excludes Free). |
| Auth | `register`, `login`, `setToken`, `refreshMe`, `logout` | Register/login POST; store token; refresh user; clear on logout. No email verification, password reset, or session expiry UX. |
| Sites/editor | `createSite`, `loadSites`, `publish`, `unpublish`, `openEditor`, `saveEditor` | Create/publish/unpublish; render a table with name/URL/status/template and actions; load a site into editor fields; PUT title/hero/color/template/hero image; show "live page updated" if republished. |
| Media | `uploadMedia`, `loadMedia`, `delMedia` | FormData upload; list thumbnails/sizes; delete and refresh sites. |
| Checkout | `checkout`, `order` | Online: POST plan/gateway/currency, redirect to `session_url` or show session id. Manual: POST plan/txn id, show pending order. Independent gateway/currency selects. |
| Invoices | `loadInvoices` | Lists paid online sessions; formats amount as `(amount/100).toFixed(2)` with ৳ or $ based on currency; shows plan id, not name. |
| Tickets | `ticket`, `loadTickets`, `showReplies`, `reply`, `closeTicket` | Create/list; staff see reply/close inputs; users can view replies. No user reply endpoint. |
| Admin | `loadAdmin`, `userStatus`, `userPlan`, `loadAdminPayments`, `verifyPay`, `loadAdminSites`, `suspend`, `unsuspend`, `createEmployee` | Dashboard stats; users table with suspend/activate and plan select; payments queue with verify; all sites with suspend/unsuspend; create employee. No role-change UI, no reports/audit. |
| Employee | `loadEmp` | Dashboard counts; ticket queue reused from the tickets section. |

**UI/UX issues:**

- `/app#signup` is used by the landing page, but the panel has no element with `id="signup"`; the anchor does nothing. The login/register card is not targeted.
- Invoices show `(amount/100)` for every currency, so BDT 499 displays as ৳4.99; they also show `plan_id` instead of the plan name.
- The panel never displays the owner's plan limits (max sites/storage), so a Free user gets no warning before creating unlimited sites.
- No role-change UI even though the admin API supports it (super admin only). No user detail/audit, no employee assignment, no reports.
- Staff can reply/close any ticket; users cannot reply at all. There is no "pending/reopen" status.
- The admin dashboard error is shown in `authMsg`, not a dedicated admin error area; some actions use `alert` instead of consistent messaging.
- No loading/disabled states, no confirm dialogs for suspend/delete/create employee, no pagination, no empty-state guidance beyond simple text, limited accessibility (no labels/roles/landmarks beyond headings, color inputs, inline icons).
- Token in `localStorage` is readable by any XSS; there is no CSP, no refresh/token expiry handling beyond a failed `/me` on full reload, and no server-side logout/revocation.
- The panel uses `http://` URLs from the API for site links; in production behind HTTPS these links are plain HTTP. For non-local domains the URL assumes subdomain routing that is not configured (actual route is `/site/<sub>/`).
- `loadAdmin`/`loadEmp` call multiple endpoints without error aggregation; one failure can leave parts stale.
- The health/plans calls run on page load before login; fine (public), but errors are quiet for plans.

### 8.2 Landing page (`frontend/landing.html`, 545 lines)

**Structure:** Sticky header with logo/nav/Control Panel/Get Started; hero with badge, H1, subtitle, CTAs, and four stats; trust badges; features grid (9 cards); templates section with 6 SVG-gradient cards (Business, Portfolio, Shop, Landing, Clinic, Restaurant) and a "View All 10+" link; pricing with Monthly/Yearly toggle and 3 cards (Free, Pro "Most Popular", Business); CTA section; footer with Product/Company/Legal columns and social icons; JavaScript for the yearly toggle, smooth scrolling, and IntersectionObserver reveal.

**Content claims vs reality:**

- Hero stats: "500+ Sites Published", "50+ Active Users", "99.9% Uptime", "৳0 To Start" — fabricated; no analytics/telemetry and no such data in the DB.
- Badge: "New: AI-powered content suggestions & multi-page sites" — not implemented.
- Features: multi-page builder, 10+ templates (Business/Portfolio/Shop/Landing/Clinic/Restaurant/Agency/Real Estate/NGO/Coaching), custom domain/free subdomain, team/client management, SEO/analytics, contact forms/lead inbox, automatic backups/rollback, SSLCommerz/Stripe payments, white-label. Most are not implemented; the renderer has one layout and 4 template keys.
- Templates: 6 cards, but text says 10+ and "View All 10+"; all thumbs are SVG gradients, not real previews; all CTAs go to `/app#signup` (dead anchor in the panel).
- Pricing: Free 0, Pro 499/month (yearly 4,990), Business 1,499/month (yearly 14,990); yearly toggle rewrites BDT text and says "Save 17%". The math (10 months' price) is consistent with ~17%, but USD pricing is mentioned in a footnote and not displayed; the yearly toggle is BDT-only. Prices are hardcoded, not fetched from `/api/plans`, so they can drift.
- CTA/footer: "Join hundreds..." and copyright "© 2025" (project year is 2026). Company/Legal links are `#` placeholders (Terms/Privacy/Refund/Cookie/GDPR/About/Blog/Careers/Press/Contact), so clicking them does nothing (smooth-scroll handler prevents default and finds no target).
- Responsive CSS is present (768px/480px), dark theme, Inter font from Google Fonts (external connection), inline SVG icons. Accessibility is basic: no skip link, some interactive content is divs/buttons without full labels, and the reveal animation sets opacity 0 until observed (if JavaScript/IntersectionObserver fails, cards can remain invisible).
- No API calls, no auth, no form actions; it is a static marketing page. The "Get Started Free" CTA points to `/app#signup`, which is a dead anchor.

### 8.3 Frontend–backend contract and mismatches

- The panel uses: `/api/health`, `/api/plans`, `/api/auth/register|login|me`, `/api/sites`, `PUT/DELETE` sites/publish/unpublish, `/api/media`, `/api/payments/manual-orders`, `/api/payments/checkout`, `/api/payments/invoices`, `/api/tickets`, `/api/tickets/{id}/replies`, `/api/tickets/{id}/close`, `/api/admin/*`, `/api/employee/*`.
- The landing page uses no backend endpoints; its prices/stats/templates are hardcoded.
- Mismatches/gaps:
  - Invoice amount division by 100 is wrong for BDT major units; plan id is shown instead of plan name.
  - Gateway/currency are independent in the UI, but the backend does not enforce compatible pairs; the wrong pairs create wrong gateway payloads.
  - The panel displays BDT and USD prices from `price_usd/100`, which is correct for the seeded cents, but stale databases with `price_usd=0` show $0.00 and cannot complete USD checkout.
  - `/app#signup` is a dead anchor; no signup-specific section/scroll.
  - The panel assumes the site URL from `site_out`; in production that URL may be HTTP/subdomain-based while the actual served path is `/site/<sub>/`.
  - The panel has no plan-limit/storage display, no verification/reset/2FA, no role management, and no receipt view for manual payments.

---

## 9. Security analysis

### 9.1 Implemented controls

- Passwords: PBKDF2-HMAC-SHA256, 200,000 iterations, 16-byte random salt, stored as `pbkdf2$<salt hex>$<hash hex>`; comparison uses `hmac.compare_digest`.
- Sessions: JWT HS256 with 7-day expiry; bearer token via `HTTPBearer`; token includes user id/email/role.
- Authorization: DB user reloaded per request; suspended users rejected; `require_role` checks; ownership checks for user-owned sites/media/tickets (often returning 404 to reduce enumeration).
- Input validation: Pydantic length/min values; template allowlist; six-digit hex color; media extension whitelist; media size/empty checks; email lowercase; unique email/subdomain.
- Output handling: generated HTML escapes title/hero and validates color; frontend uses textContent-based escaping for rendered data; filenames are generated (not user-supplied paths).
- Payments: Stripe webhook signature verification; SSLCommerz server-side validation with store credentials and tran_id check; idempotency keys for webhook events; checkout sessions created server-side with server-side amounts/metadata.
- Transport/deployment: Docker/Caddy intended to provide HTTPS; local dev is HTTP. `.env` is gitignored; secrets are not in tracked source (except default placeholders/docs).
- Errors: login uses a generic message; ownership violations often return 404.

### 9.2 Threat model (short)

- **Account takeover:** stolen/forged JWT (default/weak secret), XSS reading localStorage, credential stuffing (no rate lock), password reuse (no breach check), email verification absence.
- **Privilege escalation:** role/status/plan changes, staff broad access, self-lock/last-admin, admin actions without audit.
- **Data exposure:** public sequential media IDs, staff/user list endpoints, debug endpoint, unescaped email HTML, PII in logs/webhook payloads.
- **Payment fraud/errors:** wrong currency/amount combinations, stale zero USD prices, manual verification without txn/amount checks, duplicate/orphan sessions, webhook replay/duplicates (partially mitigated), no reconciliation/refunds.
- **Hosting/filesystem:** path traversal via crafted subdomain (not reachable via API but latent), uploaded file content-type abuse, disk exhaustion (no total storage/quota), stale published files after unpublish/suspend, file/DB consistency.
- **Availability:** no rate limits/body limits, SQLite write contention, no backups, single process/worker, untested Docker/Postgres startup order.
- **Secrets:** `.env` not loaded (defaults), default admin password, default JWT secret fallback, `.env` may be included in zips/backups, no secret rotation.

### 9.3 Findings and risk table

Severity: P0 = critical/blocking; P1 = high/should fix before launch; P2 = medium/low/cleanup. "Evidence" points to code/tests/runtime probes.

| ID | Sev | Finding | Evidence | Impact | Fix |
|---|---|---|---|---|---|
| SEC-01 | P0 | `.env` is not loaded by app code; direct/START_HERE runs use built-in defaults, including default JWT secret and default admin password. `.env.example` also ships placeholders/default admin. | No `load_dotenv` in `backend/app/*.py`; `config.py` uses `os.getenv`; `START_HERE.bat` runs uvicorn without loading `.env`; probe showed `JWT_IS_DEFAULT True`, `/api/debug/connections` `jwt_secret.configured False`. Docker uses `env_file`, so behavior differs by launch method. | Anyone with the repo/default credentials can forge admin tokens or log in as admin; production secrets may be default. | Add explicit `python-dotenv` loading (with production guard) or require env vars and fail fast on defaults; set a unique 32+ byte JWT secret; change/bootstrap admin password; refuse to start with default secrets in production; document per launch method. |
| SEC-02 | P0 | Existing SQLite DBs have `price_usd = 0`; Stripe USD checkout returns 400 "Plan not available in USD". | `backend/oxycarebd.db` plans show 0/0/0; probe returned 400. Root DB lacks the column; working-tree migration adds it with 0 and no backfill. | USD revenue is blocked for existing deployments; new DBs are fine, so it appears only after migration/upgrade. | Add a data migration/backfill setting Pro=900/Business=2500 cents (and correct BDT if needed); test migration; consider re-seeding/update logic; delete/archive stale DBs. |
| SEC-03 | P1 | Gateway/currency pairs are not enforced; Stripe+BDT sends USD 499; SSLCommerz+USD sends BDT 900. | `main.py` hardcodes `currency: "usd"` in Stripe and `currency: "BDT"`/major amount in SSLCommerz; UI selects gateway and currency independently; probe captured the wrong values. | Customers can be charged the wrong currency/amount (e.g., $4.99 instead of ৳499, or ৳900 instead of $9.00); reconciliation/manual refunds needed. | Enforce matrix (SSLCommerz↔BDT, Stripe↔USD or add BDT Stripe support with proper currency/units); normalize amounts/units; disable invalid UI combinations; add tests; reconcile. |
| SEC-04 | P1 | Plan limits/storage are not enforced; Free can create unlimited sites and media is only per-file capped. | `create_site`/upload have no plan check; probe created 2 sites with Free (both 200). Models include max_sites/storage_mb but nothing reads them. | Free users consume server storage/subdomains and can exceed intended capacity; Business/Pro value proposition weak; cost overrun. | Enforce max_sites on create/publish and total storage on upload; return 402/403 with clear messages; add tests; decide beta policy. |
| SEC-05 | P1 | Invoice display divides BDT major units by 100; shows plan id instead of name. | `index.html` invoice renderer `(amount/100)`, `${i.plan_id}`. | Wrong amounts on receipts/invoices; customer trust/support burden. | Format by currency (BDT major, USD cents); include plan name; add a unit test/UI check. |
| SEC-06 | P1 | No rate limiting/lockout on login/register/checkout; no email verification/password reset/2FA/audit. | `security.py`/`main.py` have no limiter/verification/reset/2FA/audit tables. | Credential stuffing/abuse, account takeover via unverified email, lockout support burden, compliance/observability gaps. | Add rate limits/lockouts, email verification, reset via signed tokens/email, 2FA for admin, audit log; prioritize admin 2FA and login limits. |
| SEC-07 | P1 | JWT in `localStorage`, 7-day expiry, no revocation/rotation, no CSP/security headers. | `index.html` localStorage; `security.py` 7 days; no CSP/headers/refresh. | XSS becomes token theft; logout is client-side only; stale tokens valid for 7 days; clickjacking/MIME sniffing/headers missing. | Consider HttpOnly cookies+CSRF (if same-site), short-lived access/refresh tokens, revocation version, CSP/headers (HSTS/X-Content-Type-Options/X-Frame-Options), HTTPS only. |
| SEC-08 | P1 | Public media by sequential ID; staff/user lists expose emails; debug endpoint unauthenticated; webhook payloads/PII stored/logged. | `GET /media/{id}` no auth; `employee/users`, `admin/users`, `debug/connections`; `WebhookEvent.payload`; `send_email` logs. | Privacy/information disclosure; media enumeration; config/path disclosure; PII retention risk. | Require auth/signed URLs for private media, minimize list fields, protect/limit debug, redact/truncate webhook payloads, set retention/encryption, log minimally. |
| SEC-09 | P1 | Uploads validated by extension only; whole file read before size check; no total storage/quota; no antivirus. | `upload_media` extension/size after read; no content sniff/quota. | Malicious content with allowed extension, memory/disk exhaustion, stored XSS if content-type mishandled (currently MIME from extension), cost overrun. | Validate magic bytes/MIME, stream/limit body size, enforce quota, scan/rewrite images, serve with `X-Content-Type-Options: nosniff`/CSP. |
| SEC-10 | P1 | Docker/prod hardening gaps: runs as root, no healthcheck, no Postgres healthcheck/retry, default `POSTGRES_PASSWORD` fallback, Caddy placeholder/no wildcard, no migrations/backups. | `Dockerfile` no USER/HEALTHCHECK; compose default password; Caddyfile apex only; no migration/backup. | Deployment failures, default DB password, root container, outage/startup race, insecure production config. | Non-root user, healthchecks/`depends_on: service_healthy`, required secrets (no fallback), real Caddy wildcard/HTTPS, migration/backup/restore, resource limits, read-only fs where possible. |
| SEC-11 | P1 | No CSRF consideration if cookies are ever used; no CORS; no security headers; no body-size limit. | No CORSMiddleware/middleware; no headers; no body limit. | Cross-origin/cookie-based attacks if auth moves to cookies; browser header-based attacks; large-body DoS. | Add CORS only for known origins; CSP/headers; reverse-proxy body limits; keep bearer tokens or implement CSRF properly. |
| SEC-12 | P2 | Unpublish/suspend leave HTML files; no versioning/rollback; file/DB writes not transactional; orphan files on failed DB writes. | `unpublish` sets draft only; `write_published` separate from commit; upload/verify order. | Stale content/disk growth, inconsistency on failure, confused recovery. | Delete/rewrite on state changes, versioned directories + rollback, DB+file compensation/transactions, cleanup jobs, tests. |
| SEC-13 | P2 | Expiry warnings off-by-one/no dedup/no scheduler; downgrade doesn't cancel gateway/suspend sites/notify; past_due/canceled unprocessed. | `main.py:53-57`, `482-504`, `791-795`; no scheduler. | Late/missing/duplicate emails, expired accounts still published/billed ambiguity, reconciliation gaps. | Correct windows (6-7d and 0-1d), dedup keys, scheduler/worker, gateway cancellation, site/status policy, emails, tests. |
| SEC-14 | P2 | Manual orders: empty txn allowed, Free plan allowed, no duplicate pending/amount recheck, no reject endpoint, no subscription/invoice/period. | `main.py:392-414`, models. | Unverified/zero/duplicate revenue records, admin error, incomplete invoicing. | Require non-empty txn/valid plan, reject Free or handle separately, duplicate/idempotency checks, amount recheck, reject endpoint, create subscription/invoice/audit. |
| SEC-15 | P2 | Paddle stub 501; `PAYMENT_MODE` unused; `expires_at`/`processed_at` never written; `gateway_subscription_id` stores transaction ids. | `main.py:634-639`, `34`, `114`, `127`, `460/471/693/739`. | False feature completeness; confused data models; no expiry/cancellation reconciliation. | Implement or remove Paddle, honor payment mode, write expiry/processed timestamps, use real subscription ids or rename fields. |
| SEC-16 | P2 | User cannot reply to tickets; no reopen/status notifications; employee sees pending payment count contrary to docs. | `add_reply` staff-only; `close_ticket` staff-only; employee dashboard includes pending_payments. | Support workflow friction, customers can't clarify, policy/expectation mismatch. | Add user reply/status/reopen, email notifications, role-based dashboard fields, update docs. |
| SEC-17 | P2 | Test isolation: app/engine imported once; later test modules' env vars don't rebind; shared temp DB; order-dependent. | `conftest.py`/test modules set env before import; SQLAlchemy engine module-level; pytest runs modules in one process. | Tests may pass while masking cross-test state/order bugs; weaker confidence. | Use fixtures/`dependency_overrides`/fresh engine per test or session-scoped app with temp DBs; assert isolation; run shuffled/repeat. |
| SEC-18 | P2 | Docs/landing drift and fake metrics; dead `#signup`; placeholder legal/company links; copyright 2025; outdated SIMPLE_STEPS/VSCODE zip refs; `.env.example` typo uncommitted. | `landing.html:173-177,200-242,368-417`; `index.html` no `id="signup"`; docs lines; git diff. | Misleading users/trust, broken CTAs, support confusion, compliance/reputational risk. | Update docs to actual code/test counts, remove/ground metrics, fix anchors/links, add legal pages, update setup docs, commit fixes. |
| SEC-19 | P2 | Minor code quality: unused imports/vars (`StaticFiles`, `SQLEnum`, `InvoiceOut`, `os_writable` naming), no response models, no pagination, no logging config, no error tracking, no CI. | `main.py`/`models.py` imports; routes; repo files. | Maintenance/observability debt; harder onboarding/security reviews. | Lint/format, remove dead code, add response models/pagination, structured logs/error tracking, CI tests/build. |

### 9.4 Hardening checklist before public launch

**Authentication/session:** strong unique JWT secret (32+ bytes), change bootstrap admin password, load/require secrets explicitly, short-lived access + refresh tokens or server-side sessions, revocation/logout, rate limiting/lockout, email verification, password reset, optional 2FA (admin first), password policy/breach check, secure cookies if used, CSP/headers, HTTPS/HSTS.

**Authorization:** server-side role/ownership checks everywhere (already mostly), least privilege for employees (no payment counts/details unless required), self/last-admin protection, audit log for admin actions, authorization tests for every route.

**Data/payments:** migrations with backfill, one database path, plan/storage quotas, gateway/currency matrix, amount/unit normalization, webhook verification/idempotency/reconciliation, refund/cancellation/failed/expired handling, manual txn validation, receipts/invoices, backups/restore, PII redaction/retention, encryption at rest where required.

**Hosting:** non-root container, healthchecks, Postgres healthcheck/retry, real secrets (no fallback), Caddy wildcard/HTTPS/headers, body-size/rate limits at proxy, monitoring/alerting, logs without PII, CI tests/build, Docker pinned images, read-only filesystem where possible, backup/restore drill.

**Product/ops:** update docs/landing to reality, remove fake claims, fix anchors/links, add legal pages, plan for support/email, staging environment, sandbox payment tests, incident/rollback plan.

See section 16 for a sequenced roadmap with acceptance criteria.

---

## 10. Payments and webhooks deep dive

### 10.1 Manual payment flow

1. User selects a plan and a transaction ID, clicks "Submit for verification" (or `POST /api/payments/manual-orders`).
2. Backend snapshots the plan's `price_bdt`, inserts a `PaymentOrder` with status `pending`, method (default `manual_bkash`), txn id, and returns order id/amount/status.
3. User sends bKash/Nagad/bank money outside the app (not modeled).
4. Admin opens the panel, sees pending manual orders (`GET /api/admin/payments`), and calls `POST /api/admin/payments/{id}/verify`.
5. Backend sets the order `verified` and the user's `plan_id`. No subscription, period, invoice, receipt, email, audit, or gateway record is created.
6. The user can log in/out and use the new plan immediately (no server-side plan entitlement checks exist anyway).

Data written: one `payment_orders` row plus a user update. Data not written: `payment_sessions`, `subscriptions`, `webhook_events`, invoices, audit log. The `rejected` status exists but there is no reject endpoint; duplicate verifications are harmless; empty txn ids and Free plans are accepted.

### 10.2 Online payment flow (SSLCommerz / Stripe)

Common steps:

1. User selects plan/gateway/currency and clicks "Pay Online" (`POST /api/payments/checkout`).
2. Backend validates the user/plan/gateway/currency, rejects Free/unknown/invalid, checks for an active subscription for the same plan, computes the amount (BDT major or USD cents), and calls the gateway.
3. Gateway returns a session/checkout URL; backend inserts a `PaymentSession` with status `initiated` and returns `{gateway, session_url, session_id}`.
4. User is redirected to the gateway's hosted page, pays, and the gateway redirects back to `/app#payment-success` (frontend only shows a message; no server verification).
5. The gateway sends a webhook to `/api/payments/webhook/{gateway}` (SSLCommerz IPN/form or Stripe event).
6. Backend records a `WebhookEvent` (idempotency key), verifies the gateway (Stripe signature; SSLCommerz validation API/tran_id/status), and if valid marks the session `paid` and calls `_upgrade_user_plan`.
7. `_upgrade_user_plan` sets the user's plan and upserts a `Subscription` with a fresh 30-day period, storing the gateway transaction/session id.
8. The user sees the new plan on `/api/auth/me`; the invoice list includes the paid session. No receipt email/renewal is created.

ASCII flow:

```text
client -> POST /checkout -> validate -> gateway create session
client <- session_url
client -> gateway hosted page -> pay
gateway -> webhook -> verify -> WebhookEvent (dedupe)
     -> PaymentSession.paid -> Subscription(new 30d) -> user.plan_id
client -> GET /auth/me, /invoices (new plan/paid invoice)
```

SSLCommerz specifics: `gwprocess/v4/api.php` with store id/password, amount (major BDT after the working-tree fix; HEAD divides by 100), currency BDT, tran_id, customer/email/phone (phone hardcoded), success/fail/cancel URLs, and 15 s timeout. On SUCCESS it stores the raw response and returns `GatewayPageURL`. The webhook validates via the validator API with `val_id`, `tran_id`, `status=VALID`, and amount/currency (the code checks status/tran_id; amount handling is limited). Idempotency key is `sslcommerz_<val_id or tran_id>`.

Stripe specifics: Checkout Session `mode=payment`, dynamic product/price with `unit_amount` (cents for USD), `currency: "usd"` hardcoded, success/cancel URLs, metadata user/plan. It inserts a PaymentSession with currency hardcoded `"USD"`. The webhook verifies the signature with the raw body, dedupes by event id, handles `checkout.session.completed`, finds the session by `session_id`, marks paid, and upgrades. It does not check `payment_status`, amount, currency, or metadata presence; other event types are logged but unprocessed.

Paddle: checks credentials then returns 501. It is not in the panel's gateway choices (only SSLCommerz/Stripe), but it is accepted by the API.

### 10.3 Data/state model for payments

| Table | Key fields | Meaning | Gaps |
|---|---|---|---|
| payment_orders | user_id, plan_id, amount_bdt, method, txn_id, status | Manual order snapshot | No invoice/subscription/period; no reject/duplicate/idempotency |
| payment_sessions | user_id, plan_id, gateway, session_id (unique), amount, currency, status, gateway_response, created_at, paid_at, expires_at | Online attempt | Amount units differ by gateway/currency; failed/expired not set; expires_at never set; no reconciliation |
| subscriptions | user_id (unique), plan_id, gateway, gateway_subscription_id, status, period start/end, canceled_at, timestamps | Simulated active subscription | One per user; gateway id is actually a transaction/session id; no real recurring id/webhooks for renewal/cancel; no proration |
| webhook_events | gateway, event_id (unique), event_type, payload, processed, error, created_at, processed_at | Idempotency/audit | processed_at never set; payload PII/unredacted; no retry/dead-letter; failed verification returns 200 |

Reachable transitions: order pending→verified; session initiated→paid; subscription active→expired (downgrade). Failed/canceled/expired session/past_due/canceled subscription states are defined but not produced by any code path. No refund/cancel/partial/proration/tax states.

### 10.4 Findings (with probe evidence)

| ID | Finding | Evidence / result | Impact |
|---|---|---|---|
| PAY-01 | Existing DB has zero USD prices; Stripe USD checkout fails. | `backend/oxycarebd.db` plans: Free 0/0, Pro 499/0, Business 1499/0; probe returned HTTP 400 `Plan not available in USD`. Root DB lacks `price_usd`; migration adds 0 without backfill. | USD payments blocked on upgraded databases; new DBs work. |
| PAY-02 | Gateway/currency pairs are not enforced. | Probe: Stripe+BDT → `currency=usd, unit_amount=499` (would be $4.99); SSLCommerz+USD → `total_amount=900.0, currency=BDT` (would be ৳900). Correct pairs: Stripe+USD → usd/900; SSLCommerz+BDT → BDT/499. | Wrong currency/amount, reconciliation/refunds, customer confusion. |
| PAY-03 | SSLCommerz amount unit fix is unstaged; HEAD divides by 100. | Working tree `float(amount)`; HEAD `amount / 100.0`; tests mock the gateway and do not assert amount. | HEAD would undercharge BDT by 100x (4.99 instead of 499). |
| PAY-04 | Invoice display divides all amounts by 100; plan id instead of name. | `index.html` invoice renderer. | BDT invoices show ৳4.99 for 499; support/trust issue. |
| PAY-05 | Manual verify creates no subscription/invoice/period/audit/email; no reject endpoint; empty txn/Free/duplicate pending allowed. | `main.py:392-414`, models, routes. | Incomplete revenue/subscription records; admin error; duplicate orders. |
| PAY-06 | No expires_at/failed/canceled handling; sessions stay initiated forever; no scheduled expiry. | Model fields unused; no cron/worker; webhook only marks paid. | Orphan sessions, no cleanup, no dunning. |
| PAY-07 | Subscription is simulated: new 30-day period each payment, gateway_subscription_id stores transaction/session id, no recurring Stripe/SSLCommerz subscription. | `442-479`, `460/471/693/739`. | No auto-renewal/cancellation/renewal webhooks; monthly plan claims are not truly implemented. |
| PAY-08 | Downgrade doesn't cancel gateway, suspend sites, delete files, or notify; past_due/canceled not processed. | `482-504`. | Expired users may remain published; gateway may keep billing/renewing; inconsistent state. |
| PAY-09 | Paddle returns 501; `PAYMENT_MODE` unused; `expires_at`/`processed_at` never written. | `634-639`, config/debug, model fields. | Dead/incomplete feature; misleading debug/config; audit gaps. |
| PAY-10 | Webhook failures return 200 after logging unverified events; no retry/dead-letter/alert; payload PII stored. | `642-743`, `WebhookEvent`. | Gateways may not retry; silent failures; PII retention. |

### 10.5 Reconciliation/operational recommendations

- Add a single amount policy per gateway/currency: store major units for BDT and minor units for USD, or store a canonical minor-unit amount plus currency; never mix in one column without metadata.
- Enforce gateway/currency compatibility server-side and in the UI; return 400 with a clear message for invalid pairs.
- Add a data migration/backfill for `price_usd` (and any legacy amounts), with a dry run and verification query.
- Add a reconciliation job/report: orders/sessions/subscriptions by gateway/status/amount/currency, matching gateway transactions where possible; alert on initiated > 24h/7d, paid without subscription, subscription without payment, mismatches.
- Add webhook retry handling (return 5xx for transient/processing failures), dead-letter/alert, processed_at, and redacted payload storage.
- Add refund/cancel/expire endpoints and state transitions; call gateway APIs where applicable; update subscriptions/invoices.
- Add receipt emails for online and manual payments (after verification), with correct currency formatting and plan names.
- Test with real sandbox accounts for SSLCommerz and Stripe, including success/failure/cancel/duplicate/webhook-out-of-order/recovery, and test the stale-DB migration.

---

## 11. Deployment, connections, and operations

### 11.1 Local run paths

**START_HERE.bat (one-click):** checks Python, creates/activates `.venv`, installs `backend/requirements.txt`, copies `.env.example` to `.env` if missing, opens `http://127.0.0.1:8000/` after 4 s, then `cd backend` and runs `uvicorn app.main:app --host 127.0.0.1 --port 8000`. It prints Home/Control panel/Admin login/Password. It does **not** load `.env`; the app uses defaults (relative SQLite in `backend/`, default JWT/admin unless the process environment already has them). The `.env` is copied but ignored by this path. It uses the backend DB (`backend/oxycarebd.db`) and the project `published_sites` directory.

**VS Code:** `OPEN_IN_VSCODE.bat` opens the folder; F5 uses `launch.json` (uvicorn from `backend`, 127.0.0.1:8000); tasks install/run/test; the testing panel uses pytest. `settings.json` sets `python.terminal.useEnvFile: true`, which may inject `.env` into integrated terminals, and `python.defaultInterpreterPath` to `.venv`. The launch/task configs do not explicitly load `.env`; behavior depends on how VS Code provides it. `settings.json` pytestArgs `backend/tests` plus tasks with cwd `backend`/tests path may need attention depending on the VS Code version.

**Direct:** `cd backend` and `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` (or from the project root, which selects the root DB). `python -m pytest tests/ -q` from `backend` runs 18 tests. No build step. The app writes `published_sites` at project root by default (`PUBLISH_DIR` default `../published_sites` relative to `backend/`), and `_media` inside it.

**Database choice:** Because `DATABASE_URL=sqlite:///./oxycarebd.db` is relative to cwd, the same command from different folders creates/uses different DBs. `START_HERE` uses `backend/`; a root-level run uses the root DB. There is no automatic detection/migration between them.

**Admin:** default `admin@oxycarebd.local` / `admin12345` unless env/bootstrap values differ; the current `.env` uses the default admin password. Change before any shared/use. The panel/admin is at `/app`.

### 11.2 Docker/Compose/Caddy (written, not executed)

`Dockerfile`: Python 3.12-slim, installs `backend/requirements.txt`, copies `backend/app` and `frontend`, exposes 8000, `WORKDIR /app`, `CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]`. It does not copy `.env` (good), tests, or run migrations; no non-root user/healthcheck/read-only caps; no pinned base digest.

`docker-compose.yml`: `db` postgres:16 with `db_data` volume; `app` build `.`, `env_file: .env`, `DATABASE_URL=postgresql+psycopg://oxycarebd:change-me-strong@db:5432/oxycarebd`, `PUBLISH_DIR=/app/published_sites`, `ports 8000:8000`, `restart: unless-stopped`, depends on db (no health condition); `caddy` image, `80/443`, `Caddyfile`, `caddy_data`/`caddy_config` volumes, depends on app. `published_sites` named volume persists generated sites/media. `.env` supplies JWT/SMTP/gateway keys via env_file; the app container gets them. If `.env` is absent, app defaults (including default JWT/admin) and Postgres uses `change-me-strong`.

`Caddyfile`: one site block for `yourdomain.com`, reverse_proxy to `app:8000`, gzip. It does not handle `*.yourdomain.com`, does not configure `/site/*` specially (reverse proxy passes all paths), no header/HSTS/redirect directives, and the domain is a placeholder. Thus the documented subdomain-per-site production model is not deployed; all sites are reachable (if at all) through the apex `/site/<sub>/` path, while the panel advertises `subdomain.domain/`.

Gaps: no migrations on container start (the app's `create_all`/SQLite migration is SQLite-only and not a real migration), no backup/restore, no healthchecks, no resource limits, no logging driver/monitoring, no secrets manager, no read-only root, no graceful shutdown/worker tuning, no CI image scan, no Postgres initialization migration/seed (the app seeds only if tables are empty; a fresh Postgres gets tables/plans/admin via init_db, but existing schema needs migration).

### 11.3 Connection matrix (every connection in the design)

| Connection | From → To | Status here | Notes / what is needed |
|---|---|---|---|
| Browser ↔ FastAPI | HTTP/HTTPS same origin | Works locally (`http://127.0.0.1:8000`) | Panel/landing/API/sites/media; CORS not needed same-origin; HTTPS via Caddy in Docker |
| Browser ↔ published site | `http://host/site/<sub>/` | Works if published | Advertised `http://sub.domain/` and subdomain routing are not configured; use `/site/<sub>/` or implement wildcard |
| Panel ↔ API | `fetch` to same origin | Works | Bearer token; no CORS; cookie/CSRF not used |
| FastAPI ↔ SQLite | SQLAlchemy engine → file | Works by default | cwd-relative `./oxycarebd.db`; `backend/` vs root two DBs; write locking; no FK pragma |
| FastAPI ↔ PostgreSQL | SQLAlchemy → `db:5432` | Configured/Docker, not run | Compose override; no pool/retry/health; no migration tool; default password fallback |
| FastAPI ↔ publish/media FS | Files under `PUBLISH_DIR` | Works | Docker named volume; no backup/quota; media inside publish dir |
| FastAPI ↔ SMTP | smtplib STARTTLS | Not configured (blank host → dev log) | No timeout/retry/queue; PII logs; only expiry warnings |
| FastAPI ↔ SSLCommerz | HTTPS `sandbox.sslcommerz.com` / `securepay...` | Mocked/tested, not live | Gateway process + validator; store keys blank in `.env`; amount unit fix unstaged; currency matrix bug |
| FastAPI ↔ Stripe | HTTPS API + webhook endpoint | Mocked/tested, not live | Secret/webhook secret blank; signature verification; currency hardcoding; no customer/subscription |
| FastAPI ↔ Paddle | HTTPS (stub) | 501 | Keys/config only; not implemented/not offered in UI |
| FastAPI ↔ GitHub | Git remote `oxycarebd22/oxycarebd1` | Configured (remote) | Push not performed; HEAD behind working tree; no CI |
| Domain/DNS ↔ server/Caddy | `yourdomain.com`/wildcard | Placeholder only | Real domain/DNS/SSL not configured; no wildcard/subdomain routing; Caddy placeholder |
| Caddy ↔ app | `:8000` internal | Configured | Reverse proxy; no healthcheck/headers/wildcard; not run |
| Landing ↔ Google Fonts | HTTPS fonts.googleapis.com/gstatic | External dependency | Optional external connection/privacy; no self-hosted fonts |
| Any ↔ analytics/error tracking | — | Not connected | No telemetry/monitoring; landing stats are fake |
| Any ↔ email delivery provider | SMTP only | Not configured | No SES/SendGrid/API; dev console logging |

### 11.4 External HTTP/timeouts and reliability

- SSLCommerz: `httpx.post` with 15 s timeout to the gateway process and validator; no retries; failures propagate/502. Webhook verification uses the same client; no circuit breaker/retry.
- Stripe: SDK calls with default SDK timeouts/retries (the library handles some retries); webhook signature verification; no outbound webhook from this app except gateway→app.
- SMTP: `smtplib.SMTP` with no timeout, STARTTLS, optional login; no retry/queue; blocks the request thread.
- No outbound webhooks from this app (only inbound), no cron/queue, no background worker. Expiry warnings are synchronous admin requests; SMTP delays the admin response.
- No request timeouts/retries for DB (driver defaults), no read replicas, no connection pool tuning.
- External DNS/TLS for the domain is not configured in this workspace; Caddy would obtain certificates for the configured domain if it were real (not tested).

### 11.5 Operations checklist before public launch

1. Choose one deployment (local SQLite single server or Docker/Postgres) and document the exact launch/env mechanism; do not rely on `.env` being loaded implicitly.
2. Set strong secrets (`JWT_SECRET` 32+ bytes, DB password, gateway keys), change the bootstrap admin password, and rotate any that were default/committed/shared.
3. Run migrations/backfills (price_usd, any schema changes) on a copy, verify counts/amounts, then apply; keep a backup.
4. Deploy behind Caddy with a real domain/DNS/HTTPS; implement either wildcard subdomain routing or change all URLs/links to `/site/<sub>/`; set HSTS/headers.
5. Add healthchecks/restart/retry, resource limits, logs/metrics/alerts, backups/restore drill, and a staging environment.
6. Harden Docker (non-root, no default DB password, pinned images, read-only where possible) and test startup order.
7. Test payments in sandbox for both gateways/currencies, duplicates, failures, cancellations, webhooks (out-of-order/duplicate/down), and manual verification; reconcile.
8. Add rate limiting/body limits, email verification/reset, admin 2FA/audit, plan/storage enforcement, and legal/privacy pages.
9. Update docs/landing to reality; remove fake metrics; fix anchors/links; add CI (tests/build/security scan).
10. Monitor errors, disk (published/media), DB growth, webhook failures, and payment reconciliation; define rollback/incident procedures.

---

## 12. Tests

### 12.1 How to run / result

From `backend/` with the project virtualenv:

```powershell
..\.venv\Scripts\python.exe -m pytest tests/ -q
```

Result on 2026-12-15: **18 passed, 31 warnings, 3.23 s**. Warnings are mainly Starlette's `httpx`/TestClient deprecation (it suggests `httpx2`) and PyJWT's `InsecureKeyLengthWarning` for a 27-byte test JWT key. The tests use temp databases/publish dirs per module but share the first-imported app/engine (section 12.4). There is no coverage tooling, no lint/format/test build pipeline, and no CI.

### 12.2 Test inventory (18)

| File | Test | Covers | Gap / note |
|---|---|---|---|
| test_flow.py | test_health_and_debug | `/api/health` DB ok, debug DB/storage connected | Does not assert JWT default/security or debug leakage |
| test_flow.py | test_full_flow_register_create_publish_serve | Register/me, create site, publish, public page contains title | No plan limit, no media, no edit/republish, no unpublish |
| test_flow.py | test_user_cannot_access_admin | User gets 403 admin/employee | Only two routes; no staff/role matrix |
| test_flow.py | test_bootstrap_admin_can_verify_payment | Admin login, list users, Pro plan, manual order pending, verify → user plan | No invoice/subscription/period/audit/email; Free/empty txn not tested |
| test_payments.py | test_plans_include_usd | 3 plans, Free 0/0, Pro 499/900, Business 1499/2500 on a fresh DB | Does not test stale DB with price_usd=0 |
| test_payments.py | test_checkout_requires_login | 401 without token | — |
| test_payments.py | test_checkout_free_plan_rejected | 400 for Free | — |
| test_payments.py | test_checkout_invalid_gateway | 400 for unknown gateway | No currency/gateway matrix test |
| test_payments.py | test_checkout_stripe_configured | Mocked Stripe session, 200 with session_url/id | Mock returns fixed id; no amount/currency assertion; no BDT/invalid pair |
| test_payments.py | test_checkout_sslcommerz_configured | Mocked SSLCommerz SUCCESS, 200 | No amount/currency assertion (would miss /100 bug) |
| test_payments.py | test_stripe_webhook_idempotent | Mocked event: first processes/upgrades, second `already_processed`, plan upgraded | No amount/currency/payment_status checks; no failure/replay beyond same event |
| test_payments.py | test_sslcommerz_webhook_idempotent | Mocked validator VALID: first processes, second `already_processed`, plan upgraded | No amount/status/tran mismatch failure cases |
| test_payments.py | test_invoice_list_after_payment | Mocked checkout+webhook, invoice paid/plan/currency | Only USD; no BDT formatting/invoice plan name |
| test_payments.py | test_expire_check_downgrades | Expired subscription → downgraded to Free | No gateway cancel/site suspension/email/past_due |
| test_step2.py | test_editor_edit_and_republish_live | PUT title/hero/color/template, republished, live page contains changes | Template has no visual effect; no publish/unpublish/file cleanup |
| test_step2.py | test_editor_validation_and_ownership | Other user 404, bad color/template 422 | No plan limits, no reserved subdomain, no hero-clear case |
| test_step2.py | test_media_upload_serve_delete_and_type_check | PNG upload/serve, .exe 422, hero reference, delete/404/reference removed | No magic-byte, size/quota, orphan, concurrency, public enumeration |
| test_step2.py | test_admin_panel_suspend_and_employee_ticket_flow | Admin dashboard, suspend/unsuspend site, employee create/login, user cannot reply, staff reply, close, employee users, employee cannot admin users | No user reply/reopen, no notifications, no audit, no employee payment detail assertion |

### 12.3 What is proven / not proven

Proven: the core register→site→publish→serve flow; user/admin 403s; manual order/verify; plan data on a fresh DB; mocked checkout/webhook idempotency for both gateways; invoice creation for a paid USD session; expiry downgrade; editor republish; validation/ownership; media upload/serve/delete/type rejection; admin suspend/unsuspend; employee/ticket flow.

Not proven: plan/storage enforcement; gateway/currency compatibility; amount units; stale-DB migration/backfill; `.env` loading/default secrets; invoice BDT formatting; unpublish file cleanup/versioning; user ticket replies; auto-renewal/cancellation/refunds; real gateways/SMTP/Postgres/Docker; concurrency/race/duplicate/orphan scenarios; security headers/rate limits/2FA/audit; static site URL/routing in production; performance/scale.

### 12.4 Test isolation weakness

`conftest.py` sets default env, and each test module sets `DATABASE_URL`/`PUBLISH_DIR`/JWT/gateway env **before importing `app.main`**. Python imports the app once; `config` creates the engine/settings at import, and later modules changing `os.environ` do not rebind the already-created engine/SessionLocal. Pytest imports the modules in file order (`test_flow`, `test_payments`, `test_step2`), so after the first import, all modules share the first module's temp database/publish dir. The separate paths in the later modules are therefore largely ignored. The suite still passes because emails/data are mostly unique and assertions are relational, but it is not isolated, may be order-dependent, and can hide cross-test leakage/state. A proper fixture should create a fresh app/engine/database per test/session and use FastAPI `dependency_overrides`/test settings, or run each module in a separate process. Run shuffled/repeated to expose order dependence.

### 12.5 Recommended tests to add

- Plan limits/storage: Free cannot create a 2nd site; media total cap; Pro/Business allowed; clear 402/403.
- Currency/amount matrix: all four pairs with mocked gateway payloads; assert currency/unit_amount/total_amount; invalid pairs 400.
- Stale-DB migration: copy an old DB, run init, assert `price_usd` backfilled and USD checkout works; Postgres-style old schema if feasible.
- Invoice formatting: BDT 499 → ৳499, USD 900 → $9.00; plan name included.
- Unpublish/versioning: file removed or versioned; old URL 404; republish works; suspend behavior.
- User ticket reply/reopen, notifications (mocked email), employee permissions.
- Webhook failure/replay/out-of-order/amount mismatch/missing metadata; retry returns 5xx or queues.
- Manual payment edge cases: empty txn, Free, duplicate pending, reject, amount recheck, invoice/subscription creation.
- `.env`/config: default-secret guard, `load_dotenv` behavior, production refusal; Docker/Compose smoke test (if feasible).
- Auth: expired/revoked token, suspended user with old token, role change takes effect, password reset/2FA if added.
- Static/production routing: `/site/<sub>/` vs subdomain URL, HTTPS/redirect, media serving, cache headers.
- Concurrency/cleanup: duplicate publishes, media delete while publishing, orphan cleanup, DB/file consistency.

---

## 13. Documentation versus reality

| Document / claim | Actual code/runtime | Severity | Action |
|---|---|---|---|
| README: 4 tests passed, then 8 passed total | 18 passed | Low (outdated) | Update counts and test inventory |
| README Step 2 lists manual + online payments | Online code exists, but currency/amount bugs, no backfill/renewals/receipts; real gateways not tested | High (overstates readiness) | Describe as experimental/mocked; fix PAY-01..PAY-10 |
| README next steps: custom domain/DNS checker, SEO fields, contact-form inbox | Not implemented; landing claims them | High (product gap) | Move to roadmap or implement |
| BLUEPRINT: "12/12 tests pass" and Step 3 landing/SEO/contact/custom domain complete | 18 tests; landing exists (working tree) but SEO/contact/custom domain are not; Step 3 not complete | High | Correct status/claims; define real Step 3 |
| CONNECTION_GUIDE: 4 tests passing; Docker untested | 18 tests; Docker still untested | Low/Medium | Update test count; keep Docker as untested/needs test |
| ROADMAP: "no source code found (only planning documents)" | Full source exists | Low (stale history) | Update/history note |
| ROADMAP permission matrix: employees cannot see payments | Employee dashboard returns pending payment count; admin payments endpoint is admin-only | Low/Medium | Remove count or update matrix |
| Landing: 500+ sites, 50+ users, 99.9% uptime, AI/multi-page, 10+ templates, contact/analytics/backups/white-label/team/custom domain | No data/analytics; one layout, 4 template keys, no such features | High (misleading) | Remove/ground claims; implement or move to roadmap |
| Landing: "View All 10+ Templates" / 6 cards | 6 cards; 4 template keys; renderer ignores template | Medium | Show 4 or implement distinct templates |
| Landing: "Get Started Free"/"Use This Template" → `/app#signup` | No `id="signup"` in panel; dead anchor | Medium | Add id/signup section or change links |
| Landing: legal/company links (`#`) | No pages; smooth-scroll makes them no-ops | Medium | Add pages or remove links |
| Landing copyright "© 2025" | Project/report 2026 | Low | Update year |
| SIMPLE_STEPS references `D:\Projects\oxycarebd` and an external zip | Current folder is `...\New folder\oxycarebd`; no zip in repo | Medium | Update paths/links or remove |
| VSCODE_SETUP references downloaded zip attachments | No zip in repo | Low/Medium | Update to current folder/commands |
| START_HERE opens `/app`; working tree opens `/` | Working tree improved; HEAD still `/app` | Low | Commit the change |
| `.env.example` HEAD uses `SSLCOMMERCE_*`; working tree uses `SSLCOMMERZ_*` | Code reads `SSLCOMMERZ_*`; HEAD example would not configure SSLCommerz | High if deployed from HEAD | Commit the rename/example updates |
| `.env.example`/code default admin `admin12345`, placeholder JWT | Current `.env` uses default admin and a custom 33-char JWT, but app doesn't load it in direct runs | Critical | Change secrets; load/require config; document |
| Blueprint/roadmap claim daily backups, rollbacks, white-label, team/client management, auto SSL | Not implemented | High (marketing/scope) | Remove claims or implement; update roadmap |
| README "Next steps" and blueprint Step 4/5 mention custom domain/SEO/contact/Docker wildcard | Not implemented; Caddy has no wildcard | High | Update docs/roadmap; implement or defer |

---

## 14. Consolidated prioritized fix list

### 14.1 P0 — fix before any real/ shared use

1. **SEC-01 / PAY-03:** Load/require configuration explicitly; stop relying on `.env` being implicit. Set a unique 32+ byte JWT secret, change the bootstrap admin password, and refuse to start with default secrets in production. Commit the SSLCommerz amount-unit fix (working tree only).
2. **SEC-02 / PAY-01:** Add a real migration/backfill for `price_usd` (and any other schema drift), verify plan values (900/2500 cents), and test against an old DB. Archive/delete the stale root DB or standardize on `backend/oxycarebd.db`.
3. **SEC-03 / PAY-02:** Enforce SSLCommerz↔BDT and Stripe↔USD (or implement proper BDT Stripe), normalize amounts/units, and remove invalid gateway/currency combinations from the UI. Add regression tests with mocked gateway payloads.

### 14.2 P1 — high-impact before public launch

4. **SEC-04:** Enforce `max_sites` and per-plan storage on site create/publish and media upload; return clear 402/403 errors; add tests. Decide whether beta is intentionally unlimited.
5. **SEC-05 / PAY-04:** Fix invoice formatting by currency (BDT major, USD cents), include plan names, and add a UI/API test.
6. **SEC-06:** Add login/register rate limiting/lockout, email verification, password reset, admin 2FA, and an audit log. Start with the highest-risk controls (login limit, admin 2FA, verification/reset).
7. **SEC-07 / SEC-11:** Address token storage/revocation/headers/CORS/body limits. If keeping bearer tokens, add CSP/security headers, short-lived tokens/refresh or revocation, and document the XSS risk; if moving to cookies, implement CSRF properly.
8. **SEC-08 / SEC-09:** Protect private media (auth/signed URLs or per-site tokens), minimize list fields, restrict/limit the debug endpoint, redact webhook payloads/logs, validate uploads by magic bytes/MIME, stream/limit uploads, and enforce quotas.
9. **SEC-10:** Harden Docker/Compose: non-root, healthchecks, Postgres healthcheck/retry, required secrets (no default password), real Caddy domain/wildcard/HTTPS/headers, resource limits, backups/restore, and a migration step. Test the full startup.
10. **SEC-12 / PAY-06 / PAY-08:** Fix unpublish/suspend file handling (delete/version), add versioning/rollback or explicitly document overwrite-only, make file/DB writes consistent, clean up orphans, and implement expiry warning scheduling/dedup and downgrade side effects (gateway cancel/site policy/email).
11. **SEC-13 / PAY-05:** Fix manual-order validation (non-empty txn, plan/Free policy, duplicates, amount recheck), add reject, and create subscription/invoice/period/audit/email records. Add refund/cancel/expiry transitions and reconciliation.
12. **SEC-14 / SEC-16:** Add user ticket reply/reopen/status, notifications, and align employee dashboard access with the documented policy (or update the policy).
13. **SEC-17:** Fix test isolation (fresh app/DB per test or process), add shuffled/repeat runs, and add the tests listed in section 12.5.
14. **SEC-18:** Update docs/landing to reality: correct test counts, remove fake metrics/claims, fix `#signup`/legal/company links, update SIMPLE_STEPS/VSCODE_SETUP/.env.example, commit all working-tree fixes, and add legal pages.
15. **Deployment:** Implement production subdomain routing/wildcard Caddy or change all links to `/site/<sub>/`; set HTTPS/headers; use one DB path; add CI and a staging smoke test.

### 14.3 P2 — product gaps / cleanup (roadmap, not blockers for the core loop)

16. Implement or explicitly defer: multi-page/section editing, preview/rollback/history, 10+ distinct templates, custom domain/DNS/SSL, SEO meta/sitemap/robots, contact-form inbox/inbox, analytics, site deletion, plan update/delete, coupons/tasks/departments/commissions/reports, white-label/team/client management, auto-renewal/refunds, Paddle, backups/monitoring/legal pages.
17. Code quality: remove unused imports/vars/fields (`StaticFiles`, `SQLEnum`, `InvoiceOut`, `os_writable` naming), add response models/pagination/structured logs/error tracking, fix `.vscode` pytest path inconsistency, add a lock file/CI.
18. Security cleanup: magic-byte upload validation, nosniff/CSP, media enumeration, debug protection, PII retention/redaction, dependency pinning/scanning, secret rotation.
19. Documentation: keep a living README/status/test count and a "what is not implemented" section; avoid marketing claims without data.

### 14.4 Suggested order

1. Freeze/commit the working tree (or decide the deployment source), then protect secrets/defaults and fix the DB backfill/currency units.
2. Add plan/storage enforcement and invoice formatting; add regression tests.
3. Harden auth/abuse/uploads/media/debug; add audit/2FA/verification/reset (phased).
4. Fix deployment/routing/HTTPS/Docker/health/backups; test with Postgres and sandbox payments.
5. Implement product gaps/roadmap items only after the core is correct and documented; update marketing continuously.

---

## 15. What happened: reconstruction narrative

### 15.1 Phase 0 — planning (no code at that time)

The roadmap states that no source code was found and that only planning documents existed. Those documents define a 13-step blueprint, a phased roadmap, a permission matrix, database entities, pricing, costs, and a launch checklist. They are ambitious: multi-page builders, templates, custom domains, SEO/contact forms, analytics, backups, white-label, team/client management, Docker/Caddy, payments, and more. The code that exists implements only the early slice.

### 15.2 Phase 1 — initial commit (foundation)

`1dfada4` (02:58:40 +06:00) added the project skeleton: docs, `.gitignore`, VS Code configs, Docker/Caddy, the FastAPI app (593-line `main.py` at that point), models/security/config/database, requirements, the panel (158-line `index.html`), and two test files with 8 tests total (4 flow + 4 step2). Features: auth/JWT/roles, plans, site create/list/update/publish/unpublish/serve, media upload/serve/delete, manual payment orders/admin verify, tickets/replies/close, admin/employee dashboards and management. Payments were manual only; no online gateway code, no landing page, no Stripe/SSLCommerz/Paddle, no subscriptions/webhooks/invoices/expiry. The panel had manual bKash purchase and tickets.

### 15.3 Phase 2 — second commit (online payments and tests)

`447a0b9` (02:59:21 +06:00, 41 seconds later) added the online-payment layer: config keys for SSLCommerz/Stripe/Paddle, `PaymentSession`/`WebhookEvent`/`Subscription` models (and `plans.price_usd` in the model), Stripe SDK dependency, 10 payment tests, and panel changes for online checkout (gateway/currency selects), invoices, and manual verification. `main.py` grew from 593 to 880 lines in HEAD (455 changed lines), and `index.html` gained checkout/invoice UI. The tests mock both gateways and verify idempotency/expiry, but they do not assert gateway amounts/currencies, stale-DB backfill, plan limits, or the SSLCommerz /100 unit bug. The commit did not include the landing page, the SQLite migration, the root/landing routes, the amount fix, or the `.env.example`/START_HERE edits. After this commit the working tree still differed (and continues to differ).

### 15.4 Phase 3 — working-tree changes (not all committed)

On disk (some staged, some unstaged):

- `frontend/landing.html` (545 lines) added and staged: a marketing page with hardcoded pricing/stats/claims. It is not in HEAD, and the route to serve it is unstaged.
- `main.py` migration (`SQLITE_MIGRATIONS`/`_migrate_sqlite`/call in `init_db`) added and staged: adds `plans.price_usd` on SQLite only, no backfill.
- `main.py` amount fix (`float(amount)` instead of `amount / 100.0`) unstaged: corrects SSLCommerz BDT major units in the working tree; HEAD still divides by 100.
- `main.py` frontend resolver plus `/` and `/landing` routes unstaged: serves landing/index and supports Docker path resolution; HEAD has only `/app`.
- `.env.example` unstaged: renames `SSLCOMMERCE_*` to `SSLCOMMERZ_*`, adds sandbox/Stripe webhook/publishable/Paddle keys.
- `START_HERE.bat` unstaged: opens `/` instead of `/app`, prints Home/Control panel/Admin login.

The practical result: running the files on disk gives a more complete app (landing at `/`, migration, corrected SSLCommerz amount), but the migration still adds zeros and the currency matrix is still wrong. Committing/pushing HEAD or only staged changes would reintroduce the older gaps.

### 15.5 Database history and the two copies

- A root-level run created `oxycarebd.db` with the old schema (7 tables) and the bootstrap admin/plans; it lacks `price_usd` and the online-payment tables.
- A `backend/` run created/updated `backend/oxycarebd.db`; it has the 10-table schema and `price_usd`, but the column was added with default 0 and the existing plans were not backfilled. It still has only the admin/plans.
- Because the SQLite URL is cwd-relative and there is no migration/backfill/reconciliation, the two DBs diverged. The app does not choose or merge them. A user who runs from the root may see the old schema; a user who runs from `backend` sees the new tables but zero USD prices. The root DB is a stale artifact; the backend DB is the current-ish one but still needs a data backfill.
- Both DBs are ignored by Git, so they are local runtime artifacts, not versioned fixtures. There are no seed SQL files or test fixtures beyond pytest temp DBs.

### 15.6 Documentation drift

The planning docs were written before/around the code and were not updated after the payment commit. README still says 4 then 8 tests; the blueprint says 12/12 and claims Step 3 done; the connection guide says 4 tests and Docker untested; the roadmap says no source existed (historically true) and describes features not built. The landing page adds new marketing claims (fake metrics, 10+ templates, AI/multi-page, etc.) that are not implemented. The working-tree docs/scripts fixes (`START_HERE`, `.env.example`) are unstaged, so even the documentation is split between HEAD and disk.

### 15.7 Current state summary

- Code on disk: a functional core with online-payment experiments, a landing page, a SQLite migration (zero backfill), and docs/setup edits; 18 tests pass; several known runtime bugs (default secrets if not loaded, plan limits, currency matrix, stale DB USD, invoice display, etc.).
- Committed HEAD: an earlier snapshot without the landing/root routes/migration/amount fix; deploying it as-is would lose those changes and could fail on old DBs/SSLCommerz amounts.
- Data: only bootstrap admin + plans; no customers/sites/payments/tickets/media; no production traffic or real gateway transactions.
- Delivery: 2 commits, no branches/tags/CI, dirty tree, remote `oxycarebd22/oxycarebd1`, no deployment/secret configuration verified, Docker/Postgres not run.

In short: this is an early, actively edited prototype with a solid core and a large gap between the marketing/docs and the implementation. The next highest-value work is correctness/security/config (sections 14.1-14.2), then deployment/verification, then the roadmap features.

---

## 16. Recommendations and roadmap

### 16.1 Principles

1. **Correctness and trust before features.** Fix secrets, data backfill, currency/amount units, plan enforcement, and invoice accuracy before adding more pages/templates.
2. **Make the docs/landing match the code.** If a feature is not implemented, remove the claim or move it to the roadmap; fabricated metrics are a legal/reputational risk.
3. **Test migrations and money paths.** Old databases, currency units, duplicate/replayed webhooks, and gateway failures are higher-risk than new UI.
4. **One source of truth for configuration/secrets.** Decide how `.env`/env vars are loaded and enforce it; do not have different behavior by launch method.
5. **One deployment model.** Choose SQLite single-server or Docker/Postgres, and implement the routing/URLs that model actually uses.
6. **Least privilege and audit.** Employees should see only what they need; admin actions should be logged; secrets should be rotated.

### 16.2 Immediate (0–1 day, critical)

| Action | Why | Acceptance criteria |
|---|---|---|
| Commit/push a deliberate snapshot; decide whether HEAD or the working tree is the release source | The tree is dirty and HEAD lacks landing/migration/amount fix | A single commit includes landing, routes, migration, amount fix, `.env.example`/START_HERE; `git status` clean (or intentionally documented) |
| Add explicit `.env` loading or remove the assumption; fail fast on default secrets in production | SEC-01: direct runs use default JWT/admin | Fresh direct run with production env refuses default JWT/admin; Docker/local behavior documented and tested; `.env.example` has placeholders, not working defaults |
| Change/bootstrap admin password; rotate any shared/default secret | Default admin/JWT risk | Login with default admin fails after change; secret is 32+ random bytes; no secret in repo |
| Add a real migration/backfill for `price_usd` (900/2500) and any missing columns; test on a copy of the old DB | SEC-02/PAY-01: USD checkout 400 on existing DB | Old DB migrates; plan prices correct; Stripe USD checkout succeeds; root/backend DB reconciled or one removed |
| Enforce gateway/currency compatibility and amount units | SEC-03/PAY-02: wrong currency/amount | Four pairs produce correct payloads (or invalid pairs 400); UI disables invalid pairs; tests assert payload |
| Commit the SSLCommerz amount fix and fix invoice formatting | PAY-03/PAY-04: /100 and BDT display | HEAD sends major BDT; invoice shows ৳499 for 499 and $9.00 for 900; tests |
| Standardize DB path; archive/delete the stale root DB or document when to use each | Two divergent DBs/cwd-relative URL | One documented path; no accidental old DB; migration/backup documented |
| Add the missing regression tests (plan limits, currency matrix, stale DB, invoice BDT, unpublish/versioning, user replies, webhooks) | Current suite misses the highest-risk bugs | New tests fail before the fix and pass after; CI runs them |

### 16.3 Short term (1–2 weeks, high impact)

- **Plan/storage enforcement:** check `max_sites` on create/publish and total storage on upload; return 402/403 with actionable messages; add admin plan-limit display; decide beta policy.
- **Security basics:** login/register rate limiting/lockout, email verification, password reset, admin 2FA, audit log for admin actions, secure token handling/revocation, CSP/security headers, upload magic-byte/MIME/stream limits, private media/signed URLs or per-site tokens, debug protection, PII redaction/retention.
- **Deployment/routing:** pick SQLite or Postgres; add Alembic migrations; make the app fail clearly without config; deploy behind Caddy with a real domain/HTTPS; implement wildcard subdomain routing or change all links to `/site/<sub>/`; add healthchecks, non-root, resource limits, backups/restore, monitoring/alerting; test startup order and a full restore.
- **Payments:** sandbox test both gateways/currencies; add failed/canceled/expired handling, webhook retry/dead-letter/processed_at, reconciliation report, refund/cancel/expiry transitions, receipts for manual/online, and gateway cancellation on downgrade. Remove or implement Paddle.
- **Test reliability:** fresh app/DB per test or process, `dependency_overrides`, shuffled/repeated runs, coverage target for money/auth/payments, CI (test/build/security).
- **Docs/product:** update README/blueprint/roadmap/connection guide/landing; remove fake claims; fix `#signup`/legal/company links; update SIMPLE_STEPS/VSCODE_SETUP; add legal pages; correct the `.env.example`/START_HERE commits.

### 16.4 Medium term (1–2 months, product/roadmap)

- **Builder:** multi-page/section model, preview, publish history/rollback, distinct templates (or remove the 10+ claim), custom domain/DNS/SSL, SEO meta/sitemap/robots, contact forms/inbox, analytics (privacy-respecting), media quotas/antivirus, site deletion/retention.
- **Accounts/ops:** email verification/reset completion, 2FA for users/admins as appropriate, audit log/UI, role/permission refinement, employee assignment/permissions, reports/export, coupons, tasks/departments/commissions if needed, notifications/email for tickets/payments.
- **Billing:** real recurring subscriptions (Stripe/SSLCommerz/Paddle as appropriate), renewal/dunning/cancellation/refunds, proration/tax, invoicing/receipts, reconciliation/alerts, plan upgrade/downgrade/proration.
- **Platform:** backups/restore drills, staging/production separation, CI/CD, dependency pinning/scanning, observability (logs/metrics/traces/error tracking), rate limits/body limits at proxy, secret manager, disaster recovery.
- **Marketing/trust:** only publish metrics you can measure; add terms/privacy/refund/cookie pages; ensure SSL/HTTPS; consider a status page/support process.

### 16.5 Long term

- Scale horizontally only when the database/storage/queue design supports it (Postgres, object storage, background workers, CDN, cache).
- Advanced builder features (blocks, AI suggestions, custom domains, multi-tenancy/agency/white-label) after the core is stable and monetization/usage data justifies them.
- Consider a real template system, asset pipeline, and internationalization/Bangla/RTL hardening if targeting broader audiences.
- Maintain a public roadmap/status/security policy and a rollback/incident plan.

### 16.6 Release acceptance criteria (suggested)

- `pytest` green with isolated tests; new money/auth/security tests pass; CI runs them.
- Fresh install and existing-DB migration both work; plan prices/backfills verified; one documented DB path.
- All four gateway/currency pairs (or allowed subset) produce correct gateway payloads; sandbox success/failure/duplicate/replay tests pass; manual verification creates the expected records/receipts.
- Plan/storage limits enforced; invoice amounts/names correct; unpublish/versioning behavior defined and tested.
- Secrets are strong/explicit; default credentials/secrets fail in production; admin 2FA/audit/verification/reset in place (phased acceptable with documented risk).
- Deployment: real domain/HTTPS, healthchecks, non-root, backups/restore drill, monitoring/alerting, CORS/headers/body limits, no default DB password.
- Docs/landing match reality; no fake metrics; legal pages/anchors fixed; runbook/rollback documented.

### 16.7 Concrete change checklist by area (without implementing here)

- **config/startup:** add dotenv loading or require env; add production default-secret guard; centralize migration/backfill; single DB path; log startup configuration (no secrets).
- **models/migrations:** add Alembic initial migration, `price_usd` backfill, indexes/constraints as needed; consider a canonical amount/currency model; remove unused fields or use them.
- **payments:** add compatibility validation, unit normalization, gateway-specific amount logic, webhook retry/dead-letter/processed_at, reconciliation, refunds/cancels, receipts; update tests with payload assertions.
- **sites/media:** enforce plan limits/storage, atomic file/DB handling, versioning/rollback or cleanup, upload validation/quota, private media options.
- **auth/security:** rate limiting, verification/reset/2FA, audit, token revocation/short-lived refresh, headers/CORS/body limits, dependency pinning.
- **frontend:** fix invoice formatting/plan names, `#signup`, plan-limit messaging, production URLs/routing, loading/empty/error states, accessibility, remove fake claims/placeholder links, update docs.
- **ops:** Docker non-root/healthchecks/secrets/migrations/backups/monitoring; Caddy real domain/wildcard/HTTPS/headers; CI; staging; runbooks.

### 16.8 Risk of doing nothing

Continuing with the current tree risks charging customers in the wrong currency/amount, blocking USD payments on upgraded databases, letting free users consume unlimited resources, exposing default credentials when run directly, showing incorrect invoices, leaving stale files, and making marketing claims the product cannot support. The core demo may still work on a fresh SQLite DB with correct seeds and mocked gateways, but that is not a safe basis for real users or payments.

---

## 17. Appendices

### Appendix A — Database evidence and reproduction

**Counts (both databases):** users 1, plans 3, sites 0, payment_orders 0, payment_sessions 0, subscriptions 0, webhook_events 0, tickets 0, ticket_replies 0, media 0 (backend DB has the extra three tables; root DB lacks them).

**Plans (backend DB):**

| id | name | price_bdt | price_usd | max_sites | storage_mb | custom_domain |
|---:|---|---:|---:|---:|---:|---|
| 1 | Free | 0 | 0 | 1 | 100 | no |
| 2 | Pro | 499 | 0 | 5 | 5120 | yes |
| 3 | Business | 1499 | 0 | 25 | 25600 | yes |

**Admin row (redacted):** id 1, name `Super Admin`, email `admin@oxycarebd.local`, role `super_admin`, status `active`, plan_id 1, created 2026-12-14 20:19:53/54 (root/backend); `hashed_password` present (PBKDF2, redacted). The root and backend admin hashes differ (different salts); both correspond to the default admin password in this environment, but hashes are not reproduced.

**Reproduction commands (PowerShell, from the project root):**

```powershell
# Tests
cd backend
..\.venv\Scripts\python.exe -m pytest tests/ -q

# Inspect a SQLite DB (tables/counts/schema)
python -c "import sqlite3; p=r'backend\oxycarebd.db'; c=sqlite3.connect(p); print([r[0] for r in c.execute(\"select name from sqlite_master where type='table'\")]); print(c.execute('select id,name,price_bdt,price_usd,max_sites,storage_mb,custom_domain from plans').fetchall()); print(c.execute('select id,name,email,role,status,plan_id from users').fetchall())"

# Git state
git status
git log --oneline --decorate -5
git diff --stat
git diff --cached --stat

# Run the server (backend DB, local HTTP)
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The runtime probes in this report used temporary databases and mocked gateway clients; they are not part of the repo. Key results: `JWT_IS_DEFAULT True` with no explicit JWT env and `.env` not loaded; Free creates two sites (200/200); unpublish leaves the file while `/site/<sub>/` returns 404; stale DB plans are `499/0` and USD checkout returns 400; Stripe+BDT sends `usd/499`, SSLCommerz+USD sends `BDT/900`, while Stripe+USD sends `usd/900` and SSLCommerz+BDT sends `BDT/499`.

### Appendix B — Environment variable reference

No secret values are included. "Status" reflects `.env`/`.env.example` presence and whether the value is a default or empty; `SET` means non-empty, `DEFAULT` means equal to the code default, `EMPTY` means blank.

| Variable | Purpose | Status here | Notes |
|---|---|---|---|
| `JWT_SECRET` | HS256 signing key | SET (custom, 33 chars) | Must be 32+ random bytes/characters; not loaded by app code directly; rotate/keep secret |
| `BASE_DOMAIN` | Public host/port used in URLs/debug | DEFAULT `localhost:8000` | Set to the real domain in production; affects `site_out`/email links (http) |
| `APP_ENV` | Environment label | DEFAULT `development` | Not used for security decisions/guards |
| `DATABASE_URL` | SQLAlchemy DB URL | DEFAULT `sqlite:///./oxycarebd.db` | cwd-relative; set absolute/Postgres in Docker/prod |
| `BOOTSTRAP_ADMIN_EMAIL` | Initial admin email | DEFAULT `admin@oxycarebd.local` | Change |
| `BOOTSTRAP_ADMIN_PASSWORD` | Initial admin password | DEFAULT `admin12345` | Change; not loaded by direct runs |
| `BOOTSTRAP_ADMIN_NAME` | Initial admin name | DEFAULT `Super Admin` | Optional |
| `PUBLISH_DIR` | Generated site root | DEFAULT `../published_sites` | Docker `/app/published_sites`; ensure persistence/backup |
| `SMTP_HOST/PORT/USER/PASS/FROM` | Email | HOST/USER/PASS EMPTY; PORT/FORM SET | Blank = dev console logging; no timeout/retry |
| `PAYMENT_MODE` | Declared mode | DEFAULT `manual` | Read/report only; not used to select manual/online |
| `SSLCOMMERZ_STORE_ID/PASSWORD` | Gateway credentials | EMPTY | Needed for live/sandbox SSLCommerz; HEAD example typo |
| `SSLCOMMERZ_SANDBOX` | Sandbox flag | DEFAULT `true` | Switch carefully for live |
| `STRIPE_SECRET_KEY/WEBHOOK_SECRET/PUBLISHABLE_KEY` | Stripe credentials | EMPTY | Secret/webhook needed for checkout/webhook; publishable unused |
| `PADDLE_VENDOR_ID/API_KEY/WEBHOOK_SECRET/SANDBOX` | Paddle credentials | IDs/API/WEBHOOK EMPTY; SANDBOX `true` | Paddle stub returns 501 |
| `POSTGRES_PASSWORD` (compose) | Postgres password | Not in `.env.example`; compose fallback `change-me-strong` | Set a strong unique secret; no fallback in production |
| `DATABASE_URL` compose override | App DB | `postgresql+psycopg://...@db:5432/oxycarebd` | Overrides env_file value in compose |

### Appendix C — Glossary

- **JWT:** signed token with claims; here HS256, 7-day expiry, bearer in `Authorization`.
- **PBKDF2:** slow password hashing function; here SHA-256 with 200k iterations and a salt.
- **Bearer token:** token sent in the `Authorization` header; whoever has it can act until expiry.
- **Webhook:** HTTP callback from a payment gateway to your server after an event (e.g., payment succeeded).
- **Idempotency:** processing the same event/action once; duplicate webhooks should not double-charge/upgrade.
- **Sandbox:** gateway test mode with fake/test credentials.
- **Major/minor units:** BDT 499 is 499 taka (major); USD 900 is 900 cents/$9.00 (minor). Mixing them causes 100x errors.
- **ORM:** SQLAlchemy maps Python classes/tables to SQL rows.
- **Migration:** versioned schema/data change; `create_all` only creates missing tables, it does not alter existing ones.
- **SQLite:** file-based database; simple, single-server, limited concurrency.
- **PostgreSQL:** client/server database; used by Docker compose; better concurrency/features.
- **Publish directory:** filesystem folder containing generated `index.html` per subdomain and `_media`.
- **Subdomain:** the first label (e.g., `myshop`) in `myshop.oxycarebd.com`; the current app serves sites by path `/site/myshop/`.
- **Draft/published/suspended:** site states; only published is publicly served.
- **Session (payment):** a gateway checkout attempt; `initiated` → `paid`.
- **Subscription (simulated):** a per-user row with a 30-day period; not a real recurring gateway subscription.
- **Idempotency key:** a unique key (Stripe event id, SSLCommerz val_id/tran_id) to deduplicate webhooks.
- **Sandbox/production environment:** test vs live gateway credentials/URLs.

### Appendix D — Evidence index / limitations

**Files read:** all non-venv project files listed in section 3.3, plus `.env` keys (values masked) and `.pytest_cache` node IDs. **Commands run:** full pytest (18 passed, 31 warnings), SQLite introspection of both DBs, git log/diffs/status/file lists, and runtime probes for config/defaults, Free site creation, unpublish file/URL, stale-DB USD checkout, and the four gateway/currency combinations with mocked gateways. **Not run:** Docker/Compose, PostgreSQL, live SSLCommerz/Stripe/Paddle/SMTP, real DNS/HTTPS, load/concurrency tests, security scanning, browser E2E beyond the API/probes. **Secrets:** `.env` values were not printed; password hashes/keys are redacted. The report is a point-in-time analysis (2026-12-15) of this working tree/HEAD; changes after that are not reflected.

### Appendix E — Document control

- **Version:** 1.0 (complete analysis)
- **Date:** 2026-12-15
- **Scope:** working tree and HEAD of `main` at `447a0b9`, both SQLite DBs, docs, frontend/backend/tests, Docker/Caddy config.
- **Method:** file review, schema/data introspection, test execution, runtime probes, Git history/diff.
- **Key references:** `backend/app/main.py`, `models.py`, `security.py`, `config.py`, `database.py`, `frontend/index.html`, `frontend/landing.html`, `backend/tests/*`, `docker-compose.yml`, `Dockerfile`, `Caddyfile`, docs, `.env.example`.
- **Suggested next step:** apply section 14.1/14.2 first, then commit a deliberate snapshot and run the acceptance criteria in 16.6.

---

*End of report.*
