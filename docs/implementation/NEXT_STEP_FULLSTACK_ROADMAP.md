# OxyCare BD — Next-Step Full-Stack and UI/UX Roadmap

**Assessment date:** 2026-12-16  
**Repository baseline:** `main`, `069fced`  
**Scope:** Current frontend, API, database relationships, migrations, deployment boundary, and the next implementation sequence.

## 1. Executive conclusion

OxyCare BD is not a blank website or a disconnected UI prototype. It is a substantial FastAPI SaaS application with a browser-native HTML/CSS/JavaScript frontend, SQLAlchemy models, an Alembic migration chain, and code for authentication, site editing/publishing, billing, products/orders, support, media, analytics, teams, domains, and integrations.

The immediate next step is **not to replace the stack or add a new database**. It is to:

1. Make SQLite enforce the foreign keys already declared in the models.
2. Keep the public GitHub Pages preview clearly separate from the real API-backed app.
3. Finish the most important customer journey (sign up → create → edit → preview → publish) with consistent UI feedback and end-to-end tests.
4. Reconcile stale documentation before planning additional schema or product work.
5. Connect live SMTP, payment, domain, and production hosting only when the operator has supplied the required accounts and configuration.

The project already bundles Inter and Noto Sans Bengali locally, has light/dark design tokens, a logo, favicon assets, social metadata, a manifest, localized copy, and a gallery of eight template/preset cards. Do not add a remote font dependency or redraw the current interface from scratch without a specific design finding.

## 2. What was checked

| Area | Evidence from this assessment |
|---|---|
| Current source | FastAPI app factory, 18 wired routers, service modules, frontend ES modules, and SQLAlchemy models |
| Database schema | 39 application models and an Alembic chain through `0015_ticket_assignee_fk`, according to the current project report and source |
| Current local test baseline | `169 passed, 1 warning` using `.venv\Scripts\python.exe -m pytest backend\tests -q` |
| Quality gates | Ruff passed; Banglish parity/style passed; checked light/dark color pairs met the 4.5:1 contrast threshold |
| Browser preview | The supplied GitHub Pages URL serves a public static preview. The gallery exposes eight design/preset cards. |
| SQLite integrity | Before the Phase 0 fix, a direct check returned `PRAGMA foreign_keys = 0`; the fix and regression test now verify enforcement on two engine connections |
| Deployment uncertainty | Passing local tests and having deployment files do not prove that the real production domain, mail, payment gateways, or full Compose/Caddy stack are active |

The GitHub Pages site is not the production FastAPI application. The frontend explicitly detects static-preview mode and disables API-dependent operations. A screenshot or a successful Pages response therefore cannot verify login persistence, database writes, publishing, payment, or email delivery.

### Implementation update — 2026-12-16

The first Phase 0 database change is now implemented in `backend/app/database.py`: SQLite engines enable foreign-key checks on each new DB-API connection. The regression test proves two separate connections report `PRAGMA foreign_keys = 1`, rejects an orphan insert, and accepts a valid parent/child insert. The full backend suite passes with the change (`170 passed, 1 warning`); Ruff also passes. This establishes local SQLite enforcement, not production PostgreSQL or deployment readiness.

## 3. Existing architecture and connection path

### 3.1 Runtime path

```text
Browser
  ├─ public pages and dashboard shell: HTML + CSS + native JavaScript modules
  ├─ same-origin /api/* calls via frontend/assets/js/panel/api.js
  │    └─ access token + refresh-cookie behavior
  ▼
FastAPI app factory (backend/app/main.py)
  ├─ middleware: request IDs, security headers/body limit, host routing
  ├─ routers: HTTP contract and request authorization
  ├─ deps.py: request DB session, identity, role/scope checks
  ▼
services/
  ├─ domain rules, validation, plans, publishing, billing, orders, etc.
  ▼
SQLAlchemy models and Alembic schema
  ├─ SQLite for local development/tests
  └─ PostgreSQL intended for deployment

Publishing and media:
services → PUBLISH_DIR (generated site files and media storage)

Optional external connections:
SMTP · SSLCommerz · Stripe · DNS · translation/AI providers · outbound webhooks
```

The dashboard's route-role map is a presentation aid, not a security boundary. The API must continue to enforce ownership, role, membership, and API-key scopes on every protected operation.

### 3.2 Frontend-to-data examples

| User action | Frontend → API | Backend responsibility | Persistence/output |
|---|---|---|---|
| Register and sign in | Auth views → `/api/auth/*` | Validate input, hash credentials, verify tokens, issue/rotate sessions, enforce role/status policy | `users`, `auth_tokens`, `refresh_sessions`, `security_events` |
| Create a site | Sites view → `/api/sites` | Authenticate, check plan limit and subdomain, set ownership | `sites.owner_id → users.id`; optional `users.plan_id → plans.id` |
| Edit and preview | Editor → site/content/preview endpoints | Validate the content model, check media ownership and site access, keep draft separate from live content | `sites.draft` and `sites.content` JSON, media rows/files |
| Publish or roll back | Editor → publish/version endpoints | Recheck access and plan, render safely, atomically write output, record version/state | `site_versions.site_id → sites.id`; generated files under `PUBLISH_DIR` |
| Sell products | Products/orders views and public storefront → product/order APIs | Recompute prices, validate stock/discount, enforce site ownership; guests do not need a platform account | Products, variants, collections, orders, order-item snapshots, discounts |
| Take a platform subscription payment | Billing UI → billing API/provider callback | Validate currency/amount and idempotent provider event, update entitlement and invoice | Payment order/session → user and plan; subscription → user and plan; invoice → user and plan |
| Manage leads and support | Messages/tickets views → inbox APIs | Scope records to the site/customer; apply staff permissions | Contact messages → optional site; tickets/replies → users |
| Upload an image | Media view → media API | Check type/size/quota/ownership, process the image and alt text | Media row → owner; site/product/blog fields refer to media where applicable; bytes are in storage |

The frontend is already structured as an API client plus lazy-loaded panel views. Keep new screens on this same-origin API path and use the shared error translation and token-refresh behavior rather than adding one-off `fetch()` and authentication logic.

## 4. Data relationships and integrity notes

### 4.1 Main relational groups

The arrows below mean “the referencing row points to the referenced row”.

**Accounts and plans**

```text
Plan 1 ──< User
User 1 ──< Site
User 1 ── 0..1 Subscription
User 1 ──< PaymentOrder / PaymentSession / Invoice
Plan 1 ──< Subscription / PaymentOrder / PaymentSession / Invoice
```

**Site, content and files**

```text
User 1 ──< Site
Site 1 ──< CustomDomain / BlogPost / Product / Collection / ShopOrder
Site 1 ──< SiteMember / SiteVersion / SiteStatDaily / VisitorHash / DiscountCode
User 1 ──< Media
Site.hero_image_id, Site.logo_image_id ──> Media.id
Product.image_media_id, BlogPost.cover_media_id ──> Media.id
```

The content-model pages and sections are currently stored in validated JSON (`sites.content`), not separate `pages` and `sections` tables. Legacy site fields and a draft JSON field coexist for compatibility. Keep this design until a demonstrated query, collaboration, or migration need justifies normalization.

**Shop**

```text
Site 1 ──< Product / Collection / ShopOrder / DiscountCode
Product 1 ──< ProductVariant
Product >──< Collection (through ProductCollection)
ShopOrder 1 ──< ShopOrderItem
ShopOrderItem ──> optional Product and optional ProductVariant
ShopOrder ──> optional DiscountCode
```

Order items store product/variant name and price snapshots so historical orders remain intelligible after catalog edits. Preserve this behavior.

**People, access, and operations**

```text
SiteMember ──> Site; optional User; optional invited_by User
Ticket ──> User; optional assignee User
TicketReply ──> Ticket and author User
RefreshSession / AuthToken / ApiKey / Notification / ActivityEvent ──> User
WebhookEndpoint ──> User; WebhookDelivery ──> WebhookEndpoint
AuditLog / SecurityEvent / Announcement ──> optional User references
```

### 4.2 Relationship implementation distinction

There are two different things to verify:

1. **Database foreign-key constraints:** many models declare `ForeignKey(...)`, and the latest report records PostgreSQL schema verification. Revision `0015` adds the missing ticket-assignee FK.
2. **SQLAlchemy navigation relationships:** `models.py` currently declares only a small set (`User.sites`, `User.plan`, `User.subscription`, `Site.owner`, and `Subscription.user`). Most code therefore uses explicit queries rather than `row.related_collection`.

The second item is not proof of broken referential integrity. Do not add dozens of ORM relationship properties merely for completeness. Add them when they make a real query/use case clearer, with explicit `back_populates`, loading strategy, and tests.

Some associations intentionally are not ordinary foreign keys:

- `Invoice.source_type/source_id` is a polymorphic source reference.
- `WebhookEvent` stores external provider event IDs and processing state rather than a direct payment-session FK.
- Translation cache rows are keyed by content hashes/languages.
- Job run/lock rows coordinate work rather than belong to one user/site.

Before changing these, decide retention, deletion, and audit semantics. Do not add blanket `ON DELETE CASCADE` rules without an explicit product/data-retention decision.

### 4.3 Fixed database defect: SQLite FK enforcement was disabled

Before the Phase 0 fix, the engine factory created SQLite engines with `check_same_thread=False` but did not enable `PRAGMA foreign_keys=ON`. The runtime check returned `0`, so SQLite could accept orphan references even when the schema contained FK declarations. `make_engine` now registers a SQLite-only connection hook to enable the pragma. PostgreSQL engine construction is unchanged.

**Implemented and verified:**

1. A SQLite-only SQLAlchemy connection-event hook enables the pragma on each new DB-API connection.
2. The focused regression test checks two connections, rejects an invalid reference with `IntegrityError`, and accepts a valid reference.
3. The full backend suite passes with SQLite FK enforcement enabled.

**Still required before release:** validate the migration and representative relational flows against PostgreSQL as well; SQLite tests alone do not establish deployment-dialect behavior.

SQLite is the development/test DB; PostgreSQL remains the deployment target. Test both dialects because an SQLite pass alone does not establish Postgres behavior or vice versa.

## 5. UI/UX assessment and design direction

### Keep and build on

- Current OxyCare mark is already used in the public header/footer and dashboard shell.
- Existing local fonts are **Inter** for Latin text and **Noto Sans Bengali** for Bengali glyphs; the browser selects glyphs from the available face. The CSS `--font` token already sets a suitable fallback stack.
- Font files use `font-display: swap`; the site does not need Google Fonts or another network dependency.
- Shared theme tokens already cover surfaces, colors, spacing, radii, focus states, reduced motion, and light/dark modes.
- Current gallery page presents eight actual template/preset entries and uses preview affordances. Do not substitute supplied marketing artwork for real template previews.
- Contrast and Banglish gates currently pass.

### Next design work

1. **Make the public value proposition customer-facing.** The current header includes an “Admin Flow/Map” navigation label for an internal-sounding section. Rename it to a user outcome such as “How it works” / “কীভাবে কাজ করে”; keep operational diagrams in developer/admin documentation.
2. **Polish the signup-to-publish path before expanding the dashboard.** Add a clear first-run checklist, category/template choice, sensible sample content, autosave status, preview/publish distinction, and a publish-success next action. Do not imply that a draft is live.
3. **Standardize UI states.** For every API-backed view define loading, empty, success, validation, permission-denied, offline/server-error, and retry states. Preserve server error codes and translate them through the shared client.
4. **Reduce decision noise.** Use progressive disclosure for advanced settings; group sites, content, shop, leads, billing, and team access around the selected site and user task. Keep admin-only controls hidden from customer-facing navigation while retaining backend role checks.
5. **Validate responsive behavior in both languages.** Check 360/390px mobile, 768px tablet, and 1280px desktop, with Banglish/English and light/dark combinations. Verify long Bengali strings, buttons, tables, dialogs, menu wrapping, and form errors.
6. **Protect performance.** Keep real preview images as initial content; create/load preview iframes only on deliberate interaction. Set image dimensions, lazy-load below-fold media, and avoid loading all previews on the first paint.
7. **Accessibility acceptance.** Keyboard-only operation, visible focus, meaningful labels, dialog focus management, reduced motion, non-color-only status cues, and the existing 4.5:1 text contrast gate.

### Typography guidance

Continue using the bundled font pair:

- Latin and mixed-script default: Inter.
- Bengali glyph fallback: Noto Sans Bengali.
- Customer site font selector: retain the existing `inter` / `noto` allow-list; do not accept arbitrary CSS/font URLs.
- Design tokens to standardize next: body 16px minimum, comfortable Bengali line-height (the current mixed-script mode is 1.7), a consistent heading scale, and clear weights for headings/body/metadata.
- Add a font only if visual comparison on actual Bangla/Banglish devices demonstrates a legibility gap. If so, bundle and license it locally, subset it, and test layout shift, load time, and glyph coverage.

## 6. Ordered implementation roadmap

Each phase has a dependency and a definition of done. Do not start a later phase while a preceding data-integrity or flow gate is failing.

### Phase 0 — Establish a trustworthy baseline and fix SQLite integrity

**Priority:** P0 · **Depends on:** none.

- [x] Enable SQLite FK enforcement in `backend/app/database.py`.
- [x] Add focused pragma and invalid-FK tests; review existing fixtures for engine consistency.
- [x] Re-run migration and regression tests; preserve current PostgreSQL-compatible behavior.
- [x] Establish current documentation as-of date and source revision; mark older status reports as historical rather than current. (README test baseline now dated 2026-12-16 at `5e2273a`.)
- [x] Correct the README/connection guide claims that conflict with current source (for example yearly billing and custom-domain code exist, while real provider/DNS activation remains externally gated). (2026-12-16: README + CONNECTION_GUIDE reconciled — Alembic/`migrate.py` to `0015`, yearly billing, custom domains, Pages-as-static-preview boundary, 170-test baseline, no hardcoded local-run password.)
- Keep credentials, live user data, and `.env` values out of the report and source control.

**Done when:** an orphan FK insert fails in SQLite; existing tests/migrations pass; documentation clearly distinguishes “implemented”, “test verified”, and “live provider verified”.

### Phase 1 — Agree on the UX journey and system contracts

**Priority:** P0/P1 · **Depends on:** Phase 0 baseline.

- Document one canonical journey: visitor → registration/email verification → site creation → edit → preview → publish → visitor opens live site.
- Define the actor and permissions at each transition (visitor, owner, site member, employee, admin).
- Confirm the API request/response/error envelope and ownership check for each operation; use existing routers/services rather than creating duplicate endpoints.
- Define state transitions for site draft/published, billing, order, lead, ticket, and member invitations.
- Treat the frontend route role list as display policy only; backend dependencies remain authoritative.

**Done when:** a compact flow/API checklist links every UI action to its router, service, model, and expected response/error state; no critical action is frontend-only.

### Phase 2 — Make the customer UI feel coherent and complete

**Priority:** P1 · **Depends on:** Phase 1 contracts; no schema change expected.

- [x] Refine landing navigation language and prioritize signup/template discovery. (2026-12-16: "Admin Flow" nav → "How it works" → `#how`.)
- [x] Improve first-time onboarding and the site's create/edit/publish journey. (Onboarding checklist already existed in `overview.js`; editor publish now shows a "View live site" next action.)
- [x] Standardize empty/loading/error/success states and localized validation across all views. (2026-12-16: remaining raw `common.empty_text` spots converted to shared `emptyState()` with view-specific en/bn-mix keys; sites + products list loads gained loading text and a Retry action that re-invokes the load without reload; other list views already used per-view error boxes/loading text.)
- Improve the selected-site context so Products, Orders, Posts, Leads, Domains, Members, and Analytics cannot be confused across sites. (Already route-param-scoped with site name shown; no change this phase.)
- [x] Use the existing design tokens and bundled fonts; update shared components rather than applying one-off CSS patches. (No new fonts/CSS; changes used shared `emptyState`/existing i18n.)
- Run responsive and keyboard/accessibility checks in both supported languages and themes. (2026-12-16: editor screenshots at 390/1280 px bn-mix/en and the overview matrix cover responsive states; keyboard e2e covers registration, route-heading focus, site creation, editing, publishing, mobile-menu Escape focus return, template previews, editor-tab arrow navigation, and section duplication. Broader screen-by-screen keyboard checks remain open.)

**Done when:** a new account can complete the core site journey without developer assistance; every visible control has an implemented result or is clearly disabled with an explanation.

### Phase 3 — Verify end-to-end API and persistence paths

**Priority:** P1 · **Depends on:** Phases 0–1; coordinate UI changes from Phase 2.

Add or maintain integration tests for these complete flows:

1. Register → verify email using the test outbox → sign in → refresh → logout/revoke.
2. Create site → edit content and media → preview draft → publish → request generated page → change draft without leaking it to live → rollback version.
3. Attempt cross-user and cross-site reads/writes; assert authorization failures and no data leakage.
4. Create product/variant/collection → place guest order → validate immutable item snapshots and stock/discount transitions.
5. Submit site lead → view/update/export as authorized site member.
6. Create manual payment → verify/reject as authorized admin → subscription/invoice consistency; test gateways only in sandbox with owner-configured credentials.
7. Create support ticket → reply/assign → verify internal notes are not returned to customers.

Exercise the browser against the local FastAPI app or a test deployment for API journeys. GitHub Pages must remain a visual/static preview and should show an explicit limitation wherever an API-backed action cannot run.

**Status 2026-12-16:** browser e2e (`backend/tests/test_wave6_e2e.py`, real uvicorn + Playwright) now asserts flows 1–3 end-to-end — register/verify, create → edit → draft-isolation (draft edits absent from live page) → publish → second edit → publish → rollback, cross-tenant draft/versions/publish attempts rejected 403/404 with no content leakage (isolated browser context), and a 390 px mobile create/edit/publish pass. Flows 4–7 remain covered by the API suites (`test_shop_*`, `test_site_leads`, `test_payments`, `test_members`, `test_wave5_matrix`); live gateway sandbox execution is still pending owner credentials (Phase 5).

**Done when:** tests assert API response, database state, permissions, and published/file output—not only that a button exists or returns HTTP 200.

### Phase 4 — Database relationship, migration, and retention discipline

**Priority:** P1 · **Depends on:** Phase 0; needed before any new schema-backed feature.

- Maintain one reviewed Alembic revision for each schema change; never rely on `create_all` as the production migration path.
- For each FK, record nullability, unique/index constraints, deletion policy, ownership scope, and whether the relationship is traversed in hot queries.
- Keep constraints and service checks aligned: FK existence does not replace verifying that the current user owns the referenced site/media/product.
- Add ORM relationships selectively for common navigation; avoid eager-loading whole account/site graphs.
- Resolve redundant entitlement state (`users.plan_id` and `subscriptions.plan_id`) by documenting which is canonical and testing synchronization, without removing compatibility columns casually.
- Keep the order-item historical snapshots and explicit polymorphic-reference decisions described above.
- Validate migration upgrade and downgrade with representative rows; back up both the DB and published/media storage before production migrations.

**Status 2026-12-16:** SQLite FK enforcement and Alembic upgrade/downgrade coverage are established. Application startup no longer uses `create_all`; `AUTO_MIGRATE=true` runs Alembic and `AUTO_MIGRATE=false` requires an operator-provisioned schema. Active subscriptions are the canonical entitlement source, while `users.plan_id` remains synchronized compatibility state.

**Done when:** SQLite and PostgreSQL constraints agree; migrations work from an empty DB and the previous supported revision; no data loss or cross-tenant relation is possible in tested flows.

### Phase 5 — Connect production services and operations

**Priority:** P1 for launch · **Depends on:** owner-provided accounts and a controlled test deployment.

| Connection | Code already present | What must be supplied or proven |
|---|---|---|
| Public domain / TLS / Caddy | Container and proxy configuration | Real domain, DNS, VPS, TLS and host-routing test |
| PostgreSQL | Driver, Compose config, migrations | Production database/credentials, backup/restore test, migration rollout plan |
| SMTP | Email service | Provider credentials, sender/domain verification, signup/reset/receipt delivery test |
| SSLCommerz / Stripe | Checkout and webhook code | Merchant accounts/keys, sandbox transactions, signature/idempotency/replay tests, then live approval |
| Custom domains | Domain records and DNS verification code | Operator DNS/TLS configuration and one complete real-domain test |
| AI/translation | Optional providers | Deliberate opt-in, credentials, cost/rate limits, timeout behavior, privacy review |
| GitHub Pages | Static build and deployment workflow | Use only as a public preview; it cannot host FastAPI or PostgreSQL |

- Run the full Docker Compose + reverse-proxy stack on a staging domain before production.
- Verify `/api/health`, registration, mail delivery, publish/read, media persistence, restart persistence, payment sandbox, and restore procedure.
- Back up the database **and** `PUBLISH_DIR`; customer-generated HTML/media are not all database rows.
- Add uptime/error monitoring and alerts; document ownership and incident response.

**Done when:** a deployment checklist passes on staging with evidence and no secrets in CI logs, source control, or browser assets.

### Phase 6 — Add optional product features only from evidence

**Priority:** P2 · **Depends on:** core journey, integrity, and operations gates.

- Scale webhook delivery with a durable retry/replay queue if delivery volume and customer use justify it; current delivery logging is not the same as a retry system.
- Move analytics buffering/job execution to durable infrastructure only when measured scale or loss tolerance requires it.
- Consider new editor blocks, templates, or marketplace work only after observing where real users fail to publish or request more control.
- Do not add Redis, microservices, arbitrary font loading, or a frontend framework solely for “modernization”; each would add deployment and maintenance cost without resolving the present integrity/launch gaps.

## 7. Data and infrastructure dependencies

### Must be true before new schema-backed features

- SQLite foreign keys enabled and regression-tested.
- Alembic upgrade/downgrade test coverage.
- Ownership and role authorization specified at the API/service boundary.
- A documented source of truth for plan/entitlement status.
- File-storage backup/restore considered whenever a model references media or published output.

### Must be true before a real public launch

- Real server/domain/DNS/TLS; full Compose stack tested end-to-end.
- Production PostgreSQL backup and restore drill.
- Verified SMTP delivery and legal/company contact values.
- Payment sandbox pass and owner approval before switching to live keys.
- Legal pages reviewed by the business owner/counsel.
- Monitoring, log handling, incident owner, and rollback plan.

### Not a prerequisite for the next sprint

- A new frontend framework or package toolchain.
- More fonts or externally hosted web fonts.
- New database tables for pages/sections (existing content model is JSON).
- New payment provider or merchant checkout architecture.
- Social proof, testimonials, or performance claims without real evidence.

## 8. Verification matrix for every milestone

| Check | Expected proof |
|---|---|
| Backend regression | `python -m pytest backend/tests -q` passes |
| Static/type/style baseline | `ruff check backend scripts` passes |
| Locale quality | `python scripts/check_banglish.py` passes with key parity |
| Visual color baseline | `python scripts/check_contrast.py` passes for light and dark |
| Link/control behavior | `python scripts/check_links.py` against a running local app |
| DB integrity | Invalid FK rejected in SQLite; migrations tested; PostgreSQL exercised for release changes |
| UX journey | Browser test covers signup/site/draft/preview/publish and responsive states |
| External services | Sandbox/real delivery evidence recorded separately from local mock/test behavior |
| Release | Staging deployment, persistence restart, backup and restore are verified |

## 9. Recommended immediate sprint order

1. **Done:** enable and test SQLite FK enforcement.
2. Update the stale README and connection/status documentation against current code and this roadmap.
3. Run the core browser flow against the local API, not GitHub Pages; record any failing user-facing states.
4. Polish onboarding and draft/preview/publish clarity using the existing design system and fonts.
5. Add any missing cross-tenant, migration, and persistence assertions exposed by the flow.
6. Only then schedule the staging-domain, SMTP, payment-sandbox, and production-readiness tasks that require owner access.

This order improves correctness first, customer usability second, and external launch readiness third—without destabilizing the working modular monolith or duplicating existing functionality.
