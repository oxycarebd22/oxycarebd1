# Changelog

## Unreleased — Professional upgrade Phases 0–3 + Phase 4.1/4.2 leads

- **Brand/gallery/share surface (plan Phases 0–3)**: single vector logo
  (`frontend/assets/brand/`) wired into every public header/footer + panel,
  favicon/manifest/`theme-color` set, `og:image`+canonical+`og:site_name`+
  `og:locale`+`twitter:card=summary_large_image` on all public pages,
  server-injected FAQPage + SoftwareApplication JSON-LD on the landing page,
  footer tagline i18n, email/invoice letterhead logo, hero + gallery
  poster-facade (real Playwright screenshots in `assets/img/templates/`,
  0 preview iframes on initial load; old AI banner JPEGs removed from
  `frontend/`), `--brand-grad` token in use, `scripts/build_brand_assets.py` +
  `scripts/gen_template_previews.py`, provenance in `docs/brand/PROVENANCE.md`.
  Scheduler cadence fix (per-job intervals, lock release on failure) and
  Dockerfile/requirements pointer fixes ride along in the same tree.
- **Phase 4.1/4.2 Site leads**: `appointment` + `waitlist` section types with
  published-site forms (`site-lead.js` → `POST /api/public/sites/<sub>/leads`,
  visible-section gate, honeypot, rate-limit, waitlist dedupe per site+email);
  clinic preset now carries a real booking form and the waitlist preset
  converts its CTA band into a signup form; owner Messages inbox with
  kind filter, read/done status, CSV export (editor+ roles, M7-aware) —
  `contact_messages.site_id/kind/phone/preferred_at`, Alembic 0013.
  Gallery images now render their title as `alt` text.
- **Phase 4.3 remainder / 4.4 / 4.5 / 4.6**: gallery lightbox (native
  `<dialog>` + `gallery-lightbox.js`, emitted once per page); yearly billing
  (`period` on payment orders/sessions/subscriptions/invoices, Alembic
  0014 — yearly = 10× monthly / 365 days, derived server-side so the
  BDT/USD currency matrix is preserved; manual + SSLCommerz/Stripe
  checkout, webhooks, invoice math, billing-page period toggle);
  distinct preset themes (theme `hero_style` classic/left/dark/minimal +
  per-preset brand/font/radius — clinic sky-left, bold purple-dark,
  fashion pink-minimal, waitlist teal-dark; gallery screenshots
  regenerated); customer-site logo (`sites.logo_image_id` + theme logo,
  ownership-checked media, rendered above the hero with title alt text on
  content-model and legacy paths, editor pickers in both editors).

## Unreleased — Global competitor programme (Phases 0–3 + Shop-1 + M1)

- **Phase 0** Official-source competitor research: Wix Studio, Duda, Webflow,
  Framer, Shopify, WordPress.com, Squarespace (`docs/global-research/`).
- **Phase 1** Code-verified audit + feature matrix + architecture gap report
  (`docs/implementation/`). **Phase 2** canonical design system + component
  library (`docs/design/`).
- **Shop-1** Product catalog for shop-template sites: `products` table
  (Alembic 0004), owner CRUD, public active-only API. Cart/checkout/orders
  stay Shop-3.
- **M1 Content Model v2**: pages + sections + theme in `sites.content`
  (Alembic 0005); section registry/validation/presets
  (`backend/app/services/content.py`); section-based multi-page renderer +
  publish + `/site/<sub>/<page>` serving; versions snapshot content;
  editor **Sections** tab (theme, pages, 8 section types incl. live
  `shop_grid` products). Legacy template path unchanged when content empty.
- **M2 Per-page SEO**: page `meta_title/meta_desc/og_image_id` with render
  precedence (meta → page title → site title; OG image → hero image);
  per-site `sitemap.xml` + `robots.txt` generated at publish and served at
  `/site/<sub>/sitemap.xml|robots.txt` (legacy sites get a home entry);
  editor SEO fields in the Sections tab pages card.
- **Template variants**: 8 presets (2 per category — clinic/bold/fashion/
  waitlist tweaks + theme overrides), `/api/templates` catalog, variant
  previews, landing + templates galleries (8 cards), editor "Apply style".
- **Shop-2**: product variants (price/stock overrides, effective
  `price_from_bdt`, in-stock roll-up, duplicate-name 409) + manual
  collections (assign/unassign, public list) — Alembic 0006; storefront
  variant selects + price ranges.
- **Shop-3**: guest checkout orders — server-side pricing/stock validation,
  delivery charge (env `SHOP_DELIVERY_CHARGE_BDT`, default ৳60; pickup free),
  confirm decrements stock / cancel restores, terminal-state machine, owner
  notifications, buyer lookup by code+phone, panel Orders inbox, storefront
  `shop-cart.js` (localStorage cart) — Alembic 0007.
- **M7 Site members**: per-site roles (owner > editor > content > viewer),
  email invites with accept links, enforcement across draft/preview/publish/
  products/orders, shared sites in member lists, editor Settings team card —
  Alembic 0008.
- **M8a Developer API**: scoped API keys (`X-API-Key`, read/write) on
  sites/products/orders endpoints; HMAC-signed outbound webhooks
  (site.published, order.created/status_changed, product.*) with delivery
  log + test ping; `#/api` developer view — Alembic 0009.
- **M8b AI assist**: flag-gated (`AI_PROVIDER` env) hero/section/SEO copy
  suggestions into the draft via `POST /ai/suggest` (503 when disabled),
  Suggest buttons in the sections editor; never auto-publishes.
- **M3 Custom domains**: `custom_domains` table, Pro/Business plan gate,
  DNS-TXT verification (dnspython), host middleware serving, Caddy on-demand
  TLS ask endpoint (`/api/domains/check`), editor domains card — Alembic
  0010. Live DNS/TLS proof remains an owner ops step.

## 2.0.0 — 2026-12-15 (Upgrade V2)

Foundation, security, data backbone, UI/UX v2 and role dashboards.
See `docs/UPGRADE_PROGRESS.md` for the wave-by-wave record and
`docs/API_CHANGELOG.md` for API changes.

- **Wave 0** Baseline audit (`docs/BASELINE_V2.md`, truth checks,
  `docs/KNOWN_DISCREPANCIES.md` for commit `0df4537`).
- **Wave 1** Modular backend with app factory, Alembic migrations,
  error/pagination conventions, canonical money helper, modern password
  hashing with rehash-on-login, request-id observability, ruff tooling.
- **Wave 2** Hardened sessions (rotating HttpOnly refresh cookies),
  CSP/security headers, rate limiting + DB lockout, email
  verification/reset, TOTP 2FA, bootstrap forced password change,
  append-only audit/security logs, admin self/last-super/fresh-auth
  guards, hardened media (public ids, re-encode, quotas), plan-limit
  enforcement, `docs/SECURITY_LAB.md`.
- **Wave 3** Unified invoices, correct manual payments (txn uniqueness,
  reject flow, subscription+invoice on verify), scheduler/jobs,
  notifications/activity/announcements, cookie-less analytics,
  drafts/preview/versions, soft-delete + data export, tickets v2.
- **Wave 4** UI/UX v2: ES-module panel shell + hash router
  (`routes.json`), component library, hand-written accessible SVG
  charts, command palette, live-preview editor, media library,
  billing/invoice printing, support/notifications/settings/security
  pages, homepage v2 (real template previews, FAQ, sitemap/robots).
- **Wave 5** Role dashboards on real data with defined KPIs, admin
  users/plans/payments (incl. reconciliation), audit views, system
  health, guarded CSV exports, permission-matrix test, demo seed.
- **Wave 6** Playwright e2e + screenshots, load smoke, pip-audit/bandit
  scans, feature-flagged subdomain routing, Docker hardening,
  documentation set (`ARCHITECTURE`, `API`, `SECURITY`, `RUNBOOK`).

Pre-2.0 history lives in packaged prompt versions and git log
(`feature/redesign-bilingual` branch).
