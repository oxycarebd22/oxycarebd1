# OxyCare BD — Master Project Report

**Assessment date:** 2026-12-16  
**Baseline repository snapshot assessed:** `main` at `9f78c43` (`docs: update GITHUB_PAGES.md with project path and static preview details`); follow-up fixes and validation are recorded below.
**Scope:** Current source, manifests, migrations, deployment files, selected architecture/status documentation, local database schema metadata, and local lint/test/Pages/PostgreSQL checks.
**Purpose:** Explain what the project is, how its parts connect, what is implemented, what is proven, and what remains uncertain or incomplete.

> This report describes the repository, not a production deployment. The local `.env` was deliberately not read, database row contents were not inspected, and no credentials or real user data are included. A file or feature existing in source does not prove that a live provider, production domain, or production instance is configured.

## 1. Executive summary

OxyCare BD is a multi-user website-publishing SaaS. Customers register, create one or more small business websites in a browser dashboard, edit content, and publish generated HTML pages. The platform also contains subscription billing, shop/catalog/order features, support, media, analytics, custom-domain, and administration capabilities.

The application is a **Python 3.12-targeted FastAPI monolith** with SQLAlchemy and Alembic. Its frontend is locally served HTML/CSS and browser-native JavaScript modules; there is no frontend framework or package-manager build in the project manifests. SQLite is the local default, while the deployment template uses PostgreSQL behind FastAPI and Caddy. Published sites and uploaded media are files on disk, coordinated with database rows.

The project is substantial and has working implementations for many end-user flows. Follow-up fixes and checks made after the initial repository snapshot are included below; this assessment still does **not** support calling it production-ready:

* The source migration head is `0015_ticket_assignee_fk`; the local SQLite database remains at `0014_yearly_billing_site_logo` and contains 39 application tables plus Alembic's version table. The local database was not changed.
* Ruff passes for `backend` and `scripts`.
* After correcting the reported Banglish copy and adding the missing ticket-assignee migration, all **169 backend tests pass** and the Banglish gate passes.
* A temporary PostgreSQL 16 instance passed app health, registration/email verification, site creation/publish/serve, ownership joins, all 39 tables and 50 foreign keys. The new FK migration was also upgraded/downgraded against a row with data, verifying that the existing ticket row and assignee survive.
* The production image now pins Python 3.12 to match CI, includes a database-aware Docker health check, and prepares writable publish storage for a non-root app user. The built image was run against a disposable PostgreSQL 16 container; health, admin login, site create/publish/serve, named-volume writes, and every model foreign key passed.
* The full backend suite also passed inside that Python 3.12 image: 168 passed, 1 browser-dependent test skipped, and 1 Starlette/httpx deprecation warning.
* `docker compose config` validates with the required database password supplied. The full Compose/Caddy stack was not started because a real domain and TLS configuration are not available.
* The Pages builder passed (99 files, 383 local links, zero dead links); representative live Pages routes returned HTTP 200.
* GitHub Pages is a **static preview only**; it cannot run the FastAPI API, database, authentication, payment, or publishing functions.
* The full Docker Compose stack, production DNS/TLS, SMTP delivery, and actual payment-provider transactions were not exercised in this assessment.
* Several existing reports are snapshots from earlier feature/schema states and should not be treated as the current source of truth.

### At-a-glance status

| Area | Assessed status |
|---|---|
| Product concept | Multi-tenant site creator/publisher with account, commerce, and support workflows |
| Backend | FastAPI, synchronous SQLAlchemy sessions, layered routers/services |
| Frontend | Static HTML/CSS, native ES modules, hash-routed control panel |
| Database | SQLite local file at migration 0014; source migration head 0015; PostgreSQL 16 schema and core API flow verified in an isolated temporary database |
| Docker image | Built on Python 3.12; healthcheck and PostgreSQL-backed site publishing verified with a disposable named volume |
| Compose configuration | Validates; full Caddy/VPS deployment not run |
| Published output | Generated HTML/SEO files under `PUBLISH_DIR`; served by the application |
| Tests | Workstation: 169 passed; Python 3.12 image: 168 passed, 1 browser-dependent test skipped |
| Lint | Ruff passed |
| Banglish quality gate | Passed |
| Static Pages build | Passed: 99 files, 383 local links, zero dead links |
| Production readiness | Not demonstrated; real deployment/provider gates remain |
| Static public preview | Built/deployed through a GitHub Pages workflow; backend functionality intentionally unavailable there |

## 2. Product purpose and user journeys

### 2.1 Main customer journey

1. A visitor opens the public OxyCare landing pages and chooses registration or login.
2. The user registers, verifies an email when email delivery is configured, and authenticates.
3. The user creates a site, selecting a subdomain and a starter template/preset.
4. The dashboard edits the site's draft, content sections, theme, pages, media, products, blog posts, leads, and team access.
5. Preview renders a draft; it does not make that draft public.
6. Publish validates and renders the current site into files in the publish directory.
7. Visitors request the published site through `/site/{subdomain}` or a configured subdomain/custom domain route.
8. Owners manage customer leads, orders, analytics, billing, and support from the dashboard.

### 2.2 Platform roles

The code recognizes `user`, `employee`, `content_editor`, `regional_manager`, `admin`, and `super_admin` in some permission/UI logic. Role checks are enforced at API endpoints with FastAPI dependencies; the frontend route list also hides or redirects dashboard views by role. Per-site memberships are a separate role layer for invited site collaborators. The exact permissions are endpoint-specific, so the dashboard's visible menu is not the security boundary—the backend checks are.

### 2.3 Pricing defaults in bootstrap code

The bootstrap seed creates:

| Plan | Monthly BDT | Monthly USD (stored as cents) | Site limit | Storage | Custom domain |
|---|---:|---:|---:|---:|---|
| Free | ৳0 | $0.00 | 1 | 100 MB | No |
| Pro | ৳499 | $9.00 | 5 | 5,120 MB | Yes |
| Business | ৳1,499 | $25.00 | 25 | 25,600 MB | Yes |

Current billing code supports monthly and yearly periods; yearly is calculated as ten monthly charges for a 365-day entitlement. These are seed defaults, not independently verified current production plan rows.

## 3. System architecture and control flow

### 3.1 Runtime request flow

```mermaid
flowchart TD
    Visitor[Browser: public site or dashboard] -->|same-origin HTTP / HTTPS| Edge{Deployment edge}
    Edge -->|local: direct| ASGI
    Edge -->|Docker: Caddy reverse proxy + TLS| ASGI[Uvicorn / Gunicorn ASGI process]
    ASGI --> Middleware[Request ID, security headers, body-size limit, host routing]
    Middleware --> Routes[FastAPI routers]
    Routes --> Deps[Request dependencies: settings, DB session, authentication, role/scope]
    Deps --> Services[Application services]
    Services --> ORM[SQLAlchemy ORM]
    ORM --> DB[(SQLite local or PostgreSQL deployment)]
    Services --> Publish[Generated site HTML / sitemap / robots files]
    Services --> Media[Media and thumbnail files]
    Publish --> PublicRoute[FastAPI published-site routes]
    Media --> MediaRoute[Public media route]
    PublicRoute --> Visitor
    MediaRoute --> Visitor
    Services --> Providers[Optional SMTP, payment, translation, AI, DNS, outbound webhook providers]
    Scheduler[Optional in-process asyncio scheduler] --> Services
    Analytics[In-memory analytics buffer] --> ORM
```

In the normal server setup, browser requests and API calls are same-origin. FastAPI mounts the frontend assets and serves the public pages, the dashboard shell, generated customer-site files, and media. Caddy is an optional outer reverse proxy in the Docker deployment configuration, not part of local development.

### 3.2 Site-publishing flow

```mermaid
flowchart TD
    A[Owner signs in] --> B[Create site]
    B --> C[(Site row: owner, subdomain, template, status)]
    C --> D[Edit draft / content model / theme]
    D --> E[Preview route renders draft]
    E --> F{Owner publishes?}
    F -->|No| D
    F -->|Yes| G[API authorization + ownership/plan checks]
    G --> H[Publish service resolves media and content]
    H --> I[Render page(s), language variants, blog pages, SEO files]
    I --> J[Write temp files then replace output files]
    J --> K[(PUBLISH_DIR / subdomain)]
    J --> L[Update DB status/version/activity as applicable]
    K --> M[Visitor requests /site/subdomain/...]
    M --> N[Check published status and serve generated file]
    N --> O[Record privacy-preserving analytics in memory]
```

The database stores site ownership, status, drafts, content and versions; the published HTML is a file-based output. This means database backups alone are not sufficient to preserve the published output, and file backups alone do not preserve ownership, drafts, billing, or permissions. `docs/RUNBOOK.md` recommends backing up both the SQLite database and `PUBLISH_DIR`.

### 3.3 Billing/payment flow

```mermaid
flowchart TD
    User[Signed-in user] --> Plan[Select plan and billing period]
    Plan --> Currency{Payment path}
    Currency -->|Manual BDT| Manual[Create manual payment order with txn reference]
    Manual --> Review[Admin verifies or rejects]
    Review -->|Verified| Entitlement[Update plan/subscription and issue invoice]
    Currency -->|SSLCommerz BDT| SSLC[Create gateway checkout session]
    Currency -->|Stripe USD| Stripe[Create Stripe checkout session]
    SSLC --> Return[Provider callback/webhook]
    Stripe --> Return
    Return --> Validate[Validate provider event and idempotency]
    Validate --> Entitlement
    Entitlement --> Limits[Plan limits enforced by services]
    Limits --> Site[Site creation / storage / domain capabilities]
```

Billing has both manual and online code paths. Provider credentials and live merchant behavior were not verified. Paddle is represented in configuration but its checkout service is a `501 Not Implemented` stub.

## 4. Technology stack and dependencies

### 4.1 Languages and frameworks

| Layer | Technology |
|---|---|
| Backend language | Python; Ruff target is Python 3.12 and CI installs Python 3.12 |
| Web/API framework | FastAPI and Starlette |
| ASGI server | Uvicorn locally; Gunicorn with Uvicorn workers in the Docker image |
| Data access | SQLAlchemy ORM, synchronous sessions |
| Schema management | Alembic revisions in `backend/alembic/versions/` |
| API validation | Pydantic |
| Authentication | PyJWT, project password hashing/security helpers |
| Frontend | HTML, CSS, JavaScript ES modules, JSON locale/route definitions |
| Image processing | Pillow |
| QR generation | Segno |
| DNS lookup | dnspython |
| Payment SDK | Stripe Python SDK; SSLCommerz uses HTTP calls |
| Database drivers | SQLite through Python; psycopg 3 for PostgreSQL |
| Container/proxy | Docker, Docker Compose, Caddy |
| Tests/lint | pytest, HTTPX, Ruff |

There is no `package.json` or frontend build tool manifest in the inspected repository. The frontend is served as source assets, with a Python script to build a separate static GitHub Pages preview.

### 4.2 Declared runtime dependency families

[`backend/requirements.txt`](backend/requirements.txt) declares:

* `fastapi>=0.115,<1.0`, `uvicorn[standard]>=0.30,<1.0`
* `sqlalchemy>=2.0,<3.0`, `alembic>=1.13,<2.0`
* `pydantic>=2.7,<3.0`, `PyJWT>=2.8,<3.0`
* `python-multipart`, `python-dotenv`
* `psycopg[binary]>=3.1,<4.0`
* `stripe>=7.0`
* `Pillow>=10,<14`, `segno>=1.6,<2.0`, `dnspython>=2.6,<3.0`
* `pytest>=8.0`, `httpx>=0.27` are also in the backend requirements file.

The root [`requirements.txt`](requirements.txt) includes the backend requirements and adds `gunicorn==21.2.0`. [`requirements.lock.txt`](requirements.lock.txt) is a checked-in snapshot of one local virtual environment, including development packages; it is not the version-range manifest used by Docker/CI. Dependency versions may therefore differ between a fresh install and that snapshot.

### 4.3 Architectural methodology

The implementation follows a **layered modular monolith**:

* [`main.py`](backend/app/main.py) creates the FastAPI app, state, middleware, lifespan startup and router wiring.
* [`routers/`](backend/app/routers/) implements HTTP endpoint contracts and request-level access control.
* [`deps.py`](backend/app/deps.py) supplies request-scoped database sessions, settings, user identity, and role/scope checks.
* [`services/`](backend/app/services/) contains domain operations shared by routes/jobs.
* [`models.py`](backend/app/models.py) defines SQLAlchemy entities and foreign-key relationships.
* [`schemas.py`](backend/app/schemas.py) defines API data shapes; [`render.py`](backend/app/render.py), [`content.py`](backend/app/services/content.py), [`i18n.py`](backend/app/i18n.py), and [`translate.py`](backend/app/translate.py) handle site output and language behavior.
* Alembic migrations evolve the persisted schema; tests use pytest and FastAPI's test client.

This is not a distributed microservice system. The app process, in-process scheduler, analytics buffer, and database are coordinated within one deployed application stack; the database-backed job lock is intended to prevent duplicate work across workers.

## 5. Backend and frontend component map

### 5.1 Backend API modules

[`backend/app/main.py`](backend/app/main.py) wires the following router modules:

| Router | Main responsibilities |
|---|---|
| `public.py` | Health, debug connection booleans, templates, published-site serving, public contact and lead forms |
| `pages.py` | Landing page, dashboard shell, templates and legal/static pages |
| `auth.py` | Registration, login, refresh/logout, email tokens, password changes, MFA and sessions |
| `sites.py` | Site CRUD, draft, content initialization, preview, publish/unpublish, versions, rollback, restore, stats |
| `media.py` | Upload, list, public media serving, metadata update and deletion |
| `billing.py` | Plans, manual payments, gateway checkout/webhooks, invoices, subscription administration |
| `admin.py` | User, plan, payment, analytics, audit, reconciliation, export and system administration |
| `tickets.py` | Support ticket/reply lifecycle, assignments, canned replies |
| `inbox.py` | Notifications, activity feed and announcements |
| `products.py` | Products, variants, collections and public catalog endpoints |
| `shop_orders.py` | Public guest order placement/lookup and merchant order management |
| `site_leads.py` | Site owner lead inbox, status and CSV export |
| `members.py` | Per-site member invitations and membership roles |
| `api_keys.py` | Scoped API keys and outbound webhook endpoint/delivery management |
| `domains.py` | Custom-domain registration, DNS verification and domain availability checks |
| `blog.py` | Site blog post CRUD and public post endpoints |
| `discounts.py` | Discount-code management and public lookup |
| `ai_assist.py` | Optional AI copy/SEO suggestion endpoint |

The complete route list is maintained/generated in `docs/API.md`; inspect the active router modules when an exact endpoint contract is required.

### 5.2 Backend services

Key services in [`backend/app/services/`](backend/app/services/) include:

* `bootstrap.py`: migrate/initialize the database, seed plan/admin defaults, backfill public media IDs and invoices, republish existing published sites.
* `site_logic.py`, `content.py`, `publish.py`: site ownership/limits, content validation/presets, HTML generation and output writes.
* `plans.py`, `billing.py`, `orders.py`, `products.py`, `discounts.py`, `invoices.py`: entitlements, payment amounts, shop inventory/order state, discounts and invoice lifecycle.
* `security_ops.py`, `api_keys.py`: refresh-token/session handling, TOTP/rate limiting/audit operations and scoped key verification.
* `email.py`, `notify.py`: SMTP or development outbox behavior, in-app notifications and activity.
* `analytics.py`, `dashboard.py`: buffered site analytics and dashboard metrics.
* `jobs.py`: expiry, cleanup, warning, webhook bookkeeping and analytics jobs.
* `domains.py`, `webhooks.py`, `ai_assist.py`: DNS verification, signed outbound event delivery and optional provider requests.
* `blog.py`, `members.py`, `site_logic.py`, `out.py`: blog, invitations, shared domain logic and response presenters.

### 5.3 Frontend map

* `frontend/landing.html`, `index.html`, `pages/`, and `templates.html` provide the public-facing pages and dashboard shell.
* `assets/css/` supplies landing, panel, theme and font styles.
* [`assets/i18n/en.json`](frontend/assets/i18n/en.json) and [`bn-mix.json`](frontend/assets/i18n/bn-mix.json) contain the locale dictionaries. Banglish is the intended default; `?lang=en` selects English.
* [`assets/js/panel/api.js`](frontend/assets/js/panel/api.js) is the same-origin API client, attaches the in-memory bearer token, attempts refresh, and translates API errors.
* [`store.js`](frontend/assets/js/panel/store.js) maintains client state/preferences; [`router.js`](frontend/assets/js/panel/router.js) reads [`routes.json`](frontend/assets/js/panel/routes.json) and lazy-loads view modules; [`app.js`](frontend/assets/js/panel/app.js) handles auth and panel startup.
* [`views/`](frontend/assets/js/panel/views/) contains overview, site/editor, products/orders, messages/posts, media, billing, tickets, notifications, settings, developer, security, staff and admin screens.
* `contact.js`, `site-lead.js`, `shop-cart.js`, `gallery-lightbox.js`, `landing.js`, and `i18n.js` support public-page interactions.

## 6. Database and entity relationships

### 6.1 Database engine and migration state

The application defaults to a SQLite file resolved under `backend/`; it can use PostgreSQL with the configured psycopg driver. [`database.py`](backend/app/database.py) constructs one engine/session factory per app instance; request dependencies obtain that factory from `app.state`. Migrations are performed through Alembic and the SQLite migration runner makes a backup before upgrade.

Metadata-only inspection of the local database found:

* `backend/oxycarebd.db`: 544,768 bytes; Alembic revision `0014_yearly_billing_site_logo` at the time inspected. It was intentionally left unchanged; the application migration head is now `0015_ticket_assignee_fk`.
* 40 tables total: 39 application tables and `alembic_version`.
* Root `oxycarebd.db`: zero bytes; it is a separate empty file, not the current default configured database.
* Local backup files exist under `backend/backups/`. Their records were not inspected.

This establishes local schema state only, not whether a production database exists or is healthy.

### 6.2 Complete application table inventory

The 39 SQLAlchemy application tables defined in [`models.py`](backend/app/models.py) are:

`users`, `plans`, `sites`, `products`, `product_variants`, `collections`, `product_collections`, `shop_orders`, `shop_order_items`, `site_members`, `api_keys`, `webhook_endpoints`, `webhook_deliveries`, `custom_domains`, `blog_posts`, `discount_codes`, `payment_orders`, `tickets`, `media`, `ticket_replies`, `payment_sessions`, `webhook_events`, `subscriptions`, `translations`, `contact_messages`, `refresh_sessions`, `auth_tokens`, `audit_logs`, `security_events`, `invoices`, `notifications`, `site_stats_daily`, `visitor_hashes`, `site_versions`, `job_runs`, `job_locks`, `activity_events`, `announcements`, and `canned_replies`.

### 6.3 Foreign-key and relationship map

The arrows below follow the foreign keys in [`backend/app/models.py`](backend/app/models.py) (`many rows -> referenced row`, except the subscription's unique user relationship).

**Accounts, plans and billing**

* `users.plan_id -> plans.id`.
* `subscriptions.user_id -> users.id` (unique: at most one subscription row per user); `subscriptions.plan_id -> plans.id`.
* `payment_orders.user_id -> users.id`; `payment_orders.plan_id -> plans.id`.
* `payment_sessions.user_id -> users.id`; `payment_sessions.plan_id -> plans.id`.
* `invoices.user_id -> users.id`; `invoices.plan_id -> plans.id`. Invoice source type/id is a polymorphic reference, not a database foreign key.

**Sites, publishing and content**

* `sites.owner_id -> users.id`; optional `sites.hero_image_id` and `sites.logo_image_id -> media.id`.
* `custom_domains.site_id -> sites.id`.
* `blog_posts.site_id -> sites.id`; optional `blog_posts.cover_media_id -> media.id`.
* `contact_messages.site_id -> sites.id` is nullable so the same table can store platform contact messages or per-site leads.
* `site_versions.site_id -> sites.id`; optional `site_versions.created_by -> users.id`.
* `site_stats_daily.site_id -> sites.id`; `visitor_hashes.site_id -> sites.id`.

**Shop and orders**

* `products.site_id -> sites.id`; optional `products.image_media_id -> media.id`.
* `product_variants.product_id -> products.id`.
* `collections.site_id -> sites.id`.
* `product_collections.product_id -> products.id`; `product_collections.collection_id -> collections.id` (many-to-many link table, unique pair).
* `shop_orders.site_id -> sites.id`; optional `shop_orders.discount_code_id -> discount_codes.id`.
* `shop_order_items.order_id -> shop_orders.id`; optional `product_id -> products.id` and `variant_id -> product_variants.id`. Snapshot name/price fields preserve the order description independently of future catalog edits.
* `discount_codes.site_id -> sites.id`.

**People, support and access**

* `site_members.site_id -> sites.id`; optional `site_members.user_id -> users.id` and `invited_by -> users.id` (two distinct user references).
* `media.owner_id -> users.id`.
* `tickets.user_id -> users.id`; optional `tickets.assignee_id -> users.id`.
* `ticket_replies.ticket_id -> tickets.id`; `ticket_replies.author_id -> users.id`.
* `refresh_sessions.user_id -> users.id`; `auth_tokens.user_id -> users.id`.
* `api_keys.user_id -> users.id`.
* `audit_logs.actor_id -> users.id` (nullable); `security_events.user_id -> users.id` (nullable).
* `notifications.user_id -> users.id`; `activity_events.user_id -> users.id`.
* `announcements.created_by -> users.id` (nullable).

**Webhooks and independent/supporting records**

* `webhook_endpoints.user_id -> users.id`; `webhook_deliveries.endpoint_id -> webhook_endpoints.id`.
* `webhook_events` stores provider/event identifiers and processing state without a declared foreign key to a payment session.
* `translations` is a cache keyed by unique source hash/language tuple, not a direct site foreign key.
* `job_runs` and `job_locks` are job execution coordination tables without user/site foreign keys.
* `plans` and `canned_replies` are standalone lookup/administration records.

### 6.4 Schema evolution

The current linear migration chain in [`backend/alembic/versions/`](backend/alembic/versions/) is:

`0001_baseline` → `0002_security` → `0003_data` → `0004_shop` → `0005_content` → `0006_shop2` → `0007_orders` → `0008_members` → `0009_api` → `0010_domains` → `0011_blog` → `0012_discounts` → `0013_lead_messages` → `0014_yearly_billing_site_logo` → `0015_ticket_assignee_fk`.

Revision 0015 adds the missing `tickets.assignee_id -> users.id` foreign key that the ORM model declared but the earlier migration omitted. Treat Alembic revisions as the schema change record. Some older docs refer to `backend/app/migrations.py`, only three migrations, or fewer tables; the current implementation is `backend/app/migrate.py` plus the 15 Alembic revisions.

## 7. Connections and integrations

| Connection | Direction and purpose | Current evidence / caveat |
|---|---|---|
| Browser ↔ FastAPI | Same-origin HTML, JS, API, auth and published-site requests | Implemented; local app setup documented |
| FastAPI ↔ SQLite | Local relational persistence | Default configuration; local DB at migration head |
| FastAPI ↔ PostgreSQL | Production relational persistence | Driver and Compose service configured; full Compose stack not run in this assessment |
| FastAPI ↔ publish storage | Write/read generated site HTML, per-language variants, sitemap and robots files | Implemented via `PUBLISH_DIR`; filesystem must persist and be backed up |
| FastAPI ↔ media storage | Upload and serve images/thumbnails | Implemented; Pillow processing and size/ownership checks present |
| FastAPI ↔ SMTP | Verification/reset/notification email | SMTP implementation exists; if unconfigured, development messages are printed/captured rather than delivered |
| FastAPI ↔ SSLCommerz | BDT checkout and webhook path | Code exists; merchant credentials and real transaction not verified |
| FastAPI ↔ Stripe | USD checkout and webhook path | SDK code exists; keys and real webhook not verified |
| FastAPI ↔ Paddle | Optional payment integration | Configuration/model references exist, checkout is explicitly unimplemented (501) |
| FastAPI ↔ DNS TXT | Verify custom-domain ownership | `dnspython` lookup code exists; live DNS/TLS path not tested |
| FastAPI ↔ customer webhook URLs | Signed POSTs for selected site/product/order events | HMAC and delivery records exist; synchronous delivery, 3-second timeout, no retry queue |
| FastAPI ↔ translation HTTP provider | Optional external translation | Provider setting supports `none`, LibreTranslate, DeepL, Google and custom HTTP; default documented as `none` |
| FastAPI ↔ AI completion provider | Optional copy/SEO suggestions | `AI_PROVIDER`, URL, key and model are read by AI service; disabled when provider is unset/none |
| Caddy ↔ FastAPI | Reverse proxy and TLS termination in container deployment | Configuration exists; full stack and live certificate issuance not tested |
| GitHub Actions ↔ GitHub Pages | Build/deploy static preview and scheduled/live route checks | Workflow exists; Pages is not the backend host |

No Redis service/client is present in the inspected source; translations use the SQL `translations` table. No external monitoring/managed queue is configured by the repository.

## 8. Feature implementation and limitations

### 8.1 Implemented in source

* Registration/login, JWT access tokens, refresh sessions, logout/revocation, email verification/reset tokens, password change, TOTP MFA, account lockout/rate limiting, and audit/security records.
* Site creation, ownership checks, plan limits, drafts, previews, content model, pages/sections/themes, presets, publish/unpublish, version rollback, soft-delete/restore.
* Generated multi-page HTML, language variants, blog pages, sitemap and robots files.
* Media library, image validation/processing, thumbnail and alt-text fields.
* Subscription plans, manual payment review, SSLCommerz/Stripe checkout/webhook code, invoices, expiry and warning jobs, yearly billing.
* Product catalogs, variants, collections, guest orders, stock handling, discounts and merchant order views.
* Site leads/contact inbox, site membership invitations, API keys, signed outbound webhooks, custom-domain records/DNS verification.
* Support tickets, replies/internal notes/assignment, announcements, notifications, activity and dashboards/analytics.
* Banglish/English localization and optional translation/AI assistance.

“Implemented in source” means code paths exist. It does not imply each path has been tested against live third-party services or operated under production load.

### 8.2 Explicitly gated or incomplete

* Paddle payment checkout is a stub returning 501.
* SMTP is optional; blank SMTP configuration routes messages to development output rather than a real mailbox.
* Automated translation is disabled by default.
* AI writing assistance is disabled unless its provider is configured; it returns suggestions into the draft and is not full-site autonomous generation.
* Custom-domain and subdomain code requires operator DNS, proxy and TLS configuration; those end-to-end paths are unverified here.
* Outbound webhooks have a synchronous attempt and delivery log but no retry queue.
* `docker-compose.yml` documents a production-like PostgreSQL/Caddy stack but the full stack has not been run end-to-end. PostgreSQL migrations and core app flows were separately tested against a disposable PostgreSQL 16 container.
* Legal pages are drafts that require owner/legal review before launch.
* GitHub Pages is intentionally a frontend-only preview; authentication, writes, contact submission, publishing and payment do not work there.

## 9. Security, operations and reliability notes

### 9.1 Controls visible in source

The code includes security response headers/CSP, a request body limit based on Content-Length, request IDs, JWT-based auth, role checks, scoped API keys, refresh-session records, hashed one-time auth tokens, password hashing helpers, optional/admin MFA policy, rate limiting, append-oriented audit events, upload processing, and HMAC signatures for outgoing webhook payloads.

The local connection diagnostic endpoint reports booleans/connection metadata and is role-restricted. It does not prove production controls are correct. Security behavior should be validated against deployment settings and an independent current review before handling real customer data.

### 9.2 Operational model

* App startup applies production configuration checks, creates required storage folders, migrates schema (depending on settings), seeds plan/bootstrap records, and performs backfills.
* Background jobs run in an in-process asyncio task when `SCHEDULER_ENABLED` is true; production defaults enable it. Job locks and run records are stored in the database.
* Analytics hits are buffered in memory and flushed periodically/on shutdown. A process crash can lose buffered events.
* SQLite migration backups keep a bounded set of copies in a local `backups` folder. This is not offsite backup or a disaster-recovery strategy.
* The Docker image runs as a non-root app user and starts Gunicorn with Uvicorn workers; Compose adds PostgreSQL and Caddy.

## 10. Repository and documentation map

| Path | Purpose |
|---|---|
| `backend/app/` | FastAPI application, models, router modules, domain services, security, rendering, settings |
| `backend/alembic/` | Schema migration environment and 15 revisions |
| `backend/tests/` | API/domain/flow, migration, currency, security, i18n, UI and integration-oriented test modules |
| `frontend/` | Public pages, dashboard shell, locale dictionaries, styles and browser JS |
| `scripts/` | Pages builder, link/contrast/Banglish gates, route/API docs generators, seed and smoke utilities |
| `docs/` | Architecture, API, security, runbook, design, status matrices and historical analyses |
| `.github/workflows/` | CI, static Pages publishing, container and other repository workflows |
| `published_sites/` | Runtime generated customer-site output (ignored except placeholder) |
| `_site/` | Generated static Pages artifact (ignored) |
| `backups/`, `backend/backups/` | Local backup artifacts; not source-controlled runtime records |
| `_archive/` | Retired/archived project material |
| `Dockerfile`, `docker-compose.yml`, `Caddyfile` | Container image and intended proxy/database deployment |

Useful current references: `README.md`, `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/RUNBOOK.md`, `docs/GITHUB_PAGES.md`, `docs/SECURITY.md`, and `docs/implementation/FEATURE_STATUS_MATRIX.md`. These should be reconciled with source where they disagree.

## 11. Validation performed for this report

| Check | Command | Result |
|---|---|---|
| Python lint | `.\.venv\Scripts\python.exe -m ruff check backend scripts` | Passed |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest backend\tests -q` | **Passed:** 169 passed, 1 Starlette/httpx deprecation warning; 179.49 seconds |
| Banglish gate | `.\.venv\Scripts\python.exe scripts\check_banglish.py` | Passed |
| GitHub Pages build | `.\.venv\Scripts\python.exe scripts\build_pages.py` | Passed: 99 files, 383 local links checked, zero dead links |
| Live GitHub Pages routes | HTTP HEAD requests to homepage, panel, templates, JS, CSS | All five returned HTTP 200 |
| PostgreSQL migration + app smoke | Disposable PostgreSQL 16; Alembic, FastAPI test client, SQLAlchemy inspection | Passed: 39 tables, 50 foreign keys, health, register/verify, site create/publish/serve, owner join |
| PostgreSQL FK migration regression | Upgrade/downgrade 0015 with an assigned ticket row | Passed; ticket and assignee data remained after downgrade/re-upgrade |
| Production image runtime | `docker build` + disposable PostgreSQL/app containers and named volume | Passed: Python 3.12, healthy Docker probe, admin login, site create/publish/serve, all 39 tables and modeled foreign keys |
| Production image test suite | `docker run --rm --entrypoint python oxycarebd-preflight:20261216 -m pytest backend/tests -q` | Passed: 168 passed, 1 browser-dependent skip, 1 Starlette/httpx deprecation warning |
| Compose config | `docker compose --env-file .env.example config --quiet` with a temporary required password | Passed; no real `.env` values were used for this validation |
| Local DB schema metadata | Read SQLite table names and Alembic revision only | 39 app tables; local DB remains at revision `0014_yearly_billing_site_logo` |
| Full Docker Compose / production API | Not run | VPS, production secrets, network/domain and provider config remain unverified |

## 12. Documentation drift and facts to keep aligned

Existing documentation contains version drift. Specific examples found during this assessment:

* [`README.md`](README.md) describes 116 tests; the feature status matrix contains both a 116-test statement and a later 146-test summary. The current run passes all 169 collected tests.
* Older architecture/final reports describe 25/26 application tables; current model and local schema metadata show 39 application tables plus Alembic metadata.
* [`README.md`](README.md) lists no yearly billing and no custom domains as limits, while current code includes yearly billing and custom-domain flows (external DNS/TLS still needs real setup).
* Older feature matrices call Blog unimplemented, but current models and blog router/service exist.
* Historical docs refer to an application migration helper at `backend/app/migrations.py`; current runner is `backend/app/migrate.py`, with Alembic revisions 0001–0015.
* [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) contains a partial module/table inventory; treat source and migrations as authoritative for the current state.
* [`docs/GITHUB_PAGES.md`](docs/GITHUB_PAGES.md) explicitly distinguishes the static preview from the full backend. Any public-facing project description should retain that distinction.

These discrepancies are why this report distinguishes source evidence, local validation, and external deployment proof rather than repeating an earlier status document.

## 13. Prioritized next actions

### P0 — Green CI-quality gates (verified locally)

The Banglish copy regressions have been corrected. All 169 backend tests, Ruff, the Banglish gate, and the Pages builder pass locally. CI still needs to run on the next push/PR.

### P1 — Establish operational proof before real users/payments

1. Deploy the full Docker Compose stack against a production PostgreSQL instance and document health check, migration, restart, backup and restore. The PostgreSQL migration and core application path were verified only in a disposable local container, not the Compose stack or production.
2. Provision production-only secrets and domain values securely; verify admin MFA, SMTP, TLS, backups and log/alert behavior without placing secrets in reports or source.
3. Exercise SSLCommerz/Stripe sandbox checkout and webhook verification; document reconciliation and failure handling.
4. Validate DNS-TXT custom-domain ownership, Caddy TLS behavior, and subdomain routing in a controlled environment.
5. Review the legal drafts with the owner/legal counsel and replace placeholder company/support data.
6. Define persistence and recovery for generated pages/media and account for in-memory analytics loss on process failure.

### P2 — Keep project documentation and delivery artifacts coherent

1. Update README, architecture, feature matrix and older reports against the current models/routes/migrations/tests.
2. Label historical reports as historical or archive them so stale counts do not look current.
3. Decide whether the frozen dependency snapshot should be regenerated or whether the project should rely only on compatible ranges.
4. Document the operational limitations of synchronous outbound webhooks and in-process scheduled work.

## 14. Overall assessment

The repository contains a coherent and relatively feature-rich website-publishing platform with clear separation between HTTP routes, services, ORM entities, migrations, and browser UI. The primary product path—create/edit/preview/publish and serve static output—is represented end to end in source. The data model joins identity, sites, content, commerce, billing, support and operational events into a single relational application.

The known localization failures are fixed and the local CI-equivalent checks pass. The complete backend suite passes both on the workstation and inside the Python 3.12 image (the image run skips one browser-dependent test). PostgreSQL schema creation, all modeled foreign keys, core account/site publishing flow, preservation of existing ticket data through the new migration, Docker health, and writable named-volume publishing were verified locally. Compose configuration is valid, but the live Caddy/VPS stack, production secrets, domain/TLS, email and payments are not configured or verified. GitHub Pages is reachable but does not host the API or database. Until those external deployment gates are proven, describe the project as **container-verified locally, but not yet production-deployed or production-verified**.
