# OxyCare BD — Global Competitor Research

> Phase 0 deliverable. Primary sources only — see `OFFICIAL_SOURCE_REGISTER.md`
> (S1–S5, W1–W4, D1–D4, F1, R1, P1–P2, Q1) for the URL behind every claim.
> "Verified" = described on an official page fetched 15 Dec 2026.
> Vendor marketing numbers are labelled as such and are **not** OxyCare goals.
> Nothing here copies competitor branding or code; capabilities are inspiration
> for an original OxyCare implementation.

## Executive summary (what the market converged on)

All seven platforms, independently, ship the same skeleton:

1. **Pick a starting point** — template marketplace filtered by type/industry,
   or an AI prompt/flow (Wix, Duda, Framer, Shopify, Squarespace, WordPress.com).
2. **Visual editor on a canvas** — sections/blocks, global styles/tokens,
   responsive controls per breakpoint (Wix Studio, Duda, Webflow, Framer, Shopify).
3. **Content layer separate from design** — CMS collections/dynamic pages
   (Wix, Duda, Webflow, Framer, WordPress posts/pages) so clients edit content
   without breaking design.
4. **Permissions spectrum** — owner → designer → content editor → commenter →
   viewer (Wix custom roles, Duda client permissions, Webflow editor mode).
5. **Publish = managed hosting** — staging vs production, backups/versions,
   custom domain + SSL, CDN (all seven).
6. **Commerce is a module, not the core** — except Shopify, where commerce *is*
   the platform (products/variants/inventory/cart/checkout/orders/returns).
7. **SEO built into defaults** — meta/OG templates, sitemaps, alt text,
   structured data (Wix, Duda, Webflow, Framer, WordPress.com, Squarespace FAQ).

OxyCare already has #5 (publish+versions+backups), a slice of #1 (4 templates),
#6-as-subscription-billing, and role-based staff/admin. It lacks the editor
depth of #2, the content layer of #3, multi-user site roles of #4, and a real
Shop module. That is the gap this programme closes, in that order.

---

## 1. Wix Studio — agency-grade visual builder + CMS + business solutions

Evidence: W1, W2, W3, W4. Positioning: professionals/agencies building client
sites at scale (distinct from Wix's self-serve builder).

| Feature (official name) | What it does | UX / design pattern | OxyCare module | OxyCare status today | Recommendation | Complexity | Priority |
|---|---|---|---|---|---|---|---|
| Responsive editor / custom breakpoints | Design desktop→mobile; pixel design auto-converted to responsive units; Responsive AI one-click | Canvas-first; device is a mode, not a resize hack | Editor | Partial: device preview toggle only (`editor.js:68-84`) | Per-breakpoint section settings in Phase "Visual Editor v2" | High | P1 |
| Section grid & stack / Flexbox controls | Grid cells split/resize/swap on canvas; flex layouts | Direct manipulation on canvas | Editor + renderer | Not implemented (fixed template layouts) | Section model first, grid controls later | High | P1/P2 |
| Global styles / design tokens | Text themes, color palettes saved & reused; global updates hit every instance | "Change once, update everywhere" | Theme system | Partial: one `color` per site; platform tokens exist in `theme.css` | Site theme tokens (color ramp, fonts) in draft JSON | Medium | P1 |
| Reusable assets / components / design libraries | Save sections, components, templates, palettes; share with team | Library panel beside canvas | Editor | Not implemented | Saved sections library after section model | High | P2 |
| Code-free CMS + dynamic pages | Collections (CSV import), connect to design, one layout → many dynamic pages w/ own URL/SEO | Content dashboard separate from editor | CMS | Not implemented (single-page sites) | Collections-lite: pages + repeatable items (services/projects/products) | High | P1 |
| AI features | Responsive AI, AI image creator/editor, AI code assistant, Visual Sitemap + wireframe generator | AI acts on the canvas/project, user keeps control | AI assistant | Not implemented (`TRANSLATE_PROVIDER=none` default; translation ≠ generation) | AI copy/layout assist behind a feature flag, provider-agnostic | High | P2 |
| Agency workspace / multi-site management | One workspace: sites, subscriptions, tickets; folders; mobile app | Dashboard of projects, not settings pages | Dashboard | Partial: sites list + overview exist | Folders/tags + bulk actions later; P3 | Medium | P2 |
| Team collaboration + custom roles | Real-time co-editing, on-canvas comments, role-based permissions | Presence + comments anchored to canvas | Collaboration | Not implemented (single owner per site) | Site members + roles; comments-lite via tickets model reuse | High | P2/P3 |
| Client handover / client kits | Restricted client access, resource kit, "content mode" | Client sees content tools, not design tools | Permissions | Not implemented | Content-editor role (see Webflow/Duda pattern) | Medium | P2 |
| E-commerce + business solutions | Stores, bookings, events, blogs as native solutions | Module toggles per site | Shop module | Presentation-only (`render.py:263`) | Build Shop-1..3 (see gap analysis) | High | P1 |
| SEO tools | Meta/OG editing, structured data, auto sitemap+robots, SSR | Defaults correct; overrides per page | Publishing/SEO | Partial: OG tags + platform sitemap/robots; no per-site SEO fields | Per-site/page SEO fields + generated sitemap entries | Medium | P1 |
| Hosting/publishing infra | Multi-cloud, CDN, 99.9x% uptime (vendor claim) | Invisible to user | Infra | Partial: single-process + Docker/Caddy skeleton | Keep single-VPS honest scope; document limits | Medium | P1 (ops) |

## 2. Duda — agency/client-workflow builder, white-label ready

Evidence: D1, D2, D3, D4.

| Feature | What it does | UX pattern | OxyCare module | Status | Recommendation | Complexity | Priority |
|---|---|---|---|---|---|---|---|
| Drag-and-drop editor + Edit by Device | Per-device customization of every element | Device switcher is first-class | Editor | Partial (preview-only device toggle) | True per-breakpoint overrides in Visual Editor v2 | High | P1 |
| DudaFlex responsive sections (Grid/Flexbox/snapping) | Responsive sections without breakpoints-by-hand | Sections are the unit of design | Sections | Not implemented | Section model = OxyCare's core v2 work | High | P1 |
| Global/Site Theme | One source of truth: fonts, colors, buttons, backgrounds site-wide | Theme panel, instant propagation | Theme | Partial (single color) | Site theme object in draft | Medium | P1 |
| Templates & reusable sections | Dozens of templates; save sections for reuse by team | Template picker at creation; library in editor | Templates | Partial: 4 fixed templates, preview iframes | Grow to category×variant templates (2–3 per category) before a marketplace | Medium | P1 |
| Dynamic Pages + Content Library | DB-driven pages at scale; central content (business info) reused everywhere | Edit content once → everywhere | CMS | Not implemented | Collections-lite (above) | High | P1 |
| AI Stack (Vibe, AI Widget Builder, SEO one-click) | Generate whole site/copy/widgets from prompt/file/form; auto meta+alt text | AI start, human refine | AI | Not implemented | Assisted creation flow (flag-gated) | High | P2/P3 |
| Client management | Content-collection form pre-build, inline comments, live preview links, granular permissions, automated client billing + scheduled analytics emails, webhooks | Client loop inside the product | Clients/permissions | Partial: tickets exist for *platform* support, not per-site client work | Site-level members + comments; client billing stays OxyCare subscription | High | P2 |
| White label | Whole platform re-branded: logo, domain, login, help | Partner brand invisible platform | Platform | Not implemented (single brand by design) | Skip until reseller demand proven (roadmap Step 13 rule) | High | P3 |
| REST API + automation | Programmatic site creation, client/permission management, webhooks/Zapier | API as product surface | API | Partial: internal REST API exists; no public API keys/webhooks | API keys + outbound webhooks after Shop/orders | Medium | P2 |
| Simple Editor (DIY) for clients | Curated simplified editing for non-designers | Two editor tiers: pro vs simple | Editor | Not implemented | "Content mode" = simple tier (P2) | Medium | P2 |

## 3. Webflow — visual development (design = code)

Evidence: F1.

| Feature | What it does | UX pattern | OxyCare module | Status | Recommendation | Complexity | Priority |
|---|---|---|---|---|---|---|---|
| Visual development (Grid/Flexbox, clean HTML/CSS) | Design choices become semantic HTML/CSS; exportable code | Designer canvas with style panel (pro tool) | Editor/renderer | Partial: renderer emits clean, escaped HTML (`render.py`) but layouts are fixed templates | Keep OxyCare non-code (BD SMB audience); borrow section/layout rigor, not the pro panel | High | P1 (rigor) |
| Components (reusable Symbols) | Edit once, update everywhere | Component instances | Sections | Not implemented | Reusable section instances after section model | High | P2 |
| Global swatches / variable modes | Named color/type variables; modes switch values per context/device | Tokens panel | Theme/tokens | Partial: platform CSS tokens; per-site only `color` | Site tokens (see Wix/Duda rows) | Medium | P1 |
| CMS collections + dynamic templates | Custom fields, dynamic pages, filter/sort, draft items, publish item without full publish | Collection list + template page | CMS/publishing | Not implemented | Collections-lite; per-item publish later | High | P1/P2 |
| CMS API + Zapier | CRUD collection items programmatically | API-first content | API | Not implemented | Public API keys (P2) | Medium | P2 |
| Interactions/animations w/o code | Scroll/hover/click interactions, 3D transforms | Timeline-style panel | Motion | Not implemented (CSS transitions only) | Preset micro-animations w/ reduced-motion respect; no timeline editor | Medium | P2 |
| Client editor mode | Client edits text/images on live site, design locked | "Edit mode" ≠ Designer | Permissions | Not implemented | Content-editor role | Medium | P2 |
| SEO controls | Per-page meta/OG, sitemap auto, alt text, hreflang | Settings per page | SEO | Partial | Per-page SEO fields (P1) | Medium | P1 |
| Hosting/publishing | Staging (webflow.io) + production, backups/versioning, custom domain, password pages, 301 redirects | Publish is boring-safe | Publishing | Partial: versions/rollback ✓; staging ✗; custom domain flag-only | Preview-token staging exists ✓; add custom domains (P1) | Medium | P1 |
| Comments | On-canvas feedback with notifications | Anchored comments | Collaboration | Not implemented | Later (P3) | High | P3 |

## 4. Framer — AI-first canvas, modern landing/portfolio speed

Evidence: R1 (homepage; builder page was rate-limited — see register).

| Feature | What it does | UX pattern | OxyCare module | Status | Recommendation | Complexity | Priority |
|---|---|---|---|---|---|---|---|
| AI design agent on canvas | Prompt → layouts/sections/components generated in place, still editable | Chat/prompt beside canvas; agent edits the real project | AI + Editor | Not implemented | Optional assist: generate section copy/layout suggestions into draft, never auto-publish | High | P2/P3 |
| Editable canvas + breakpoints | Refine type/components/breakpoints/effects after generation | Canvas is source of truth | Editor | Partial: form editor + live preview | Visual Editor v2 (sections list + canvas preview) | High | P1 |
| CMS agent + CMS | Agent organizes CMS; content synced to canvas | Content ops automated | CMS | Not implemented | Collections-lite w/ manual-first UX | High | P1 |
| SEO/AEO + analytics built in | Page SEO settings, social preview, analytics, A/B testing, performance budget | Publish panel checks | SEO/analytics | Partial: OG + cookieless analytics ✓; A/B ✗ | SEO fields (P1); skip A/B until traffic exists | Medium | P1/P2 |
| Collaboration + branching | Multiplayer, branches, comments | Git-like for designers | Collaboration | Not implemented | Versions/rollback already give safety; branching P3 | High | P3 |
| Marketplace | Templates/components/plugins/vectors from community (vendor count 33,610 at fetch) | Browse → preview → clone | Templates | Not implemented (4 first-party templates) | First-party template growth first; marketplace only with supply | Medium | P2/P3 |
| Hosting/publishing | One-click publish, custom domains, localization | Publish button = done | Publishing | Partial | Custom domains P1 | Medium | P1 |

## 5. Shopify — commerce depth benchmark for the Shop module

Evidence: S1–S5. Shopify is not a general website builder competitor for
Business/Portfolio/Landing; it is the reference implementation for Shop.

| Feature | What it does | UX pattern | OxyCare module | Status | Recommendation | Complexity | Priority |
|---|---|---|---|---|---|---|---|
| Product catalog | Title+price minimum; media, variants, compare-at, tags, metafields, status | Admin list + detail form; bulk editor; CSV in/out | Shop | Not implemented | Shop-1: products CRUD (title, price BDT/USD, media, status, stock qty) | Medium | P1 |
| Variants + inventory | Stock per variant/location; on-hand/available/committed/incoming; low-stock signals | Inventory is a first-class counter, never a guess | Shop | Not implemented | Shop-1: single-location stock counter; variants in Shop-2 | Medium | P1/P2 |
| Collections | Group products; power menus + storefront sections | Tag-like grouping, manual/smart | Shop | Not implemented | Shop-2 collections (manual) | Medium | P2 |
| Search & discovery | Storefront search, filtering, recommendations | Search box is a feature, findings… | Storefront | Not implemented | Shop-3 once catalog exists | Medium | P2 |
| Cart + checkout | Cart → secure checkout; per-step inventory check; hold on payment submit; bot protection; test orders | Checkout separate from storefront; errors specific | Storefront | Not implemented | Shop-3: cart+manual/online checkout reusing OxyCare gateways | High | P2 |
| Orders | Index w/ filter/sort/search/tags/notes; fulfillment, draft orders, editing, notifications | Orders admin is an inbox | Shop admin | Not implemented | Shop-3 orders inbox (status machine) | High | P2 |
| Shipping/returns/refunds | Rates/labels, local delivery/pickup, self-serve returns, exchanges, refunds | Post-purchase is part of product | Shop | Not implemented | BD-realistic subset: delivery charge field + pickup; returns as status+note (no labels) | High | P3 |
| Discounts | Codes/automatic discounts | First-class objects | Shop | Not implemented | Shop-4 if merchants ask | Medium | P3 |
| Customer accounts | Accounts, order history | Optional at checkout | Shop | Not implemented | Guest checkout first (BD market) | Medium | P3 |
| Commerce analytics | Sales/orders/inventory reports | Dashboard cards + reports | Analytics | Partial: visitor analytics only | Shop analytics after orders | Medium | P2/P3 |
| Themes/editor/extensions | Theme editor w/ sections, Liquid/headless, 16,000+ apps (vendor claim) | Editor everyone can use; dev escape hatch | Platform | Partial (fixed templates) | OxyCare stays no-code for SMB; sections editor ≈ theme editor | High | P1/P2 |

## 6. WordPress.com — content/publishing depth + plugin ecosystem

Evidence: P1, P2.

| Feature | What it does | UX pattern | OxyCare module | Status | Recommendation | Complexity | Priority |
|---|---|---|---|---|---|---|---|
| Block editor + unlimited pages/posts | Compose pages/posts from blocks; publish independent items | Content-first editor | CMS/pages | Not implemented (single-page sites) | Multi-page sites (P1) — OxyCare's simplest high-value content step | High | P1 |
| Themes + patterns | Theme = design system; patterns = reusable blocks | Switch theme without losing content | Templates | Partial: 4 locked layouts | Decouple content from layout via sections (P1) | High | P1 |
| Roles/permissions | Invite users w/ roles (admin/editor/author/contributor…) | Invite-by-email, least privilege | Permissions | Partial: platform roles only, no per-site invites | Site members (P2) | Medium | P2 |
| Plugins (paid plans) | Install 60,000+ plugins (vendor claim) | Capability = install | Platform | Not implemented (by design — security) | **Reject for OxyCare SMB scope**; integrations via webhooks/API instead | — | — |
| Managed hosting + maintenance | Auto-updates, CDN, backups, staging (higher plans), activity log | Invisible ops | Infra | Partial | Keep VPS ops docs honest; activity log exists ✓ (`activity_events`) | Medium | P1 (ops) |
| Stats | Traffic stats (7d free → all-time paid) | Simple stats page | Analytics | Implemented-ish: cookieless, richer than WP-free | Keep; add per-page later | Low | P2 |
| SEO tools | Titles/meta, verification, structured data, llms.txt | Settings + defaults | SEO | Partial | SEO fields P1 | Medium | P1 |
| Revisions ("time machine") | Roll back pages/posts | Version history per item | Publishing | Implemented for sites (versions+rollback) | Extend to pages when pages land | Low | P1 |
| AI builder/agent + MCP | Chat-built sites; external agents via MCP (new) | Conversation → site | AI | Not implemented | Watch; OxyCare AI assist (P3) only behind flags | High | P3 |

## 7. Squarespace — template marketplace + vertical polish

Evidence: Q1.

| Feature | What it does | UX pattern | OxyCare module | Status | Recommendation | Complexity | Priority |
|---|---|---|---|---|---|---|---|
| Template marketplace by Type + Topic | Filter online-store/portfolio/membership/blog/scheduling/one-page/courses/services × industry topics | Gallery w/ live preview; type-first filtering | Templates | Partial: filter chips per category + search on landing; 1 template/category | 2–3 templates/category, filter Type×Topic (BD topics: coaching, clinic, restaurant, fashion…) | Medium | P1 |
| Blueprint AI builder | Guided AI: needs → structure/content/style suggestions | Interview → tailored starter | Onboarding/AI | Not implemented | "Create wizard": category → preset content → template (non-AI first, AI optional) | Medium | P1 wizard / P3 AI |
| Customization w/o code (+optional CSS) | Typography, palettes, layouts, imagery; CSS/code injection optional | Style panel, guardrails | Theme | Partial: color only | Theme tokens P1; **no custom CSS/code injection** for SMB safety | Medium | P1 |
| Business add-ons | Scheduling, courses, memberships, donations, invoicing, email/SMS campaigns | Modules on one platform | Modules | Not implemented | Reject most; orders/invoicing-lite only via Shop | — | P3 |
| Responsive + SEO defaults | Every template mobile-optimized; clean structure | Defaults correct | Templates | Implemented-ish (responsive renderer ✓) | Keep as non-negotiable | Low | — |

## Cross-cutting conclusions

1. **Sections are the unit.** Every serious builder designs in sections/blocks
   with global tokens and per-breakpoint behaviour. OxyCare's fixed templates
   are the ceiling today; the section model is the unlock for editor, CMS,
   templates, and Shop storefront alike. → Phase "Content Model v2".
2. **Content ≠ design.** Clients must be able to change words/pictures without
   touching layout (Wix CMS, Webflow editor, Duda connected data). OxyCare's
   draft JSON is the right seed; formalize it into pages+sections+items.
3. **Permissions are a spectrum, not a role enum.** Viewer/commenter/content/
   designer/owner per site. OxyCare needs site members before agencies arrive.
4. **Publish must stay boring-safe.** Staging preview (have it: preview tokens),
   versions/rollback (have it), backups (have it), custom domains (P1 gap).
5. **Commerce depth is Shopify's moat; copy the workflow, not the scale.**
   Products → variants/stock → collections → cart/checkout → orders →
   fulfillment status. BD subset first (manual payment + pickup/delivery fee).
6. **AI is an assist layer everywhere, a product nowhere (for SMB).**
   Generate-into-draft, user reviews, nothing auto-publishes. Flag-gated.
7. **Marketplaces need supply.** 4 → 8–12 first-party templates beats an empty
   marketplace. Squarespace's Type×Topic filtering is the UX to adopt now.

See `FEATURE_COMPARISON_MATRIX.md` for the capability grid,
`DESIGN_REFERENCE_ANALYSIS.md` for visual/UX patterns, and
`OXYCARE_COMPETITIVE_GAP_ANALYSIS.md` for the prioritized build order.
