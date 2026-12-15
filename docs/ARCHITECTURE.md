# Architecture (Upgrade V2)

## Module map

```
backend/app/
  main.py            app factory (<150 lines): create_app(Settings), middleware, lifespan
  config.py          Settings dataclass + legacy module constants (no import-time side effects)
  database.py        Base, engine/session factories (per-app isolation)
  deps.py            get_db / get_current_user / require_role / fresh-auth (app.state-bound)
  errors.py          error envelope + codes; security_headers.py  CSP/headers/body limit
  models.py          SQLAlchemy models (25 tables)
  migrate.py         Alembic runner (+ SQLite backup); alembic/ revisions 0001..0003
  money.py           Money(amount_minor, currency) canonical money
  security.py        password hashing (pbkdf2_sha256$600k, legacy verify+rehash), JWT
  pagination.py      Section-6 pagination envelope helper
  render.py          customer-site renderer (escaped, 4 templates, bn-mix/en)
  i18n.py/translate.py  language negotiation + translation cache/provider
  routers/           auth, sites, media, billing, tickets, inbox, admin, public, pages
  services/          publish (atomic), billing (gateways), email, site_logic, out (presenters),
                     plans (limits), security_ops (sessions/tokens/TOTP/rate-limit/audit),
                     invoices, notify, analytics (buffered, D7), jobs (scheduler), dashboard, bootstrap
frontend/
  landing.html + pages/*.html     public pages (Banglish bn-mix default, ?lang=en)
  index.html                      panel shell (sidebar/topbar/auth screen)
  assets/js/panel/                ES modules: app, router (+routes.json), store, api,
                                  components, charts, views/* (lazy per route)
  assets/js/{i18n,ui,landing,contact}.js   classic scripts (shared with public pages)
scripts/           check_banglish, check_links (routes.json-aware), check_contrast,
                   export_routes, gen_api_docs, seed_demo, load_smoke, dev.ps1
```

## Request flow

```mermaid
flowchart TD
  Browser -->|HTTPS| MW[Subdomain rewrite - flag] --> Sec[Security headers/CSP/body limit]
  Sec --> RID[Request-id + settings sync]
  RID --> Router{FastAPI routers}
  Router --> Deps[deps: db from app.state, JWT auth, role/fresh-auth]
  Deps --> Svc[services]
  Svc --> DB[(SQLAlchemy / Alembic)]
  Svc --> Pub[published_sites/ atomic writes]
  Svc --> Med[media store: re-encoded + thumbnails]
  Scheduler[asyncio jobs + DB locks] --> Svc
  AnalyticsBuffer[30s flush] --> DB
```

## Key decisions

See `docs/DECISIONS.md` (D1–D11 in the Upgrade V2 prompt §4) and
`docs/API_CHANGELOG.md` for every intentional API change. Highlights:
app factory with per-app engine (test isolation), Alembic baseline that
is idempotent for legacy databases, rotating refresh sessions (D4),
canonical `amount_minor` money (D5), hand-written SVG charts (D6),
cookie-less analytics (D7), drafts vs live publish (D8).

## Data model (tables)

Core: plans, users, sites, media, payment_orders, payment_sessions,
webhook_events, subscriptions, translations, contact_messages,
tickets, ticket_replies.
Wave 2: refresh_sessions, auth_tokens, audit_logs, security_events.
Wave 3: invoices, notifications, site_stats_daily, visitor_hashes,
site_versions, job_runs, job_locks, activity_events, announcements,
canned_replies.
