# OxyCare BD — Design System (Phase 2, canonical)

> Canonical design-system record for the global redesign. Builds on the
> Wave-4 tokens in `frontend/assets/css/theme.css` and the prior upgrade notes
> in `docs/ui-ux-upgrade/DESIGN_SYSTEM.md` (kept as history; this file wins on
> conflicts). Every token below is read from the current CSS — no aspirational
> values. Component inventory: `COMPONENT_LIBRARY.md`.

## 1. Direction

Premium, calm SaaS: strong type hierarchy, clean grids, controlled gradients,
subtle shadows, consistent radius, light + dark, reduced-motion respected,
Banglish-first copy (আপনি form; English tech terms in Latin script).
No stock-photo dependence: visuals are SVG/CSS + live template-preview iframes.

## 2. Design tokens (actual values, `theme.css`)

### Color
| Token | Light | Dark (`[data-theme=dark]` / media) | Use |
|---|---|---|---|
| `--brand` | `#2563eb` | `#3b82f6` | Primary actions, links, focus |
| `--brand-dark` | `#1d4ed8` | `#60a5fa` | Hover/active brand |
| `--brand-soft` | `#dbeafe` | `#1e3a8a` | Active nav, selected states |
| `--bg` | `#f8fafc` | `#0b1220` | Page background |
| `--surface` / `--surface-2` | `#ffffff` / `#f1f5f9` | `#111827` / `#1f2937` | Cards / raised-inset |
| `--text` / `--muted` | `#0f172a` / `#475569` | `#e5e7eb` / `#9ca3af` | Primary / secondary text |
| `--border` | `#cbd5e1` | `#374151` | Hairlines, inputs |
| `--success/-bg` | `#15803d` / `#dcfce7` | `#4ade80` / `#052e16` | Published/verified/positive delta |
| `--warning/-bg` | `#b45309` / `#fef3c7` | `#fbbf24` / `#451a03` | Draft/pending/unpublished |
| `--danger/-bg` | `#991b1b` / `#fee2e2` | `#f87171` / `#450a0a` | Suspended/rejected/errors |
| `--info/-bg` | `#0369a1` / `#e0f2fe` | `#38bdf8` / `#082f49` | Open/info states |
| Category accents | business `#2563eb` · portfolio `#7c3aed` · shop `#059669` · landing `#ea580c` | same | Template identity only (`theme.css:212-215`) |
| `--hero-grad` | `linear-gradient(135deg,#2563eb,#1d4ed8 55%,#0ea5e9 130%)` | same | Hero surface (landing) |
| Viz palette `--viz-1..6` | Okabe–Ito `#0072B2 #E69F00 #009E73 #CC79A7 #56B4E9 #D55E00` | bright variants | Charts only — never UI chrome |

Contrast is gated: `scripts/check_contrast.py` + editor live contrast warning
(<4.5:1 on white, `editor.js:57-64`). Target WCAG AA for text.

### Typography
- Stack: `"Inter","Noto Sans Bengali","Hind Siliguri","Nirmala UI",system-ui`
  (`--font`, `theme.css:28`); fonts bundled locally as `.woff2` — no Google Fonts.
- Base 15px (compact scale v4, `theme.css:220-221`); Bengali line-height 1.7
  under `[data-style=mix]`; headings via `clamp()` in `landing.css`.
- Rules: one H1/page; section H2; card H3; letter-spacing/uppercase removed in
  Banglish style (`theme.css:71`) — Bengali script must not be force-cased.

### Spacing / radius / shadow / motion / z
| Scale | Tokens |
|---|---|
| Space | `--space-1..8` = 4/8/12/16/24/32/48/64px (compact density: 4/5/6 shrink) |
| Radius | `--radius-sm` 8 · `--radius` 12 · `--radius-lg` 20 (compact scale uses sm on cards) |
| Shadow | `--shadow-sm/shadow/shadow-lg` = `--elev-1/2/3` |
| Motion | `--motion-fast` 120ms · `--motion` 220ms; `prefers-reduced-motion` nukes animation/transition/smooth-scroll (`theme.css:143-145`) |
| Z | header 50 · drawer 60 · modal 100 · toast 120 |
| Breakpoints (usage) | 360 phone · 520 small tightening · 768 tablet · 1280 desktop (screenshot gates at all three) |
| Container | `--maxw` 1120px, fluid padding 12–16px |

## 3. Site theme tokens (product feature — M1, specified here)

Customer sites gain a stored theme (in draft JSON, then rendered as CSS vars):
`{brand, on_brand, heading_font, body_font, radius, button_style}`.
Editor "Theme" tab edits it; live contrast check blocks <4.5:1 primary text.
Platform `--cat-*` accents stay fixed (they identify *category*, not brand).

## 4. Iconography & imagery
Inline SVG stroke icons (feature badges, trust row, theme toggle) — 1.5–2px
stroke, currentColor, `aria-hidden` on decorative. No competitor icons/assets.
Hero proof = real rendered template iframes in device frames, never mock screenshots.

## 5. Motion policy
Whitelist: hover lift/color (120ms), reveal-on-scroll (landing, subtle),
skeleton shimmer (disabled w/ reduced motion), modal/toast transitions.
Prohibited: parallax/autoplay video/carousel autoplay (competitor patterns
noted in DESIGN_REFERENCE_ANALYSIS — rejected for perf + BD bandwidth).

## 6. Accessibility floor (non-negotiable)
Skip-link, `:focus-visible` 3px brand ring (`--focus-ring`), 44px targets
(32px compact sm), labelled fields (`aria-invalid`+`.field-error`), live
regions for save/toast state, `role=tablist` editor tabs, alt-text pipeline in
media, contrast gate in CI scripts, keyboard: Ctrl+S save, Esc closes modal.

## 7. Governance
Token changes go in `theme.css` only; component CSS in `panel.css`/`landing.css`;
new components register in `COMPONENT_LIBRARY.md` same-change. Visual changes
require screenshot refresh at 360/768/1280 × bn/en × light/dark.
