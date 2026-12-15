# OxyCare BD — Architecture Gap Report

> Phase 1 deliverable. Companion: `EXISTING_SYSTEM_AUDIT.md` (what exists,
> code-verified) + `../global-research/OXYCARE_COMPETITIVE_GAP_ANALYSIS.md`
> (what competitors have). This file is about **how the current architecture
> must evolve** — safely, additively, without replacing working systems.

## 1. Current architecture (verified)

```
Browser (vanilla HTML/JS, no build step)
  ├─ landing.html + pages/*.html        (public, Banglish-first)
  ├─ index.html panel SPA               (ES modules, routes.json, lazy views)
  └─ /site/<subdomain>/                 (generated static HTML per publish)
        │
FastAPI single process — app factory create_app() (backend/app/main.py:53)
  ├─ middleware: request-id/settings-sync · SecurityMiddleware (CSP, 6MB cap)
  │              · SubdomainMiddleware (host→path rewrite flag)
  ├─ 9 routers → 13 services → SQLAlchemy (SQLite dev / Postgres prod)
  ├─ render.py: 4 fixed templates → published_sites/<sub>/index.html (atomic)
  ├─ scheduler (asyncio + DB locks): expiry, warnings, analytics flush
  └─ outbound: SSLCommerz / Stripe (webhooks idempotent), SMTP or dev-outbox
Production skeleton: Dockerfile + compose (Postgres+Caddy) — app image proven,
full stack not yet run end-to-end.
```

Strengths to preserve: app-factory test isolation (116 tests), draft≠live
publish model, canonical Money, permission/role enforcement server-side,
append-only audit, safe media pipeline, i18n-by-code errors.

## 2. Gap A — Content model is single-page & field-based (blocks M1)

- `Site` (`models.py:52-71`): title, hero_text, color, hero_image_id, template,
  source_lang, translations JSON, draft JSON. Renderer hard-codes section
  order per template (`render.py:240-290`).
- **Evolution (additive):** introduce `content` inside existing `draft` JSON
  first — `{theme:{...}, pages:[{slug,title,meta,sections:[{type,visible,props:{...}}]}]}` —
  with legacy fields synthesized into page 1 hero section on read. No schema
  break; `Site` columns remain the publish-time cache. Promote to tables
  (`pages`, `sections`) only when queries need them (Shop products *do* need a
  table — M4).
- **Renderer evolution:** section renderers registry (`hero, text, image,
  cards, gallery, cta, contact, shop_grid`) shared across templates; templates
  become *presets* (default page+sections+theme). Legacy render path stays as
  fallback until preset parity tests pass.
- **Editor evolution:** sections list UI (add/reorder/duplicate/hide/delete)
  beside existing fields/preview; per-section prop forms generated from a
  small schema per type. Device toggle stays preview-only in M1.
- **Risk control:** publish still explicit; versions snapshot whole draft;
  rollback untouched; migration = pure function legacy→sections (testable).

## 3. Gap B — No commerce domain (blocks M4–M6)

- No product/order tables; billing domain is *subscriptions for OxyCare itself*
  (`payment_orders/sessions` are platform plans, not merchant orders — naming
  collision to avoid in Shop design).
- **Evolution:** new `shop_orders`/`shop_order_items`/`products`/`variants`/
  `collections` tables, merchant-scoped by `site_id`. Reuse: Money canonical
  units, gateway clients (SSLCommerz/Stripe) via new checkout service that
  creates *merchant* payment sessions distinct from plan sessions, manual
  payment pattern (order-pending → confirm) which suits BD.
- **Storefront:** published sites are static files today. Shop-3 checkout
  cannot be pure-static: minimal approach = small JS cart on published page
  calling `/api/shop/{subdomain}/cart|checkout|orders` (public, rate-limited,
  inventory-checked server-side per Shopify S4 pattern). Static-first,
  dynamic-only-where-money-moves.

## 4. Gap C — Tenancy is user-level, not workspace/site-level (blocks M7)

- Ownership = `sites.owner_id`; roles are platform-global. No members/invites.
- **Evolution:** `site_members(site_id,user_id,role)` + invite tokens reusing
  `auth_tokens` patterns; `require_site_role()` beside `require_role()`;
  editor/publish endpoints check site role. Owner row backfilled from `owner_id`.

## 5. Gap D — Domain routing is flag-deep (blocks M3)

- `BASE_DOMAIN`/`SITE_ROUTING` + `SubdomainMiddleware` rewrite exist; no
  per-site domain records, no DNS verification, Caddyfile single-host placeholder.
- **Evolution:** `custom_domains` table + verification token/job; middleware
  resolves Host → site (custom domain → subdomain → 404); Caddy on-demand TLS
  (needs allowlist endpoint = the table) or wildcard-acme at launch. Plan gate
  in service layer (`custom_domain=="yes"` already seeded for Pro/Business).

## 6. Gap E — SEO surface is renderer-deep only (blocks M2)

- OG tags hard-coded from title/hero; platform sitemap only.
- **Evolution:** page fields (M1 sections model carries meta) + publish emits
  per-site `sitemap.xml`/`robots.txt` additions; structured data (LocalBusiness/
  Product) from section props when types exist (contact/shop_grid).

## 7. Gap F — Integrations/AI are point solutions (M8, P2/P3)

- Translation provider pattern (`translate.py`: cache+glossary+never-fail) is
  the template for AI assist: provider-agnostic, cached, flag-off = absent.
- Public API: existing routers are JWT-session shaped; API keys need a second
  auth path (`get_current_user_or_key`) + scopes + outbound signed webhooks
  table. Notifications dedupe machinery is reusable for delivery records.

## 8. Non-gaps (do not rebuild)

Auth/session security · billing/invoices/webhooks · media pipeline · tickets ·
scheduler/locks · analytics buffering · audit · i18n gates · docker image.
Any M1–M8 work that touches these must keep the 116-test suite green.

## 9. Migration & rollout strategy

1. **Additive-first:** new tables via Alembic 0004+; JSON-in-draft for M1;
   backfills = pure functions with tests (precedent: `migrations.py` backfills).
2. **Dual-read windows:** renderer reads sections if present else legacy fields.
3. **Gates per milestone:** full pytest · ruff · banglish · contrast · links(live).
4. **Commit the in-flight UI tree first** (31 modified files) — M1 editor work
   lands on top of it, never over it.
5. **Ops blockers stay ops:** keys/domain/SMTP/lawyer are owner steps with
   documented proofs (`docs/RUNBOOK.md`), not code TODOs.
