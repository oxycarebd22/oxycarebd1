# OxyCare BD — Competitive Gap Analysis & Build Order

> Inputs: `COMPETITOR_RESEARCH.md` (verified competitor capabilities),
> `FEATURE_COMPARISON_MATRIX.md`, and the code-verified audit in
> `docs/implementation/EXISTING_SYSTEM_AUDIT.md` (116 tests passing re-run
> 15 Dec 2026 on the current working tree).
> Rule inherited from `OXYCAREBD_BLUEPRINT.md`: never move to a step until the
> previous step's proof passes; secrets never in chat — only server `.env`.

## 1. Where OxyCare already competes (protect these)

| Strength | Evidence in code | Competitor parity |
|---|---|---|
| Auth/security depth | Rotating refresh families, TOTP 2FA, lockout, audit log (`routers/auth.py`, `services/security_ops.py`, `models.py:208-258`) | At/above SMB-builder baseline |
| Billing correctness | Manual + SSLCommerz(BDT)/Stripe(USD) currency matrix, idempotent webhooks, unified invoices (`routers/billing.py`, `services/billing.py`, `money.py`) | Shopify-grade care at SMB scale |
| Publish safety | Draft≠live, preview tokens, atomic publish, versions+rollback, soft-delete/restore (`services/publish.py`, `routers/sites.py`) | Webflow-class publishing hygiene |
| Media safety | Magic-byte sniffing, Pillow re-encode, EXIF strip, quotas (`routers/media.py`) | Better than most builders' upload paths |
| Support ops | Tickets v2: internal notes, assignee, canned replies, SLA (`routers/tickets.py`) | Agency-grade already |
| Cookieless analytics | Buffered per-site stats, daily uniques, bots separated (`services/analytics.py`) | Privacy-forward differentiator |
| Banglish-first i18n + auto-translate cache | `i18n.py`, `translate.py`, parity gates | Unique BD moat; competitors don't localize *for* BD SMBs this way |

## 2. The gaps, ranked (P1 = blocks "globally competitive builder" claim)

### P1 — Content Model v2: pages + sections (the unlock)
- **Gap:** Single-page sites; fixed per-template layouts; `Site` has only
  title/hero_text/color/hero_image (`models.py:52-71`). Editor edits 6 fields
  (`editor.js:44-55`). No way to add a page, a section, or a product.
- **Competitor bar:** sections/blocks + CMS/dynamic pages everywhere (W1–W4,
  D1–D2, F1, R1, P1).
- **Build:** Formalize draft JSON → `pages[]` each with `sections[]`
  (type: hero/text/image/gallery/cards/cta/form/shop-grid…) + theme object.
  Renderer consumes sections; legacy fields migrate to a default hero section.
  Editor v2: left section list (add/reorder/show-hide), center preview,
  right fields. Keep autosave/publish/versions untouched.
- **Proof:** create page2 → reorder section → preview (mobile) → publish →
  live URL serves both pages; rollback restores; existing 4 templates
  re-expressed as section presets render pixel-equivalent headlines.
- **Complexity/effort:** High. **Dependencies:** none (extends `draft` JSON).

### P1 — Site theme tokens
- **Gap:** one `color` string; no typography choice; templates hard-code accents.
- **Build:** theme = {brand, accent_soft, heading_font, body_font, button_style,
  radius} in draft; editor Theme tab; renderer CSS vars. Platform tokens in
  `theme.css` already model this pattern.
- **Proof:** change brand → hero/buttons/cards update in preview; contrast
  warning fires (editor.js contrast check exists) for <4.5:1.

### P1 — Templates ×2–3 per category (Type×Topic)
- **Gap:** exactly 1 template/category (business/portfolio/shop/landing);
  landing already filters by category + search.
- **Build:** variants as section presets + theme presets (Content Model v2
  makes this cheap): e.g. Business×{Classic, Clinic, Coaching}, Shop×{Classic,
  Fashion}, Portfolio×{Minimal, Bold}, Landing×{Launch, Waitlist}. BD topics.
- **Proof:** `/templates` gallery previews all; creating from each publishes.

### P1 — Custom domains (real routing)
- **Gap:** `Plan.custom_domain` flag only (`models.py:48`); Pro/Business="yes"
  seeded (`bootstrap.py:17-18`); zero routing/verification code.
- **Build:** `custom_domains` table (site FK, domain unique, status
  pending→verified→active, verification token); DNS TXT/CNAME check job;
  Caddy `on_demand_tls` (or wild-card + host matcher) → app resolves host→site;
  plan gate (Free blocked). Subdomain rewrite (`security_headers.py`) is the seed.
- **Proof:** domain w/ correct DNS record serves site over HTTPS; wrong DNS →
  pending w/ instructions; Free plan API rejects.
- **Blocked by:** owner domain+VPS+DNS (ops, not code).

### P1 — Per-page SEO
- **Gap:** renderer emits OG tags; no meta title/description fields, no
  per-site sitemap entries (`pages.py` sitemap is platform-only).
- **Build:** pages gain slug/meta_title/meta_desc/og_image; publish generates
  `<subdomain>/sitemap.xml` entries; alt-text enforced (media already stores it).
- **Proof:** view-source shows custom meta; sitemap lists pages.

### P1 — Shop-1: products (foundation)
- **Context:** Shop template is presentation-only by explicit design note
  (`render.py:263` — "no product/order backend exists… never a checkout").
- **Build (Shop-1):** `products` (site FK, name, slug, price_bdt, compare_at_bdt,
  stock_qty nullable=int, weight?, status draft/active/archived, image media FK,
  created/updated). Owner CRUD API + panel view (list/form/bulk status).
  Storefront shop-grid section renders real products when active.
- **Proof:** create product → active → appears on live shop page; archived →
  gone after republish; non-owner 403; Free-plan site still works (Shop is a
  site feature, plan gates sites/storage as today).
- **Then Shop-2:** variants (size/color → per-variant stock/price) + collections.
  **Shop-3:** cart + checkout (reuse SSLCommerz/Stripe/manual machinery) + orders
  inbox (pending→confirmed→delivered/cancelled) + buyer notifications.
  **Shop-4:** discounts/returns — only on merchant demand.

### P2 — Site members & content mode
- **Gap:** one owner per site; platform roles ≠ per-site roles.
- **Build:** `site_members` (site, user, role owner/editor/content/viewer);
  invites by email; editor gates by role (content = fields only, no theme/
  publish for viewer). Reuse tickets/notifications plumbing.
- **Proof:** invited content user edits hero text, cannot change template/publish
  (if viewer) etc.; owner revokes → 403.

### P2 — Public API keys + outbound webhooks
- **Build:** per-user API keys (hashed, scopes), `webhook_endpoints` +
  signed deliveries (order/product/site events), rate limits. Mirrors Duda/
  Webflow API patterns without plugin risk.
- **Proof:** key CRUD; signed test ping verifies; revoked key 401.

### P2 — AI assist (flag-gated, provider-agnostic)
- **Build:** `AI_PROVIDER=none|openai-compatible` config like translate;
  actions: suggest hero text, section copy, SEO meta — always into draft,
  user accepts/edits, audit-logged. No keys in repo; owner `.env`.
- **Proof:** provider off → UI disabled cleanly; stub provider in tests.

### P3 — Defer until demand (explicit non-goals now)
Real-time co-editing, on-canvas comments, template marketplace w/ third-party
sellers, white-label/reseller, bookings/memberships/courses, plugin apps,
headless mode, A/B testing, yearly/recurring billing upgrades beyond roadmap.

## 3. Build order & milestone proofs

| Step | Deliverable | Proof (all must pass) | Unlocks |
|---|---|---|---|
| M1 | Content Model v2 (pages+sections+theme) + editor sections UI | 116 existing tests + new model/render/editor tests; legacy sites render unchanged; publish/rollback intact | Templates×3, SEO fields, Shop storefront |
| M2 | Per-page SEO + sitemap | Meta visible live; sitemap valid | Search readiness |
| M3 | Custom domains | DNS-verified HTTPS serving (needs owner DNS) | Pro/Business promise kept |
| M4 | Shop-1 products | CRUD + storefront render + permission tests | Shop-2/3 |
| M5 | Shop-2 variants+collections | Per-variant stock math tests | Real catalogs |
| M6 | Shop-3 cart/checkout/orders | Sandbox payment → order confirmed; duplicate callback safe | Revenue for merchants |
| M7 | Site members/content mode | Role matrix tests | Agencies/clients |
| M8 | API keys/webhooks, AI assist (flag) | Signed webhook test; AI-off clean | Integrations |

Each milestone: pytest full suite + `check_banglish.py` + `check_contrast.py` +
`check_links.py` (live) green before moving on — the repo's existing gates.

## 4. Explicitly rejected (competitor features OxyCare will not copy)

- Custom CSS/code injection & third-party plugins (security/support surface).
- Drag-anywhere freeform canvas (SMB guardrails; sections list is the canvas).
- Marketplace/white-label/reseller until paying demand (Blueprint Step 13 rule).
- Vendor-claim performance numbers as targets (measure own Core Web Vitals).

## 5. Risks

| Risk | Mitigation |
|---|---|
| Content Model v2 breaks live sites | Migration = default-section synthesis from legacy fields; render fallback; versions/rollback untouched; publish only writes on explicit publish |
| Dirty working tree (uncommitted landing/UI work) | Additive changes only; never overwrite in-flight files; commit before M1 |
| Scope creep into "enterprise builder" | P3 list above; every feature gated on paying-user demand |
| Gateway keys absent | Shop-3 manual-payment path works day-1 (exists); online reuses existing tested code |
