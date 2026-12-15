# OxyCare BD — UI/UX Upgrade Test Results

> Date: 15 December 2026 · Server for live/browser checks: fresh uvicorn on 127.0.0.1:8001
> (new code), screenshots in `docs/ui-ux-upgrade/screenshots/`.

## Automated results

| Check | Result |
|---|---|
| `pytest backend/tests -q` (full suite) | **116 passed**, 3 warnings (pre-existing deprecations) |
| `test_templates.py` (4 templates distinct + markers + switch) | passed (in suite) |
| `test_wave4_ui.py` (previews CSP, landing JSON-LD, panel shell) | passed (in suite) |
| `test_frontend_links.py` (zero-dead-controls, both languages) | passed (in suite) |
| `scripts/check_links.py` live vs :8001 (incl. new `/templates`) | **passed**: routes both languages, no dead links/anchors/buttons, no forbidden claims |
| `scripts/check_banglish.py` | **passed**: parity, script, glossary, আপনি style, placeholders, data-i18n keys |
| `scripts/check_contrast.py` | **passed**: all pairs ≥ 4.5:1 light + dark |
| `ruff check backend/app` | **passed** |
| JS syntax (`node --check` landing.js, templates.js, sites.js, editor.js) | **passed** (4/4) |

One suite failure occurred mid-work and was fixed properly:
`test_wave5_matrix` flagged `GET /templates -> 200 expected 401`; the route is an intentional
public page, so `("get", "/templates")` was added to the test's PUBLIC allow-list (mirrors
`/landing`, `/about`) and to `docs/SECURITY.md`. Full suite then green at 116.

## Browser verification (Playwright, Chromium)

Console errors: **0** after fix (initial run exposed 4 CSP `style-src` blocks on inline
`style=` attributes in the new hero mockup; moved to CSS classes, re-ran clean).

Interaction checks (all passed):
- pricing grid rendered from `/api/plans` (contains ৳499 live values)
- template count text localized: "4টি Template মোট — প্রতি Category-তে 1টি করে।"
- category filter Shop → only `shop` card visible; search "portfolio" → only `portfolio`
- no-match search → empty state visible
- Preview button → modal opens with iframe `/templates/business/preview`
- Mobile device button → wrapper `tpl-device-mobile`; Escape closes modal, focus restored
- theme toggle → `data-theme="dark"` + persisted
- `/templates` page filter Landing → only `landing` card visible

Screenshots captured and eyeballed: `landing-1280-light.png`, `landing-1280-dark.png`,
`landing-1280-templates.png`, `landing-768-light.png`, `landing-360-light.png`,
`templates-1280-light.png`. Dark-mode badges/popular ribbon and mobile stacked layout verified
visually; per-category preview thumbnails now differ (distinct dummy titles).

## Compact-scale pass (15 Dec follow-up)

User reported everything looked oversized. Applied a compact scale across
`theme.css` (15px root type, 40px buttons/inputs, 16px card padding, tighter
tables/badges/modals), `panel.css` (216px sidebar, 1.25rem page titles, smaller
KPI/preview/media sizes, single-row scrollable mobile topbar), `landing.css`
(smaller hero/section type and spacing, 38px icon badges, smaller mockups and
template frames), and generated-site CSS in `render.py` (44px hero padding,
1.9rem hero title, capped hero images, 860px content width). Re-verified:
116 pytest passed, link/Banglish/contrast/ruff green, Playwright **0px horizontal
overflow at 360/480/768/1024/1280** on landing, templates page, and panel
overview (1280 + 360), **0 console errors**. New screenshots:
`panel-1280-light.png`, `panel-360-light.png`, `panel-sites-1280-light.png`
(plus refreshed landing/templates shots).

## Not run / limitations

- Playwright e2e suite (`test_wave6_e2e.py`) is inside the 116 and passed/skipped per its own
  availability logic (unchanged from baseline).
- No load/performance testing (no code-path changes to APIs; landing adds 3 lazy iframes of
  already-existing preview endpoints).
- No production/PostgreSQL run (dev SQLite only, same as baseline); migration set unchanged
  (0001–0003), no new migrations in this pass.
