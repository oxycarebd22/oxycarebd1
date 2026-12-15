# OxyCare BD — Feature Status Matrix

> Phase 1 deliverable. Status is **code-verified 15 Dec 2026** (audit:
> `EXISTING_SYSTEM_AUDIT.md`; tests: 116 passed re-run same day).
>
> ✅ Implemented & verified · ◐ Implemented, needs improvement · ◑ Partial ·
> ○ UI prototype only · — Not implemented · ⛔ Blocked by external dependency

| # | Feature | Status | Evidence (file) | Next step (gap ref) |
|---|---|---|---|---|
| 1 | Public landing page | ◐ | `frontend/landing.html`, sections how/features/templates/pricing/security/faq | Polish on in-flight UI work; testimonials only when real |
| 2 | Public pages (about/contact/legal/404) | ✅* | `frontend/pages/*.html`; `*drafts — lawyer review` ⛔ | Owner/legal step |
| 3 | Registration/login/refresh/logout | ✅ | `routers/auth.py`, rotating families | — |
| 4 | Email verify/reset/change-password | ✅ | `routers/auth.py`, `auth_tokens` table | Real SMTP ⛔ |
| 5 | TOTP 2FA + recovery codes | ✅ | `routers/auth.py:518-570`, `security_ops.py` | — |
| 6 | Sessions list/revoke, lockout, rate limits | ✅ | `routers/auth.py`, `security_ops.py` | — |
| 7 | Roles user/employee/admin/super_admin | ✅ | `models.py:19`, `deps.py:require_role`, matrix tests | Per-site roles = #22 |
| 8 | Customer dashboard (overview/sites/billing/etc.) | ✅ | `panel/views/*`, `routes.json` (20 routes) | Shop/products view (#26) |
| 9 | Staff dashboard + ticket queue | ✅ | `routers/admin.py:62-73`, `views/staff.js` | — |
| 10 | Admin: users/plans/payments/audit/analytics/health | ✅ | `routers/admin.py` (28 routes) | — |
| 11 | Site create (name/subdomain/template) | ✅ | `routers/sites.py`, `services/site_logic.py` | Wizard → category-first (M1) |
| 12 | Draft editor: title/hero/color/image/lang + sections/theme/pages | ◐ | `views/editor.js` (form) + `views/sections.js` (M1: pages/sections/theme), autosave+preview | Drag-drop canvas (later) |
| 13 | Live preview + device toggle (mobile/tablet/desktop) | ✅ | `editor.js:68-84`, preview tokens | Per-breakpoint editing later |
| 14 | Autosave draft + unpublished indicator | ✅ | `editor.js:105-116`, `sites.draft/has_unpublished_changes` | — |
| 15 | Templates: business/portfolio/shop/landing ×2 variants | ◐ | 8 presets (`services/content.py` PRESETS): clinic/bold/fashion/waitlist tweaks + theme overrides; `/api/templates`, variant previews, landing+templates galleries, editor "Apply style" | Marketplace later (P3) |
| 16 | Template gallery/preview pages | ✅ | `/templates`, `/templates/{t}/preview`, `templates.html` | Theme presets |
| 17 | Publish (atomic) + live serving `/site/<sub>/` | ✅ | `services/publish.py`, `routers/public.py` | Multi-page serving (M1) |
| 18 | Versions + rollback + soft-delete/restore | ✅ | `site_versions`, `routers/sites.py` | Extend to pages (M1) |
| 19 | Subdomain routing | ◑ | `SubdomainMiddleware`, `SITE_ROUTING` flag | Real DNS/TLS proof ⛔ |
| 20 | Custom domains | ◐ | `custom_domains` (Alembic 0010), plan gate (Pro/Business), DNS-TXT verify (`services/domains.py`, dnspython), host middleware rewrite, Caddy on-demand TLS ask endpoint, editor domains card | Live DNS/TLS proof needs owner domain+VPS ⛔ |
| 21 | Media library (safe upload/quotas/thumbs/alt) | ✅ | `routers/media.py`, `views/media.js` | — |
| 22 | Site members / per-site roles / invites | ◐ | `site_members` (Alembic 0008): owner>editor>content>viewer, email invites + accept link, enforcement on draft/preview/publish/products/orders, editor Settings team card + role gating | Real-time co-editing later (P3) |
| 23 | Multi-page sites / sections / theme (Content Model v2) | ◐ | `services/content.py`, Alembic 0005 `sites.content`, section renderer (`render.py`), publish multi-file, `GET /site/<sub>/<page>`, editor sections tab | CMS collections/blog later (#24) |
| 24 | Blog | — | — | Post-M1 collections item type |
| 25 | Per-page SEO fields + site sitemap | ◐ | M2: page `meta_title/meta_desc/og_image_id` (`services/content.py`), render precedence, per-site `sitemap.xml`+`robots.txt` at publish (`services/publish.py`), served `/site/<sub>/sitemap.xml` — legacy sites get home entry | Structured data (JSON-LD) later |
| 26 | Shop: products (Shop-1) + panel UI | ◐ | `products` table (Alembic 0004), owner CRUD + public active list (`routers/products.py`), panel Products view (`views/products.js`) | — |
| 26b | Shop: variants/collections (Shop-2) | ◐ | Alembic 0006; variant price/stock overrides, effective price_from + in_stock roll-up; manual collections + public API; storefront variant select/range | Smart collections later |
| 27 | Shop: cart/checkout/orders (Shop-3) | ◐ | Alembic 0007; guest checkout API (`routers/shop_orders.py`), server-side pricing/stock check, confirm-decrements/cancel-restores, owner inbox view + buyer lookup by code+phone, storefront `shop-cart.js` | Online payment for merchant orders (reuse gateways) later; returns/discounts on demand |
| 27c | Site leads: appointment/waitlist forms (Phase 4.1/4.2) | ◐ | `appointment`/`waitlist` sections (`services/content.py` + `render.py` forms + `site-lead.js`); clinic preset gains appointment, waitlist preset converts CTA; public `POST /api/public/sites/<sub>/leads` (visible-section gate, honeypot, rate-limit, waitlist dedupe); owner inbox `routers/site_leads.py` (list/status/CSV, editor+) + panel Messages view — Alembic 0013 | — |
| 27d | Gallery lightbox (Phase 4.3 remainder) | ✅ | Gallery thumbnails open a native `<dialog>` lightbox (`render.py` emits `.gal-open`/`.gal-dialog` once per page; `frontend/assets/js/gallery-lightbox.js`) | — |
| 27e | Distinct preset themes (Phase 4.5) | ✅ | Theme `hero_style` (classic/left/dark/minimal) + per-preset brand/fonts/radius in `services/content.py` PRESETS, CSS in `render._theme_css`; clinic=sky+left, bold=purple+dark+uppercase, fashion=pink+minimal+noto, waitlist=teal+dark; gallery screenshots regenerated (`scripts/gen_template_previews.py`) | — |
| 27f | Customer-site logo (Phase 4.6) | ✅ | `sites.logo_image_id` (Alembic 0014) + content-theme `logo_image_id`, ownership-checked like hero images; rendered above the hero with title alt text on content + legacy paths; editor pickers (classic + Sections theme card) | SVG upload still limited by the media pipeline (raster only) |
| 28 | Plans (Free/Pro/Business) + limits | ✅ | `bootstrap.py:16-18`, `services/plans.py` | Custom-domain gate (M3) |
| 28b | Yearly billing (Phase 4.4) | ✅ | `period` monthly/yearly on orders/sessions/subscriptions/invoices (Alembic 0014); yearly = 10× monthly (365d), derived in `services/billing.py` so the currency matrix holds; manual + SSLCommerz/Stripe checkout, webhooks, invoices, billing-page period toggle | Auto-renewal/refunds still not offered (gateway-side) |
| 29| Manual payments (bKash/Nagad/bank verify/reject) | ✅ | `routers/billing.py:68-155` | — |
| 30 | Online payments SSLCommerz/Stripe + webhooks | ✅ code / ⛔ keys | `routers/billing.py:157-340`, `money.py` | Merchant keys (owner) |
| 31 | Paddle | — | 501 stub `services/billing.py:202` | Skip unless demanded |
| 32 | Invoices (unified numbering) | ✅ | `services/invoices.py`, `models.py:259` | — |
| 33 | Subscription expiry + warnings (scheduler) | ✅ | `services/jobs.py` (DB locks, `job_runs`) | — |
| 34 | Visitor analytics per site (cookieless) | ✅ | `services/analytics.py`, editor tab | Per-page later |
| 35 | Platform analytics (MRR/churn/funnel) | ✅ | `services/dashboard.py`, admin overview | — |
| 36 | Notifications inbox + announcements | ✅ | `routers/inbox.py`, `services/notify.py` | Shop order events (M6) |
| 37 | Support tickets v2 (notes/assign/SLA/canned) | ✅ | `routers/tickets.py` | — |
| 38 | Contact form → admin inbox | ✅ | `routers/public.py`, `contact_messages` | — |
| 39 | Audit log (append-only) + CSV | ✅ | `audit_logs`, `routers/admin.py:206-246` | — |
| 40 | Activity feed / data export | ✅ | `activity_events`, `/api/me/export` | — |
| 41 | Banglish default + English + auto-translate | ✅ | `i18n.py`, `translate.py`, gates | — |
| 42 | Visual builder (drag-drop canvas) | — | form editor only | **M1 (sections UI)** |
| 43 | AI site/copy generation | ◐ | M8b flag-gated assist (`AI_PROVIDER` env): hero/section/SEO suggestions into draft via `POST /ai/suggest`, sections UI buttons, 503 when disabled, stub-tested | Full-site generation later (P3) |
| 44 | Public API keys / outbound webhooks | ◐ | Alembic 0009: scoped `X-API-Key` (read/write) on sites/products/orders endpoints, HMAC-signed webhooks (site.published, order.*, product.*) with delivery log, `#/api` developer view | Retry queue/webhook replay later |
| 45 | Docker + Caddy production | ◐ | `Dockerfile`, `docker-compose.yml`, `Caddyfile` | Full-stack smoke ⛔ (ops) |
| 46 | Responsive + dark/light + reduced motion | ✅ | `theme.css`, screenshot/gates | — |
| 47 | Tests & quality gates | ✅ | 116 tests; banglish/links/contrast scripts | Keep per-milestone |

## Summary counts
✅ 27 · ◐ 16 · ◑ 1 · — 3 · ⛔-gated items: #4 (SMTP), #19 (DNS), #20 (live DNS/TLS), #30 (keys), #45 (ops).
*(Updated after Shop-1 + M1 + M2 + variants + Shop-2/3 + M7 + M8a/M8b + M3 landed: 146 tests passing.)*
The "—" rows (#20, #22–24, #26–27, #31, #42–44) are exactly the P1/P2 build
order in `OXYCARE_COMPETITIVE_GAP_ANALYSIS.md` — nothing already-built needs replacing.
