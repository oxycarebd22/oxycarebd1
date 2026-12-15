# OxyCare BD — Design Reference Analysis

> What the official product pages (register W1–W4, D1–D4, F1, R1, S1–S5,
> P1–P2, Q1) teach about **visual and interaction design** — patterns to adopt
> *in original form*, never assets/branding to copy. Visual references below
> are described from the fetched pages (headlines, section order, UI
> screenshots alt-text) — no competitor images are stored in this repo.

## 1. Shared visual grammar (all seven)

| Pattern | Evidence (official) | What it looks like | Adopt for OxyCare as |
|---|---|---|---|
| Hero = product proof, not decoration | Wix/Framer/Duda heroes show the *editor canvas itself*; Shopify heroes show real storefronts; Squarespace shows template thumbnails | Big type left, live product visual right; video/iframe of the real editor | Landing hero already uses live template iframes (`landing.html:59-76`) — keep; add editor screenshot-style panel w/ device frames |
| Type hierarchy does the selling | Every competitor hero: 1 headline, 1 subhead, 2 CTAs max, trust row beneath | Tight, confident, generous whitespace | Keep hero/badge/lead/CTA/trust-row structure; enforce one primary CTA per viewport |
| Section rhythm + alternating bands | W1/W2/D2/F1 pages alternate white/feature-grid/showcase bands; Squarespace alternates gallery + AI banner | Predictable scroll story: promise → proof → features → templates → pricing → FAQ → CTA | OxyCare landing already follows this (`#how #features #templates #pricing #security #faq`) — preserve order, polish tokens |
| Cards with icon + title + one line | Duda feature index, Webflow feature list, Squarespace solutions grid | Scannable; icon chips tinted per category | `.icon-badge` + category tints (business blue, portfolio violet, shop emerald, landing orange — `theme.css:212-215`) |
| Gallery-first template picking | Squarespace Q1: filter rail (Type/Topic/favorites) + thumbnail grid + live preview; Framer marketplace tabs; Shopify theme cards | Preview is the product; filters are secondary | Landing `#templates` filter chips + search + count (`landing.html:139-150`) ✓; grow to Type×Topic when >4 templates |
| Device frames as proof | Wix shows desktop/tablet/mobile captures (`mobile.jpg/tablet.jpg/desktop.jpg` on W1); Duda "Edit by Device" | Same site, three frames = responsive promise made visual | Editor device toggle ✓; landing hero phone frame ✓ — reuse component |
| Dark UI for pro tools, light for marketing | Webflow/Framer editors are dark; marketing pages light (or OS-aware) | Contrast signals "work surface" vs "brochure" | Panel supports both themes ✓ (`[data-theme]`); keep marketing light-default |

## 2. Editor UX patterns (the part OxyCare must grow into)

| Pattern | Source | Anatomy | OxyCare translation |
|---|---|---|---|
| Canvas + left library + right inspector | Wix Studio (W3), Webflow (F1), Framer (R1) | Center canvas (the site), left add/elements, right style/settings for selection | Visual Editor v2: left = sections list (add/reorder/hide), center = live preview iframe, right = selected section fields. Reuses existing preview-token endpoint |
| Global styles panel | Wix design libraries (W3), Duda Site Theme (D1), Webflow swatches (F1) | Named tokens; change propagates instantly | "Theme" tab in editor: brand color, heading/body font choice, button style — stored in draft, rendered by `render.py` |
| Breakpoint/device switch as mode | Duda Edit-by-Device (D1), Wix custom breakpoints (W2) | Toolbar toggle; canvas resizes; overrides accumulate per device | Phase 1: preview widths only (have it). Phase 2: per-breakpoint section visibility/spacing overrides in draft JSON |
| Content/design separation | Wix CMS (W4), Webflow editor mode (F1), Duda connected data (D2) | "Edit content" surface w/o layout tools; client-safe | Content-mode role (P2); until then, editor form *is* the content surface — label sections by content, not parameters |
| Publish safety theatre (good kind) | Webflow staging (F1), Duda preview links (D3), Framer publish (R1) | Preview link ≠ live; publish is explicit; versions visible | Already OxyCare's model: draft ≠ live, preview tokens, versions+rollback (`editor.js` tabs). Surface "Live since / view live / rollback" more prominently |
| AI prompt beside canvas | Framer agent (R1), Duda AI Stack (D2), Shopify AI blocks (S2) | Prompt box; generated result lands *in* the project, editable, undoable | OxyCare (P2/P3, flag): "Suggest text" per section → inserts into draft → user reviews. Never auto-publish |
| Comments anchored to canvas | Wix live comments (W1), Duda site comments (D1/D3) | Pin on element → thread → resolve | P3; interim = support tickets (platform-level, exists) |
| Empty states that teach | All (dashboard "create your first site" patterns) | Illustration/icon + one action + secondary "see templates" | `.empty` component exists (`theme.css:141`); ensure every list view (sites/media/tickets) uses it with a CTA |

## 3. Commerce UX patterns (Shopify benchmark, BD-adapted)

| Pattern | Source | Anatomy | OxyCare translation |
|---|---|---|---|
| Product admin = list + form + status | S3 | Table w/ status dots; detail form: media, price, compare-at, variants, stock, tags | Shop-1 products table (status draft/active/archived), form mirroring fields SMBs understand; no metafields v1 |
| Inventory as a number with meaning | S5 | On-hand / available / committed / incoming — never one vague count | Shop-1: `stock_qty` + status; "out of stock" hides price CTA on storefront. Variants split stock in Shop-2 |
| Checkout separate from storefront | S4 | Cart review → contact/delivery → payment; inventory re-checked per step; specific errors | Shop-3: cart drawer → checkout form (name/phone/address or pickup) → pay via existing gateways/manual. Errors name the item |
| Orders as an inbox | S5 | Filterable order list, status pipeline, notes, notifications to buyer | Shop-3: orders inbox (pending→confirmed→delivered/cancelled), buyer notified in-app/email |
| Post-purchase trust | S5 returns/refunds/exchanges | Self-serve returns, visible policy at checkout | BD subset: return policy text field on checkout; returns handled as order status + note (P3) |

## 4. Dashboard/admin patterns

- **One workspace, project-first lists** (Wix agency workspace W2, Duda
  dashboard D2): sites as cards w/ status pill, domain, last publish — OxyCare
  sites view ✓ direction; add search/filter when >10 sites.
- **KPI cards + sparklines over data dumps** (all): OxyCare overview KPI cards
  + hand-rolled SVG charts (`charts.js`) ✓; keep colour-blind-safe palette
  (`--viz-*`, Okabe–Ito, `theme.css:174`).
- **Tables with pagination envelope, CSV escape hatches** (Webflow CMS export
  F1, WordPress import/export P1): OxyCare admin exports ✓.
- **Role-scoped nav** (Duda client permissions D3): nav items hide by role;
  OxyCare panel routes are role-gated in `routes.json` ✓.

## 5. What *not* to copy (deliberate OxyCare divergences)

| Competitor pattern | Why OxyCare differs |
|---|---|
| Pro dark editor w/ full CSS control (Webflow, Wix custom CSS) | Audience is BD SMB owners, not designers; guardrails > power. No custom CSS/code injection (Squarespace makes it optional — OxyCare: omit) |
| Plugin/app marketplaces | Support/security surface OxyCare can't honour yet; webhooks/API instead |
| Real-time multiplayer canvas | Cost/complexity vs solo-owner reality; versions+comments-lite first |
| 800+ themes / 33k marketplace items (vendor claims) | Supply follows demand; 8–12 excellent first-party templates first |
| Headless/API-first builds (Shopify Hydrogen, Wix headless) | OxyCare *is* the host+editor; API = integration surface (P2), not a second product |
| Enterprise multi-site governance | No enterprise customers yet; folders/tags suffice |

## 6. Visual references consulted (official pages only)

Wix Studio home/features/design/CMS (editor canvas, grid, libraries, CMS
panels described in W1–W4) · Duda features index + builder + client-management
(device editing, theme, comments, white-label described in D1–D3) · Webflow
features (designer canvas, components, CMS described in F1) · Framer home
(agent/canvas/CMS described in R1) · Shopify online/products/orders (theme
editor, product form, orders inbox in S1–S5) · WordPress.com home + plan
features (themes, stats, agent in P1–P2) · Squarespace templates (Type×Topic
gallery in Q1). No images were downloaded into this repository.
