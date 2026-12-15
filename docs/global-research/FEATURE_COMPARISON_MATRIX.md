# OxyCare BD — Feature Comparison Matrix

> Rows = capabilities. Columns = competitors (verified on official pages,
> 15 Dec 2026 — see `OFFICIAL_SOURCE_REGISTER.md`) + OxyCare BD today
> (code-verified 15 Dec 2026 — see `docs/implementation/EXISTING_SYSTEM_AUDIT.md`).
>
> Legend: ✓ present · ◐ partial/limited · — absent · (claim) vendor marketing
> number, not independently verified. Blank competitor cells mean "not claimed
> on the official pages fetched" — not "does not exist anywhere".

| Capability | Wix Studio | Duda | Webflow | Framer | Shopify | WordPress.com | Squarespace | **OxyCare today** |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Visual canvas editor (drag/drop sections) | ✓ | ✓ | ✓ | ✓ | ◐ sections | ◐ blocks | ◐ sections | — form editor |
| Per-breakpoint / per-device editing | ✓ | ✓ | ✓ | ✓ | ◐ | ◐ responsive | ◐ responsive | ◐ preview toggle only |
| Grid/Flexbox layout controls | ✓ | ✓ | ✓ | ✓ | — | — | — | — fixed layouts |
| Global design tokens (colors/type site-wide) | ✓ | ✓ | ✓ | ✓ | ✓ theme | ✓ theme | ✓ palettes | ◐ 1 color/site |
| Reusable components/sections library | ✓ | ✓ | ✓ components | ✓ | ✓ blocks | ◐ patterns | ◐ | — |
| Template gallery w/ live preview | ✓ | ✓ | ✓ | ✓ | ✓ themes | ✓ themes | ✓ | ✓ 4, iframe previews |
| Template filters by type/industry | ◐ | ◐ | ◐ | ◐ | ✓ | ✓ use-case | ✓ Type×Topic | ◐ category chips+search |
| AI site/section generation | ✓ assist | ✓ Vibe | ◐ AI | ✓ agent | ✓ AI blocks | ✓ AI builder | ✓ Blueprint | — |
| AI copy/image assist | ✓ | ✓ | ◐ | ✓ | ✓ Sidekick | ✓ | ◐ | — (translation only) |
| CMS collections + dynamic pages | ✓ | ✓ | ✓ | ✓ | ◐ metafields | ◐ posts/pages | ◐ blog/etc | — |
| Multi-page sites | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | — single-page |
| Blog | ✓ | ✓ | ◐ CMS | ◐ CMS | ◐ blog | ✓ | ✓ | — |
| Client/content-editor mode (no design access) | ✓ | ✓ | ✓ | ◐ | ◐ | ✓ roles | ◐ | — |
| Team roles per site / invites | ✓ custom | ✓ granular | ✓ | ✓ | ✓ staff | ✓ roles | ◐ | — owner only |
| Real-time co-editing / on-canvas comments | ✓ | ◐ comments | ◐ comments | ✓ | — | — | — | — |
| White-label platform | — partner | ✓ | ◐ branding | — | — | — agency | — Circle | — |
| Public REST API | ✓ | ✓ | ✓ CMS API | ◐ MCP | ✓ | ✓ | ◐ | ◐ internal only |
| Webhooks/automation | ◐ | ✓ | ◐ | ◐ automations | ✓ Flow | ◐ | ◐ | — |
| App/plugin marketplace | ✓ apps | ✓ app store | ✓ apps | ◐ plugins | ✓ 16k (claim) | ✓ 60k (claim) | ◐ extensions | — |
| E-commerce: products/variants/inventory | ✓ | ✓ | ✓ | — | ✓✓ | ◐ WooCommerce | ✓ | — presentation only |
| Cart + checkout | ✓ | ✓ | ✓ | — | ✓✓ | ◐ | ✓ | — |
| Orders/fulfillment/returns | ◐ | ◐ | ◐ | — | ✓✓ | ◐ | ◐ | — |
| Discounts | ✓ | ◐ | ◐ | — | ✓ | ◐ | ✓ | — |
| Bookings/scheduling | ✓ | ✓ | — | — | ◐ apps | ◐ plugins | ✓ | — |
| SEO: per-page meta/OG/sitemap/alt/structured | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ basics | ◐ OG only |
| Analytics (visitor) | ✓ | ✓ | ✓ Analyze | ✓ | ✓ commerce | ✓ stats | ✓ | ✓ cookieless |
| Publishing: staging/preview | ✓ | ✓ preview links | ✓ staging | ✓ branches | ✓ draft themes | ◐ staging (paid) | ◐ | ✓ preview tokens |
| Versions/backups/rollback | ✓ | ◐ | ✓ | ✓ branching | ✓ | ✓ revisions | ◐ | ✓ site versions |
| Custom domains + SSL | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ paid | ✓ | — flag only |
| Subdomain hosting | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ path + subdomain flag |
| Subscription billing (platform's own) | ✓ | ✓ client billing | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ manual+SSLCommerz+Stripe |
| Invoices | ✓ | ◐ client billing | — | — | ✓ | ✓ | ✓ | ✓ unified OXY- numbers |
| Support tickets (platform support) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ tickets v2 + SLA |
| Accessibility tooling (checker etc.) | ◐ | ✓ page | ✓ statement | ◐ | ◐ | ◐ | ◐ | ◐ contrast/links gates |
| Localization (site in many languages) | ✓ | ✓ | ✓ | ✓ locales | ✓ markets | ✓ | ◐ | ◐ bn-mix/en + auto-translate cache |

## How to read the OxyCare column

OxyCare's column is **not** behind on platform operations (auth, billing,
invoices, tickets, notifications, versions, analytics, security — rows where
SMB SaaS platforms live or die). It is behind on **site-building depth**:
canvas/sections, CMS/pages, per-site teams, commerce, custom domains, SEO
controls. That is exactly the order of the roadmap in
`OXYCARE_COMPETITIVE_GAP_ANALYSIS.md`:

P1: sections+pages content model → theme tokens → templates×3/category →
custom domains → per-page SEO → **Shop-1 products**.
P2: site members/content-mode → Shop-2/3 (collections, cart, orders) →
public API/webhooks → AI assist (flag).
P3: real-time collaboration, marketplace, white-label, bookings — only on demand.
