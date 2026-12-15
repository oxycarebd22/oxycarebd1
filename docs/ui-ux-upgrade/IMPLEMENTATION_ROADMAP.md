# OxyCare BD — UI/UX Upgrade Implementation Roadmap

> Executed in order on branch `feature/redesign-bilingual` (no framework migration,
> no DB schema change, no deploy). Backup: `backups/ui-ux-upgrade-2026-12-15-pre-uiux/`.

| Phase | Work | Files | Gate |
|---|---|---|---|
| 0 | Audit + backup + this doc set | `docs/ui-ux-upgrade/*`, backup dir | DB verified, manifest SHA256 |
| 1 | Landing redesign: graphical hero (real preview iframes in device mockups + dashboard card), dual CTA, trust strip, icon feature grid, 6-step process, template showcase (filter/search/modal), improved pricing presentation, security section, 6 FAQs, final CTA | `frontend/landing.html`, `assets/css/landing.css`, `assets/js/landing.js`, i18n `en.json`+`bn-mix.json` | zero-dead-controls, Banglish parity, `/templates/business/preview` + JSON-LD preserved |
| 2 | Template enrichment: distinct sections/layout/accents per category from existing fields only (business services+why+contact; portfolio about+projects+skills-strip; shop featured+offers CTA — **no fake checkout**; landing features+steps+CTA). Keep all test markers | `backend/app/render.py` | `test_templates` distinctness, previews CSP |
| 3 | Design system extension (category accents, chips, device mockups, modal, steps) | `assets/css/theme.css` (additive), `landing.css`, `panel.css` | contrast gate |
| 4 | Builder polish: localized template names in create/edit selects, live mini-preview in create form, editor gallery category badges + device `aria-pressed`, section note | `panel/views/sites.js`, `panel/views/editor.js`, `panel.css` | Wave-4 UI tests |
| 5 | Dedicated gallery page `/templates`: filter chips, search, cards w/ real iframes, preview modal w/ desktop/tablet/mobile, Use Template CTA; sitemap + link-audit route list updated | `frontend/templates.html`, `assets/js/templates.js`, `routers/pages.py`, `scripts/check_links.py` | 200 in both languages, all buttons wired |
| 6 | Dashboard/admin/staff | Audit found them already functional (KPIs, meters, onboarding, tickets, analytics). Shared CSS polish only; no logic changes | permission-matrix tests |
| 7 | i18n: all new strings in both dictionaries, Banglish style (glossary, আপনি, ।) | `assets/i18n/*.json` | `check_banglish.py` |
| 8 | QA: full pytest, ruff, banglish, contrast, live link audit, JS syntax, browser screenshots (360/768/1280 × light/dark) | this folder's `TEST_RESULTS.md`, `screenshots/` | 116+ tests green |
| 9 | Reports | `FINAL_IMPLEMENTATION_REPORT.md`, `TEST_RESULTS.md`, `REMAINING_TASKS.md` | — |

## Explicit non-goals (need separate schema/migration design — see REMAINING_TASKS)

Product/team/project/skill CRUD · shop cart/checkout/orders for published shops ·
section reorder/multi-page sites · custom domains · yearly billing · template marketplace
(more than the 4 real templates). None of these are shown as working anywhere in this pass.
