# OxyCare BD — UI/UX Upgrade Final Implementation Report

> Date: 15 December 2026 · Branch: `feature/redesign-bilingual` (uncommitted, nothing pushed/deployed)
> Backup before changes: `backups/ui-ux-upgrade-2026-12-15-pre-uiux/` (verified, DB SHA256 in `MANIFEST.txt`)

## What changed

**Landing page (Phase 1+3)** — graphical hero with real Business-template iframe in a browser
mockup, phone mockup (Portfolio preview), and a dashboard preview card; dual CTAs
("Start building free" → register, "Explore templates" → `/templates`); trust strip;
6-step visual process (category → template → customize → preview → publish → dashboard);
8 graphical feature cards with inline SVG icons; template showcase with category filter
chips, live search, honest count ("4 templates in total — one template in each category"),
Preview modal with Desktop/Tablet/Mobile widths and Use Template CTA; pricing presentation
improved (Most-popular badge, checkmark lists — prices still rendered from `/api/plans`,
static fallback values unchanged and equal to DB seeds); security section describing only
real, already-active protections; FAQs extended to 6 (incl. honest custom-domain answer);
theme toggle sharing the panel's `oxy_theme` mechanism.

**Template system (Phase 2)** — each generated site template now has distinct sections and
layout identity driven only by existing fields (`title`, `hero_text`, `color`, hero image):
Business (services grid, why-choose-us strip, about, contact band), Portfolio (left-aligned
hero with circular avatar, skills chips, about, projects grid, contact), Shop (featured badge,
categories strip, featured cards, offers CTA band, contact — **presentation only, no fake
checkout**), Landing (wide conversion hero, features grid, about, final CTA). Category accent
top-borders/badges on cards. Preview endpoint now uses category-appropriate dummy titles so
thumbnails differ.

**Builder & panel (Phase 4–7)** — localized template names in create/edit selects (were raw
lowercase keys); live template mini-preview in the create-site form that follows the select;
site cards show template badge + category accent edge; editor gallery cards get localized
names + category accent; editor device buttons expose `aria-pressed`/active state. Dashboard,
admin and staff logic untouched (audit found them already functional); shared CSS only.

**Gallery page (Phase 5)** — new public `GET /templates` page (sitemap + link-audit route
added, permission-matrix PUBLIC allow-list updated, `docs/SECURITY.md` + `docs/ROUTES.md`
regenerated: 122 routes).

## Files modified / created

Modified: `frontend/landing.html`, `frontend/assets/css/{theme,landing,panel}.css`,
`frontend/assets/js/landing.js`, `frontend/assets/js/panel/views/{sites,editor}.js`,
`frontend/assets/i18n/{en,bn-mix}.json` (+landing steps 4–6, hero/trust/showcase keys,
`landing3` security group, `tplpage` group, 2 FAQs, `pricing.popular`),
`backend/app/render.py`, `backend/app/routers/{pages,public}.py`,
`scripts/check_links.py`, `backend/tests/test_wave5_matrix.py` (PUBLIC allow-list),
`docs/SECURITY.md`, `docs/ROUTES.md`.
Created: `frontend/templates.html`, `frontend/assets/js/templates.js`,
`docs/ui-ux-upgrade/*` (this report set + Phase 0 docs + 6 screenshots).

Pre-existing uncommitted files (`CLIENT_PRESENTATION.html`, `FINAL_PROJECT_REPORT.md`,
`docs/screenshots/v2/*.png` byte-diffs) were present before this work and left untouched.

## Functional vs prototype

Functional and tested: landing showcase filter/search/modal/device preview, theme toggle,
DB-backed pricing render, `/templates` page, enriched template rendering (all 4, both
languages), editor/create template pickers + previews, category accents.
UI-presentation only (no backend exists — deliberately **not** shown as working): shop
"featured products" cards are starter layout content; there is no product/cart/checkout/order
system for published shops, and template section copy (services/skills/feature cards) is
bilingual starter content — owners cannot edit it yet because the Site model has no such
fields (see REMAINING_TASKS for the exact schema work required).

## Template inventory (actual)

4 templates, 1 per category: `business`, `portfolio`, `shop`, `landing`
(`GET /templates/<tpl>/preview`). No fictional counts anywhere; the forbidden-claims audit
passes.

## Regressions

None detected: all 116 pre-existing tests pass (see TEST_RESULTS.md). One test needed its
public-route allow-list extended for the intentionally-public new `/templates` page.
Auth, publishing, draft/preview/versions, payments, media, tickets, permissions untouched.
