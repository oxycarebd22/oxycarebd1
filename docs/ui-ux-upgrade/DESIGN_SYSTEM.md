# OxyCare BD — Design System (extends Wave 4 tokens)

> Base tokens live in `frontend/assets/css/theme.css` (v2). This upgrade adds a
> presentation layer in `landing.css` / `panel.css` and documented category accents.
> No existing token values are changed; dark/light behaviour stays identical.

## 1. Principles

Modern SaaS hierarchy · consistent 4px-based spacing · premium type scale · strong
contrast (WCAG gates enforced) · accessible focus (`:focus-visible` 3px brand ring) ·
responsive at 360 / 768 / 1280 · `prefers-reduced-motion` respected · Banglish-first copy
(আপনি form, English glossary terms kept in Latin).

## 2. Tokens (existing, `theme.css`)

| Token | Light | Dark |
|---|---|---|
| `--brand` / `--brand-dark` / `--brand-soft` | `#2563eb` / `#1d4ed8` / `#dbeafe` | `#3b82f6` / `#60a5fa` / `#1e3a8a` |
| `--bg` / `--surface` / `--surface-2` | `#f8fafc` / `#ffffff` / `#f1f5f9` | `#0b1220` / `#111827` / `#1f2937` |
| `--text` / `--muted` / `--border` | `#0f172a` / `#475569` / `#cbd5e1` | `#e5e7eb` / `#9ca3af` / `#374151` |
| Status | success `#15803d` · warning `#b45309` · danger `#991b1b` · info `#0369a1` (+ `-bg` tints, dark variants) | — |
| Viz palette (Okabe–Ito) | `--viz-1..6` | bright variants |
| Space | `--space-1..8` = 4/8/12/16/24/32/48/64px | compact density overrides exist |
| Radius | `--radius-sm` 8 · `--radius` 12 · `--radius-lg` 20 | — |
| Shadow | `--shadow-sm/shadow/shadow-lg` (+ `--elev-1..3` aliases) | darker alphas |
| Motion | `--motion-fast` 120ms · `--motion` 220ms; reduced-motion kills animation | — |
| Type | Inter + Noto Sans Bengali stack (`--font`), fluid `clamp()` headings | Bengali line-height 1.7 |
| Z-index | header 50 · drawer 60 · modal 100 · toast 120 | — |

## 3. Category accents (new — template identity + showcase badges)

Category identity uses the site owner's `--color` for the hero (existing behaviour) plus a
fixed accent for badges/chips/cards so categories stay distinguishable even with one color:

| Category | Accent | Identity |
|---|---|---|
| Business | `#2563eb` (blue) | Trust, services grid, why-us strip |
| Portfolio | `#7c3aed` (violet) | Personal brand, project grid, left-aligned hero |
| Shop | `#059669` (emerald) | Featured cards, offers band, product-style grid (no checkout) |
| Landing | `#ea580c` (orange) | Conversion hero, single CTA, centered narrow layout |

In generated customer sites the accent is applied via `body.tpl-<category>` scoped CSS in
`render.py`; headings, chips and CTA bands use it, body text stays neutral.

## 4. Components

Existing (reused, not reinvented): `.btn` (+ghost/danger/subtle/sm/block), `.card`,
`.badge` (+status), `.field/.input`, `.alert`, `.toast`, modal, skeleton, `.empty`,
`.tbl`, `.meter`, KPI cards, `.tabs`, `.preview-frame` (+mobile/tablet/wide), `.tpl-thumb`,
DataTable, charts (hand-written SVG), `.site-header/.site-footer`, `.skip-link`.

New in this upgrade: hero device mockups (`.device-browser`, `.device-phone`,
`.dash-card`), `.icon-badge` SVG feature icons, `.chip` filter pills, `.tpl-card`
(showcase card w/ category stripe + actions), `.steps-6` process diagram with connector,
`.trust-grid` security cards, `.preview-modal` device switcher, `.price-popular` ribbon,
theme toggle button. All built from existing tokens; no new dependencies, no raster images
(SVG/CSS only, iframes use the real rendered previews).

## 5. Motion & accessibility

Reveal-on-scroll (IntersectionObserver, JS-gated like before), hover lifts ≤2px,
`prefers-reduced-motion` disables all of it. Modal: Escape closes, focus returns to
trigger, device buttons expose `aria-pressed`. Filter chips are real `<button>`s with
`aria-pressed`; search is a labelled input filtering cards live. Minimum touch targets
44px (36px for `btn-sm` in dense panel contexts — existing rule).

## 6. Theming

Light/dark via `data-theme` (existing) + `prefers-color-scheme`. Landing gains a persisted
toggle (`localStorage oxy_theme`, same `data-theme` mechanism the panel settings use);
initial value respects OS preference. Generated customer sites already follow
`color-scheme: light dark`.
