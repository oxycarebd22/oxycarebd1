# OxyCare BD — Implementation Plan: Professional Upgrade

> **What to remake and add next, in order, to turn the current strong-beta codebase
> into a professional, launch-ready website.** Companion to
> `PROFESSIONAL_ANALYSIS_REPORT.md` (findings F-01…F-14 referenced throughout).

| Item | Detail |
|---|---|
| Goal | One recognisable brand, honest beautiful template gallery, correct social sharing, launch-ready configuration — without destabilising the working engine |
| Golden rule | **Brand first, gallery second, features third.** No new backend features until Phases 0–2 ship. |
| Total effort | ~6–8 weeks part-time (Phases 0–3 ≈ 2–3 weeks; Phase 5 depends on owner purchases) |
| Owner inputs needed | Logo-mark choice (1 decision), domain purchase, gateway merchant accounts, SMTP account, real company/social details, lawyer review |

## Phase overview

| Phase | Name | Fixes | Effort | Depends on |
|---|---|---|---|---|
| 0 | Brand asset factory (one logo, all formats) | F-01, F-02, F-07 | S–M (days) | Owner picks 1 mark |
| 1 | Wire brand + share/SEO everywhere | F-01, F-03, F-08*, F-13, F-14 | M | Phase 0 |
| 2 | Template gallery remake (real screenshots, poster facade) | F-04, F-05 | M | Phase 0 (posters) |
| 3 | Landing & trust polish | F-13, F-14, U-5/U-6 | S–M | Phases 1–2 |
| 4 | Product completeness (make banners true) | F-06 | L | Phase 2 |
| 5 | Launch infrastructure & docs hygiene | F-08…F-12 | M (owner-paced) | Owner purchases |
| 6 | Growth features (only on paying-user demand) | — | L | Phase 5 + revenue |

\* F-08 needs owner-provided real values; code part (hide placeholders properly) is Phase 1.

Effort key: **S** = ≤1 day · **M** = 2–4 days · **L** = 1–3 weeks.

---

## Phase 0 — Brand asset factory: one logo, every format

**Decision required from owner (day 1): pick ONE mark.** Recommendation: the
browser-window + "OX" growth-arrow from `logo dark.jpeg` — it depicts a website,
reads clearly at 32 px, and its blue→teal gradient can become the brand gradient.
Fallback: the square circuit-X from `logo.jpeg`. The other mark is retired to the
brand board, not deleted.

| ID | Task | Files | Effort | Acceptance criteria |
|---|---|---|---|---|
| 0.1 | Redraw chosen mark as vector SVG (icon-only, horizontal lockup light, horizontal lockup dark). Simplify strokes for ≤32 px legibility | `frontend/assets/brand/logo-icon.svg`, `logo-light.svg`, `logo-dark.svg` (new) | M | SVG renders sharp at 16/32/64 px favicon and 180 px header; gradient `#2563eb→#0ea5e9→#14b8a6` matches `theme.css` brand token |
| 0.2 | Asset build script: from SVGs (or approved PNG masters) export transparent PNGs 512/192/180/32, `apple-touch-icon.png`, favicon set, OG 1200×630 masters; optimize banners to WebP ≤800 px wide; strip metadata | `scripts/build_brand_assets.py` (new, Pillow; reuse patterns from media pipeline) | M | One command regenerates all derivatives into `frontend/assets/img/` + `frontend/assets/brand/`; total frontend image payload for gallery ≤ ~1 MB |
| 0.3 | Crop/trim logo masters (remove the ~55% whitespace in `logo.jpeg`) if PNG masters are used instead of SVG redraw | `docs/img Resource/` stays immutable; masters in `docs/brand/masters/` (new) | S | Transparent, tightly-cropped masters committed once |
| 0.4 | Brand tokens update: add `--brand-gradient: linear-gradient(135deg,#2563eb,#0ea5e9 55%,#14b8a6)` and align `--cat-*` accents; retire off-brand gold/orange/pink from banners by recomposing (0.5) | `frontend/assets/css/theme.css` | S | Contrast gate still passes; gradient used by logo + hero + CTA |
| 0.5 | Recompose 8 banners into clean marketing art: keep device-mockup composition, replace garbled mockup text with real template screenshot (Phase 2 output) inside the mockup, one consistent logo mark + palette. Until recomposed, banners are **not** published on the site | `docs/img Resource/` originals untouched; recomposed in `docs/brand/marketing/` | M | No garbled text visible at 360 px wide; single mark; palette = brand tokens only |
| 0.6 | Provenance + licence note for all AI-generated imagery; mark `frontend/assets/img/*.jpeg` copies for deletion after 0.2 derivatives verified | `docs/brand/PROVENANCE.md` (new), `.gitignore` | S | Every published image traceable to a source file + licence |

**Definition of done (Phase 0):** `frontend/assets/brand/` contains SVG light/dark/icon
+ PNG favicon set; `scripts/build_brand_assets.py` runs clean; old duplicate JPEGs in
`frontend/assets/img/` removed or replaced by generated derivatives.

---

## Phase 1 — Wire the brand everywhere + fix sharing/SEO

| ID | Task | Files | Effort | Acceptance criteria |
|---|---|---|---|---|
| 1.1 | Header logo image (light/dark swap via `[data-theme="dark"]` CSS, text wordmark kept as `alt`/sr-only + noscript fallback) on: landing, templates, about/contact/terms/privacy/refund/cookies/404, panel shell, auth screen | `frontend/landing.html:23`, `templates.html:22`, `pages/*.html`, `index.html:19,83`, `theme.css:150-151` | M | Logo crisp in both themes at 360/768/1280 px; no layout shift (fixed height); link home still works |
| 1.2 | Footer logo + tagline "Create. Customize. Publish." (adopt from dark logo) with i18n keys in both dictionaries | `landing.html:382-426` footers, `assets/i18n/bn-mix.json` + `en.json` | S | `check_banglish.py` parity passes |
| 1.3 | Real favicon set: SVG favicon (new mark), `apple-touch-icon.png`, `theme-color` meta (light `#2563eb` / dark `#0b1220`) | all public `<head>`s | S | No generic "O" square remains |
| 1.4 | Social/SEO head block on every public page: `og:image` (1200×630, Phase 0), `twitter:card=summary_large_image` + `twitter:image`, canonical URL (from `BASE_DOMAIN`), `og:site_name`, `og:locale` (`bn_BD`/`en_US`) | `<head>` of landing/templates/pages; consider a shared include via `pages.py` templating if duplication grows | M | Sharing landing on Facebook/WhatsApp shows image + title; validators (no dead `{{…}}` tokens remain in <head>) |
| 1.5 | `manifest.webmanifest` (name, icons 192/512, theme/background colours, display minimal-ui) + link rel=manifest | `frontend/assets/manifest.webmanifest` (new) | S | Lighthouse installability basics pass; add-to-home-screen icon is the real mark |
| 1.6 | Structured data upgrade: `SoftwareApplication`/`WebSite` + `FAQPage` (from landing FAQ) JSON-LD | `landing.html:13` | S | FAQ rich-result eligible; no duplicate Organization blocks |
| 1.7 | Hide unset social links cleanly (server-side: only render when `SOCIAL_*` set — pages already template `{{SOCIAL_*}}`; make `pages.py` substitute empty→omit, or CSS-hide `[href="{{…}}"]`… prefer server-side) | `backend/app/routers/pages.py`, footers | S | No `href="{{SOCIAL_…}}"` ever visible on a live page (F-14) |
| 1.8 | Email + invoice letterhead logo (multipart email already supported by `services/email.py`; invoices carry company snapshot) | `services/email.py`, `services/invoices.py` | S | Verification/receipt mail shows centred logo (light variant) |
| 1.9 | Fix template-count flash (F-13): server-render correct count "8 templates" in landing/templates HTML | `landing.html:149`, `templates.html:60` | S | Correct number before JS runs |

**Definition of done (Phase 1):** every public page shows the same vector logo in both
themes; link preview tested on 2 platforms; zero `{{PLACEHOLDER}}` leaks in heads/footers.

---

## Phase 2 — Template gallery remake (real screenshots, fast facade)

**Principle:** gallery cards show **real screenshots of the real templates** —
honest by construction and updated automatically. Banners (Phase 0.5 recomposed)
are used only as category hero art at the top of `/templates` and in marketing,
never labelled as a template preview.

| ID | Task | Files | Effort | Acceptance criteria |
|---|---|---|---|---|
| 2.1 | Screenshot generator: Playwright script captures `/templates/{id}/preview` for all 8 presets at 1280 (desktop) + 390 (mobile), light theme (dark optional), WebP q80, ~800 px wide thumbnails + 1280 px full | `scripts/gen_template_previews.py` (new; reuse e2e harness from `test_wave6_e2e.py`) | M | 16 WebP files ≤ ~150 KB each committed to `frontend/assets/img/templates/`; script rerunnable in CI |
| 2.2 | Poster-facade cards: `<img>` poster (screenshot, lazy, async decode, width/height attrs) + "Live preview" button swaps in the iframe on click (modal already exists) | `landing.html` tpl-grid, `templates.html` tpl-grid, `templates.js`, `landing.css` | M | Landing loads 0 gallery iframes initially (hero preview iframe per 3.1); Lighthouse TTI improves; filter/search still work (JS already keyed on cards) |
| 2.3 | Editor gallery parity: panel editor thumbnails (`editor.js:166,175` iframes) use the same posters with click-to-load | `frontend/assets/js/panel/views/editor.js` | S | Editor opens fast; no 8 concurrent iframes |
| 2.4 | Category hero band on `/templates`: one recomposed brand banner (Phase 0.5) per category as decorative art (`alt=""`, aria-hidden), WebP ≤1200 px | `templates.html`, `frontend/assets/img/marketing/` | S | Visual richness without baked-text legibility problems; reduced-motion safe |
| 2.5 | Mobile/desktop screenshot toggle on cards (small segmented control reusing existing device-modal logic) | `templates.html`, `templates.js` | S | Phone-frame screenshot shown by default on ≤480 px viewports via `<picture>` media queries (simpler than JS toggle — preferred) |
| 2.6 | Delete obsolete copied JPEGs from `frontend/assets/img/` (`template-*.jpeg`); keep `docs/img Resource/` sources | git rm + `build_brand_assets.py` excludes | S | Repo image payload drops ~5.6 MB; no broken references (link checker passes) |

**Definition of done (Phase 2):** `/` and `/templates` initial load contains **no**
template iframes; every card image is a true screenshot; `scripts/check_links.py`
passes; screenshots regenerable with one command.

---

## Phase 3 — Landing & trust polish

| ID | Task | Files | Effort | Acceptance criteria |
|---|---|---|---|---|
| 3.1 | Hero visual remake: real dashboard screenshot (from `docs/screenshots/` pipeline) inside brand browser frame + mobile screenshot poster; remove dual live iframes (keep ONE lazy iframe only after interaction, or none) | `landing.html:59-73`, `landing.css` | M | Hero LCP = poster image/text, not iframe; looks identical in light/dark |
| 3.2 | Demo-sites strip: link 3 real published demo sites (business/clinic/shop) as "live examples" with screenshot posters — generates trust with zero fake claims | `landing.html` new section; seed via `scripts/seed_demo.py` | S | Each demo link opens a working `/site/…/` page |
| 3.3 | Testimonials/social-proof slot — **only when real quotes exist**; until then show the demo strip + security features (already present). Never invent testimonials | `landing.html` | S | No fabricated reviews anywhere (legal/trust hygiene) |
| 3.4 | Yearly-billing teaser decision: either implement (Phase 4.4) or remove "no yearly billing" friction copy and keep monthly-only messaging consistent | `landing.html:273,297` copy keys | S | Pricing copy matches backend reality (checked by existing tests) |
| 3.5 | OG/Twitter cards per public page (about/contact/templates get their own 1200×630 from Phase 0 masters) | page heads (Phase 1.4 pattern) | S | Each page shares correctly |
| 3.6 | 404 page brand upgrade: logo + helpful links + illustration spot (reuse icon mark at large size) | `frontend/pages/404.html` | S | 404 looks on-brand in both themes |

---

## Phase 4 — Product completeness: make the banners true

Only after Phases 0–3. Each item adds a **section type** to the content model
(`backend/app/services/content.py` validation + `render.py` rendering + editor UI),
so presets become genuinely distinct instead of recoloured.

| ID | Task | Why (banner promise) | Effort | Acceptance criteria |
|---|---|---|---|---|
| 4.1 | `appointment` section: doctor/clinic profile cards + request form → stored as site inbox messages (reuse contact-message pipeline per site) | Clinic banner | L | Published clinic site shows booking form; submissions visible in owner panel; rate-limited like contact form |
| 4.2 | `waitlist`/lead-capture section: email signup form with per-site list + CSV export in panel | Waitlist banner | M | Form works on published landing sites; double-submit safe; export in panel |
| 4.3 | `gallery` section polish: real image grid from media library with captions + lightbox (no JS framework) | Portfolio/Bold banners | M | Portfolio preset publishes a real gallery from uploaded media |
| 4.4 | Yearly plans (2 months free) in billing: period handling in subscriptions + checkout amounts (BDT/USD matrix preserved) | Roadmap pricing suggestion | M | Yearly checkout + invoice math covered by currency-matrix-style tests |
| 4.5 | Distinct preset themes: clinic (sky `#0284c7` + trust chips + appointment), fashion (serif/display heading + lookbook grid), bold (dark hero band) — via theme tokens + the new sections, not just radius changes | All banners | M | Screenshot diff (Phase 2 generator) visibly distinguishes all 8 cards |
| 4.6 | Customer-site logo support: owner uploads logo (media pipeline) → rendered in published header (transparent PNG/SVG), fallback = title text | Professional-site expectation | M | Uploaded logo appears on published site; alt text enforced |

---

## Phase 5 — Launch infrastructure & hygiene

**Owner-paced (purchases/decisions), code tasks are small.**

| ID | Task | Files / config | Effort | Acceptance criteria |
|---|---|---|---|---|
| 5.1 | Real domain + VPS; replace `yourdomain.com` in Caddyfile; decide path-routing launch first, wildcard subdomains second | `Caddyfile`, DNS, `.env` (`BASE_DOMAIN`, `PUBLIC_SCHEME=https`) | S (owner) | `https://<domain>/api/health` public; HTTPS on landing/panel/published sites |
| 5.2 | Full compose smoke test (`docker compose up -d --build` on server) + restore drill | `docker-compose.yml`, `docs/RUNBOOK.md` | M | Fresh stack boots healthy; DB restore from backup verified |
| 5.3 | SMTP account → verification/reset/expiry mail actually delivers | `.env` `SMTP_*` | S (owner) | Test signup receives real mail; dev outbox no longer used |
| 5.4 | SSLCommerz merchant + Stripe verification → sandbox proof payment → live keys (server `.env` only, never chat/git) | `.env` gateway keys | S (owner) | Sandbox payment auto-upgrades plan; duplicate webhook safe (existing tests) |
| 5.5 | Fill `COMPANY_NAME/ADDRESS`, `SUPPORT_EMAIL/PHONE`, `SOCIAL_*` with real values; lawyer review of terms/privacy/refund/cookies | `.env`, `frontend/pages/*.html` | S (owner) | No blank legal identity on live pages (F-08) |
| 5.6 | Backups: scheduled DB + `published_sites/` backup off-server; untrack `backups/*.db` from git + `.gitignore` | `.gitignore`, cron/systemd timer | S | Restore drill documented and timed (F-12) |
| 5.7 | Monitoring: uptime check on `/api/health`, error visibility (log rotation minimum) | server config | S | Down server alerts owner within minutes |
| 5.8 | Fix CI test invocation (run from `backend/`), add lockfile (`pip freeze` → `requirements.lock`), add contrast gate to CI | `.github/workflows/ci.yml` | S | CI green on push; root-run failure mode documented or fixed via `pythonpath` config (F-11) |
| 5.9 | Docs hygiene: banner-supersede old root reports, regenerate `docs/ROUTES.md` (fix mojibake), version-bump policy (`2.1.0` after Phase 1) | root `.md`s, `scripts/export_routes.py` | S | No contradictory numbers in repo docs (F-10) |

**Definition of done (Phase 5):** public HTTPS launch checklist in `docs/RUNBOOK.md`
passes end-to-end on the real server with real (sandbox) money, then live keys.

---

## Phase 6 — Growth (only when paying users ask)

| ID | Item | Trigger |
|---|---|---|
| 6.1 | Genuinely distinct extra templates (restaurant/menu, coaching, real-estate) built on content-model sections | ≥3 paying users in that vertical |
| 6.2 | AI assist expansion (exists as 30-line router stub) with cost/rate guardrails | Editor-usage data shows demand |
| 6.3 | Yearly billing (if not done in 4.4), coupons admin UI polish, trial periods | Billing-page drop-off observed |
| 6.4 | Reseller/whitelabel panel on members/API-key foundation | Partner signed |
| 6.5 | PWA offline panel shell, push notifications | Mobile usage share justifies |
| 6.6 | Drag-and-drop block builder | Only if section editor stops converting trials |

Explicitly **not** in this plan: marketplace, native apps, own payment gateway,
50-template race. Per roadmap rule: 10 happy paying users beat all of the above.

---

## Timeline & cost summary

| Weeks | Work | Owner cost |
|---|---|---|
| Week 1 | Phase 0 (mark decision + SVG + asset script) + Phase 1.1–1.5 | Designer/dev time only |
| Week 2 | Phase 1 rest + Phase 2 (screenshot generator + facade gallery) | — |
| Week 3 | Phase 3 landing polish; Phase 2 screenshot diff review | — |
| Weeks 4–6 | Phase 4 sections (appointment → waitlist → gallery) + yearly billing | — |
| Parallel | Phase 5 owner items (domain ~$10–20/yr, VPS ~$6–24/mo, gateway % fees — verify at purchase) | Owner purchases |
| After launch | Phase 6 gated on revenue/demand | — |

## First sprint checklist (start here, in order)

- [x] **Owner decision:** choose the single logo mark (recommend dark-logo browser-OX) — browser-OX mark adopted
- [x] 0.1 Vector redraw (SVG light/dark/icon) + 0.4 brand gradient token
- [x] 0.2 `scripts/build_brand_assets.py` + favicon/OG exports; run contrast + banglish gates
- [x] 1.1–1.3 Wire logo + favicon + theme-color on all public pages and panel
- [x] 1.4 `og:image` + canonical + `summary_large_image` (+ `og:site_name`/`og:locale`, footer tagline 1.2, FAQ/SoftwareApplication JSON-LD 1.6, email/invoice letterhead 1.8); real-platform share test still needs the production domain
- [x] 1.5 Web manifest; 1.9 count-flash fix; 1.7 hide unset social placeholders
- [x] 2.1–2.2 Real template screenshots + poster-facade gallery (landing: 11 iframes → 0; hero posters per 3.1)
- [x] 5.8 CI fix + lockfile (CI runs ruff + pytest from repo root; `requirements.lock.txt` present)
- [x] Verify: `pytest` 156 passed, `check_banglish`, `check_contrast`, `check_links` (live) all pass

Status 2026-12-16: Phases 0–3 code-complete (2.4 category hero band deferred —
posters already carry the gallery; 3.2 demo strip deferred until demo sites
are seeded on the target server). Phase 4 is now complete: 4.1 appointment +
inbox, 4.2 waitlist + dedupe + CSV, 4.3 gallery `alt` text + native-dialog
lightbox, 4.4 yearly billing (10× monthly / 365d, currency matrix preserved,
Alembic 0014), 4.5 distinct preset themes (`hero_style` + brand/font/radius,
screenshots regenerated and visually verified), 4.6 customer-site logo
(ownership-checked media, rendered with title alt text). Next per plan:
Phase 5 launch infrastructure (owner-paced: domain/VPS/keys/SMTP/legal).

## Risks & mitigations

| Risk | Mitigation |
|---|---|
| Banners treated as truth by customers | Gallery uses real screenshots only; banners labelled marketing art (F-04) |
| Logo redraw loses identity | Keep both originals in `docs/img Resource/`; owner approves SVG proof at 32 px before wiring |
| Iframe-facade breaks preview UX | Facade swaps to the existing modal iframe on click — same code path as today |
| Scope creep to Phase 4/6 before launch surface is done | Golden rule: Phases 0–2 ship first; phases gated in order |
| Secrets in chat/git during Phase 5 | Keys only into server `.env` by owner; `.env` already git-ignored |

*Companion analysis: `PROFESSIONAL_ANALYSIS_REPORT.md` (same folder). Findings F-01…F-14 map 1:1 to phases above.*