# OxyCare BD — Official Source Register

> Phase 0 primary-source register. Every competitor claim in
> `COMPETITOR_RESEARCH.md`, `FEATURE_COMPARISON_MATRIX.md`, and
> `DESIGN_REFERENCE_ANALYSIS.md` traces to a row here.
> Rule: official product pages / official help docs only. No blogs, no YouTube,
> no third-party comparison sites were used as evidence.

| Field | Value |
|---|---|
| Researched | 15 Dec 2026 |
| Method | Direct fetch of each official URL below; content verified on the page itself |
| Access failures (honest) | `support.wix.com/.../about-wix-studio` returned HTTP 403 to the fetcher; `framer.com/solutions/website-builder/` returned HTTP 429 on first attempt — Framer homepage (`framer.com/`) was fetched successfully instead and is the Framer evidence used. Squarespace template listing is JS-rendered; the FAQ/filter text was still readable in the fetched HTML. |

## 1. Wix Studio (wix.com — official)

| # | Official URL | What it evidence |
|---|---|---|
| W1 | https://www.wix.com/studio | Product positioning (agencies/enterprises), responsive editor, no-code animations, custom CSS, Responsive AI, design libraries, real-time collaboration, customizable client handovers, code-free CMS, live on-canvas comments, managed infrastructure (CDN, security), SEO, business solutions (eCommerce/bookings/events/portfolio/blogs) |
| W2 | https://www.wix.com/studio/features | Feature index by category: custom breakpoints, design-with-pixels, Figma plugin, Responsive AI; full-stack dev platform, APIs, Blocks apps, built-in IDE; SSR, structured data, auto sitemaps/robots; AI code/image tools; unified workspace, mobile app, on-canvas collaboration, custom roles; eCommerce/events/bookings/blog; enterprise multi-site management; multi-cloud hosting, CDN |
| W3 | https://www.wix.com/studio/design | Canvas grid (split/resize/swap cells), code-free animations/effects, pixel-to-responsive, custom CSS per breakpoint, gradient editor, reusable assets/templates/color palettes/text themes, pre-designed sections |
| W4 | https://www.wix.com/studio/cms | Collections, CSV import, connect collections to design, dynamic pages (one layout → hundreds of pages), AI collection setup, client content-only roles, Wix Data APIs, headless CMS |
| W5 | https://support.wix.com/en/article/about-wix-studio | Listed in brief; **403 to fetcher — not used as evidence** (W1 FAQ covers the same ground) |

## 2. Duda (duda.co — official)

| # | Official URL | What it evidence |
|---|---|---|
| D1 | https://www.duda.co/features | Drag-and-drop editor, edit-by-device, DudaFlex responsive sections (CSS Grid/Flexbox/snapping), global site theme (fonts/colors/buttons), reusable sections, dynamic pages, content library, client permissions, white label, REST API, team collaboration, site comments |
| D2 | https://www.duda.co/website-builder | AI Stack (generate site from prompt/file/form), AI widget builder, one-click SEO metadata + alt text, reusable elements, global design tokens, powerful CMS/connected data, white-label whole platform, Dev Mode, external collections, membership, simple (DIY) editor, Instant Sites, REST API automation, publish-faster workflow claims |
| D3 | https://www.duda.co/client-management | Client content-collection form before build, inline comments + live preview links, granular client permissions (editor → comment-only → view-only), automated client billing, scheduled analytics reports, webhooks/Zapier triggers, REST API for client/permission management, white-label login/domain/help |
| D4 | https://www.duda.co/ | Nav-level confirmation of product areas (builder, Vibe AI generation, AI Widget Builder, automation, SEO/AEO, bookings, eCommerce, white label, client management, app store, security) |

## 3. Webflow (webflow.com — official)

| # | Official URL | What it evidence |
|---|---|---|
| F1 | https://webflow.com/features | Visual CSS Grid + Flexbox, clean semantic HTML/CSS export, global swatches / variable modes (design tokens that update everywhere), reusable Symbols→Components, interactions/animations without code, responsive design, CMS collections + dynamic templates + filtering/sorting, CMS REST API, draft/publish per CMS item, client editor mode, SEO (meta, OG, sitemap, alt text), custom 404, favicon, backups/versioning, staging + production publishing, custom domains, password protection, comments |

## 4. Framer (framer.com — official)

| # | Official URL | What it evidence |
|---|---|---|
| R1 | https://www.framer.com/ | Design-agent workflow: describe → agent builds layouts/sections/components → refine on editable canvas → publish with hosting/CMS/analytics/SEO/AEO built in; CMS agent; code agent; MCP connection to external AI tools; marketplace (33,610 resources at fetch time — a count, not a promise); templates/components/plugins; branching/collaboration; localization; performance (Core Web Vitals) |
| R2 | https://www.framer.com/solutions/website-builder/ | Listed in brief; **429 on first fetch** — the homepage (R1) plus in-page links to `/solutions/ai-website-builder/`, `/solutions/landing-pages/`, `/solutions/portfolio-website/` were used instead. No claim rests solely on R2. |

## 5. Shopify (shopify.com / help.shopify.com — official)

| # | Official URL | What it evidence |
|---|---|---|
| S1 | https://www.shopify.com/products | Online Store Editor (theme + drag-and-drop sections), themes, Hydrogen headless + Oxygen hosting, checkout, catalog, POS, Shop app, channels, markets/B2B, discounts, analytics, orders/inventory, shipping, finances, Flow automation, payments/tax, App Store, Sidekick AI, AI-generated blocks, search & filtering, recommendations |
| S2 | https://www.shopify.com/online | Theme editor with sections/blocks, 800+ themes claim (vendor claim — recorded as such), AI theme generation, metafields/metaobjects, drag-and-drop layout, search/filtering, recommendations, mobile-ready, fast/accessible storefronts |
| S3 | https://help.shopify.com/en/manual/products | Product = title minimum; price, compare-at, media, variants, inventory per variant, tags, metafields, collections, bulk editor, CSV import/export, product status |
| S4 | https://help.shopify.com/en/manual/checkout-settings | Secure checkout, inventory checked at each step, hold on payment submission / release on failure, checkout form options, policies, bot protection, test orders, translated checkout |
| S5 | https://www.shopify.com/orders | Order index (filter/sort/search/tag/notes), fulfillment, smart routing, Flow automations, draft orders, editing, subscriptions, inventory (on-hand/available/committed/incoming, multi-location), shipping labels/rates, local delivery/pickup, self-serve returns, exchanges, refunds, order analytics/notifications |

## 6. WordPress.com (wordpress.com — official)

| # | Official URL | What it evidence |
|---|---|---|
| P1 | https://wordpress.com/support/plan-features/ (last reviewed 10 Dec 2026 on page) | Free tier: managed hosting, auto-updates, unlimited pages/posts/users, 1 GB storage, themes/patterns, block editor, traffic stats (7 days free), revisions/time-machine; paid plans add: custom domain, plugins (60,000+ claim), premium themes, fonts, payments, Google Analytics, real-time backups, staging, commerce tools; security (brute-force, spam, activity log) |
| P2 | https://wordpress.com/ | AI website builder + WordPress Agent + external-agent (MCP) access, managed hosting/CDN, themes by use case (business/store/portfolio/blog/restaurant…), migration tool, contact forms/newsletter built in, ownership/export messaging, plan-gated features |

## 7. Squarespace (squarespace.com — official)

| # | Official URL | What it evidence |
|---|---|---|
| Q1 | https://www.squarespace.com/templates | Template marketplace filtered by **Type** (online store, portfolio, memberships, blog, scheduling, one-page, courses, services, donations) and **Topic/industry** (art, education, fashion, fitness, food, health, local business, photography, professional services, restaurants, travel, weddings…); live template previews; Blueprint AI builder; FAQ confirming: templates = premade pages/nav/design settings, typography+color customization, no coding needed, optional custom CSS/code injection, SEO basics, fully responsive |

## 8. How to read "verified" in this research pack

- **Verified** = the feature is described on the official page fetched above.
- **Vendor claim** = numbers on the page (uptime %, speed-up %, theme counts,
  conversion claims). Recorded for context, never used as OxyCare targets.
- **Assumption / not verified** = anything not on an official page fetched here.
  Login-walled product behavior (exact editor chrome, pricing tiers) is treated
  as assumption and flagged where mentioned.
- No competitor logos, screenshots, copy, or code are reproduced in OxyCare.
  Patterns are re-implemented originally (see `DESIGN_REFERENCE_ANALYSIS.md`).
