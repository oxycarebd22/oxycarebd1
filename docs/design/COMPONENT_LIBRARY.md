# OxyCare BD — Component Library (Phase 2 inventory)

> Grounded in current code: CSS in `frontend/assets/css/{theme,panel,landing}.css`,
> JS builders in `frontend/assets/js/panel/components.js` (Wave 4.3, built on
> `UI.h` textContent-only — XSS-safe by construction), classic scripts
> `ui.js`/`landing.js`/`templates.js` for public pages. Status = exists today
> unless marked *(planned M#)*.

## 1. Core primitives (CSS, `theme.css`)

| Component | Classes / API | States | Notes |
|---|---|---|---|
| Button | `.btn` `.btn-ghost` `.btn-danger` `.btn-subtle` `.btn-sm` `.btn-block`; JS `button(text,{kind,size,onClick,disabled,id})` | hover, disabled (opacity .55), `[aria-pressed=true]` filled | min-height 40px (compact), 44px touch target base |
| Icon button | JS `iconButton(label,{icon})` | aria-label required | No icon font; text/svg only |
| Input / Select / Textarea | `.input` (+`select.input`,`textarea.input`); JS `textInput()`, `selectInput()` | `[aria-invalid=true]` danger border | Color input special-cased (editor) |
| Field + label + error | JS `field(label,input,errorText)` → `.field`, `.field-error.show` | error id wired via `for/id` | Always pair label↔input id |
| Card | `.card` (+`.kpi`, `.site-card[data-tpl]`) | category left/top stripe | shadow-sm, radius-sm compact |
| Badge / status pill | `.badge` + `-success/-warning/-danger/-info`; JS `badge()`, `statusPill()` | published→success, draft→warning, open→info, suspended→danger… (`components.js:12-17`) | Single source for status color |
| Alert | `.alert` `-error/-success/-warning` | role=alert usage in editor | Inline form/page errors |
| Toast | `#toasts .toast` `-success/-error`; JS `toast(msg,type,undo)` | auto-dismiss, undo action support | Fixed bottom-right |
| Modal + confirm | `.modal-backdrop.open .modal`; JS `openModal({title,body,actions})` (focus trap/Esc/return-focus), `confirmDialog(msg,label)` | — | Destructive actions must use confirmDialog |
| Skeleton / empty | `.skeleton`, `.skeleton-row`; JS `emptyState(titleKey,textKey)` → `.empty` | loading / zero-data | Empty states must offer next action |
| Table | `.tblwrap > table.tbl`; JS `createDataTable(container,opts)` | overflow-x scroll | Server pagination envelope |
| Tabs | `.tabs [role=tablist]` `.btn.active` | editor: Editor/Analytics/Versions/Settings | Keyboard: arrow-key nav *(planned a11y pass)* |
| Meter (quota) | `.meter > i.meter-w0..100`; JS `meterBar(used,limit)` role=progressbar | % width | Storage/site quotas |
| KPI card | JS `kpiCard(label,value,{deltaPct,hint,definitionKey,spark})` | ▲/▼ delta colored | `title=` on definitionKey |

## 2. Shell & navigation

| Component | Where | Behaviour |
|---|---|---|
| Site header/footer | `.site-header`/`.site-footer` (landing+public pages) | Sticky, wraps; footer grid auto-fit; social only when env set |
| Panel shell | `.panel-shell` 240px sidebar → `.bottom-nav` mobile (`panel.css:2,39`) | Role-gated side groups; bell w/ unread count; me-chip; theme toggle |
| Breadcrumbs/page head | JS `pageHeader(titleKey,actions)` → `.page-head` | H1 + right actions slot |
| Drawer | `.drawer-panel` (`panel.css:80`) | Ticket/support detail slide-over |
| Command palette | `.palette-*` (`panel.css:73-75`) | Jump-to views |

## 3. Editor & preview components

| Component | Classes/JS | Notes |
|---|---|---|
| Preview frame + device widths | `.preview-frame`, `.preview-mobile(360)/tablet(768)/wide(1280)` | Sandboxed iframe `allow-same-origin`; token URLs |
| Device toggle | `.btn[aria-pressed]` group (`editor.js:68-84`) | Preview-only until M1 per-breakpoint |
| Template gallery cards | `.tpl-gallery`, `.tpl-card-<cat>`, `.tpl-thumb` | Live iframe thumbs; Select applies+autosaves |
| Editor split layout | `.editor-split` 300–420px form + preview | M1: becomes sections-list + canvas + inspector |
| Section row *(planned M1)* | `.section-row` drag handle/up-down/hide/delete | Props form generated per section type |
| Theme tab *(planned M1)* | color ramp + font selects + contrast live-check | Reuses editor contrast math |

## 4. Data-viz (hand-written SVG, `charts.js`)
`lineChart`, `barChart` (+ donut/ring CSS classes `.donut-seg,.ring*`) using
`--viz-*` Okabe–Ito palette, `.chart-grid/.chart-tick/.chart-legend`,
`.delta-up/down`. No chart library (offline-first). Always pair chart with
text totals (editor analytics does: views/uniques/bots line).

## 5. Landing/marketing components (`landing.css` + `landing.html`)
`.hero-badge`, `.trust-row` checkmarks, `.device-browser/.device-phone/.dash-mini`
hero proof frames, `.icon-badge` (+tint variants), `.steps-6` process cards,
`.chip` filter pills (`aria-pressed`), `.tpl-card` showcase + `.popular-badge`,
`.plan-grid` + `.price-popular` ribbon, `#plan-compare` table, `<details>` FAQ,
`.tpl-device-*` preview modal switcher. All tokens from §2 of DESIGN_SYSTEM.

## 6. Forms, validation & feedback rules
- Errors: server envelope `code`→i18n string; field-level via `.field-error`;
  page-level via `.alert-error` + toast for transient success.
- Draft safety: editor autosave (800ms) + saving/saved live text + dirty guard.
- Destructive: confirmDialog always; soft-delete preferred (sites support restore).
- Lengths: server Pydantic limits mirror client `maxlength` where present;
  never trust client color — server validates `#RRGGBB` (fallback brand).

## 7. Planned additions by milestone (register here when built)
M1: section-row, theme-tab, page-tree. M2: SEO fields block. M4: product-form,
stock-meter. M6: cart-drawer, checkout-steps, orders-inbox table. M7: member-invite
form, role-select. M8: api-key cards, webhook delivery list, AI-suggest panel.
