# OxyCare BD — Component Inventory (pre-upgrade baseline)

## Shared (`frontend/assets/css/theme.css`, `assets/js/ui.js`)

Buttons (primary/ghost/danger/subtle/sm/block) · cards · badges (success/warning/danger/info) ·
form fields + validation states · alerts · toasts · confirm modal (focus trap, Escape) ·
skeleton loaders · empty states · data tables · progress meters · KPI cards · tabs ·
header/footer shells · skip-link · dark/light themes · compact density · Okabe–Ito viz palette.

## Panel components (`frontend/assets/js/panel/components.js`, `charts.js`)

`h()` safe builder · `badge/statusPill` · `field/textInput/selectInput/button/iconButton` ·
`pageHeader` · `kpiCard` · `meterBar` · modals (`openModal/promptModal/confirmDialog`) ·
`toast` · `createDataTable` (sort/page/select/bulk) · SVG line/bar/sparkline/donut charts ·
onboarding ring + checklist · drawer · command palette · dropzone media grid.

## Panel views (11)

Overview (KPIs, sparklines, top site, activity, quick actions, onboarding) · Sites (create
form + cards + trash/restore) · Editor (draft autosave, live preview, device toggle,
template gallery iframes, analytics/versions/settings tabs, contrast check) · Media
(upload pipeline UI, grid/list, alt text, bulk) · Billing (plans, manual orders, gateway
checkout, invoices) · Support (tickets v2) · Notifications · Settings · Security (2FA,
sessions) · Staff queue · Admin (users, plans, payments, analytics, audit, announcements,
system health, reconciliation).

## Public pages

Landing (hero, steps, features, template iframes, pricing cards+compare table, FAQ, CTA) ·
About/Contact/Terms/Privacy/Refund/Cookies/404 · styleguide (dev only) · sitemap/robots.

## Generated customer-site templates (`backend/app/render.py`)

Shared head (inline CSS, OG tags, dark-mode media) + 4 body builders:
`business` (hero, services, about, contact) · `portfolio` (hero, projects, about) ·
`shop` (hero, features×3, CTA band) · `landing` (hero+CTA, about). All strings escaped;
color validated `#RRGGBB`; hero image `/media/<public_id>`; bilingual via `resolve_content`.

## Gaps this upgrade fills

Graphical hero (device mockups with **real** preview iframes, dashboard preview card,
inline SVG icons/illustrations) · template filter/search + preview modal with device sizes ·
dedicated `/templates` gallery page · per-category visual identity (accent + layout) ·
richer distinct template sections · theme toggle on landing · create-form live template
preview · editor gallery badges/active-state polish · 6-step visual process · security
capability cards (real features only).
