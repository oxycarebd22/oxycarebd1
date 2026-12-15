# OxyCare BD — Professional Analyzer Report

> **Independent audit of the existing website, codebase, and image-resource folder —
> what is strong, what is broken or unused, and exactly what must be remade or added
> to make OxyCare BD look and operate like a professional, launch-ready product.**

| Item | Detail |
|---|---|
| Project | OxyCare BD — multi-user Website Publisher Platform (SaaS) |
| Analyser path audited | `C:\Users\windows11\Downloads\New folder\oxycarebd` |
| Image resources audited | `docs/img Resource/` (10 images: 2 logos + 8 template banners) |
| Report date | 15 December 2026 |
| Branch | `feature/redesign-bilingual` (HEAD `30daac4`) |
| Companion plan | `docs/professional-upgrade/IMPLEMENTATION_PLAN.md` |
| Method | Full source read, image-by-image visual inspection, hash/size/dimension measurement, test-suite execution, quality-gate execution |

## Verified baseline (measured for this report, not copied from old docs)

| Metric | Measured value |
|---|---|
| Project files (excl. `.venv`/`.git`/caches/runtime data) | 315 |
| Source lines | Python 15,491 · JavaScript 4,361 · HTML 1,682 · CSS 742 |
| Database tables (`backend/app/models.py`) | **39** |
| API/page routes (`docs/ROUTES.md`) | **181** |
| Backend routers / services | 17 router modules / 13+ service modules |
| Panel views (`frontend/assets/js/panel/views/`) | 16 lazy views |
| Automated tests | **153 passed, 1 warning, 131 s** (run with project `.venv`, from `backend/`) |
| Quality gates | `check_banglish.py` ✅ passed · `check_contrast.py` ✅ all pairs ≥ 4.5:1 |
| CI | `.github/workflows/ci.yml` exists (ruff + pytest) — see finding F-11 |
| App version string | `2.0.0` (`backend/app/config.py`) — stale vs actual feature count, see F-12 |

> ⚠️ **Do not trust the two older root reports.** `PROJECT_ANALYSIS_REPORT.md` describes a
> pre-v2 prototype (18 tests / 10 tables) and `FINAL_PROJECT_REPORT.md` describes 116 tests /
> 26 tables. The codebase has since grown to 153 tests / 39 tables / 181 routes
> (shop, blog, discounts, custom domains, members, API keys, AI assist). Every number in
> this report was re-measured on 15 Dec 2026.

---

## Executive summary

OxyCare BD is a **functionally strong SaaS beta with a weak professional surface**.
The engine (auth, publishing, billing, shop, blog, tickets, analytics, security) is
real, tested, and broader than most MVPs. The *presentation layer* — brand logo,
template gallery imagery, social-share cards, and launch configuration — is where it
currently loses trust:

1. **The supplied logo is not used anywhere.** Every page shows a text-only
   "OxyCare BD" wordmark. The 10 supplied images were copied to
   `frontend/assets/img/` (and are committed to git twice) but **zero** HTML/CSS/JS
   files reference them.
2. **The light and dark logos are two different designs**, and the 8 banners use at
   least 3 more logo variants. There is currently no single brand identity to wire in.
3. **The 8 template banners do not show the real templates.** They are AI-generated
   marketing posters with baked-in headline text and garbled small print
   (e.g. "VERTEX SOLUTIONS", "Intradiction", "Portrelies"). The real gallery already
   renders live iframes — which is honest, but means the banners can only be used as
   *marketing/category art*, never as template previews.
4. **Real templates are thinner than the banners promise.** The 8 gallery entries are
   4 base templates × 2 presets; a preset only changes brand colour, radius, font,
   and section order (`backend/app/services/content.py:339-352`). The clinic banner
   promises appointment booking, doctor profiles, and chamber hours; the waitlist
   banner promises a wishlist→publish workflow. Neither exists as a section type.
5. **Sharing/SEO polish is missing**: no `og:image`, no canonical URL, no
   `theme-color`, no apple-touch-icon, no web manifest on any public page.
6. **Performance risk on the two most-visited pages**: landing loads **11 iframes**,
   the templates page loads **9 iframes** (live previews), which delays first paint
   on low-end phones — the exact audience (Bangladeshi local businesses on mobile).

**Overall score: 6.8 / 10 — strong beta core, not yet launch-polished.**
The fastest path to "professional" is not more backend features; it is:
one vector logo → wired everywhere → real template screenshots → share cards →
launch configuration. That sequence is Phase 0–2 of the companion plan.

### Scorecard

| # | Category | Score /10 | One-line verdict |
|---|---|---:|---|
| 1 | Product completeness (core loop) | 8.5 | Signup→create→publish→pay→support all work; shop/blog/domains/master-data beyond MVP |
| 2 | Backend architecture & security | 8.5 | Clean router/service split, strong auth, 39 tables, audit trail |
| 3 | Frontend UX / panel | 7.0 | 16 views, dark/light, responsive; good skeleton but no brand imagery |
| 4 | Brand identity & assets | **4.0** | Logo files unused, inconsistent marks, wrong formats (see §4) |
| 5 | Template gallery honesty & appeal | 5.0 | Live previews are honest; variants near-identical; banners misleading if used as previews |
| 6 | SEO & social sharing | 4.0 | Sitemap/robots/JSON-LD exist; zero og:image/canonical/manifest |
| 7 | Performance | 5.5 | Local fonts/no build step good; 9–11 iframes per gallery page bad |
| 8 | i18n (Banglish default) | 9.0 | Gate-enforced parity; bilingual customer sites |
| 9 | Testing & quality gates | 8.5 | 153 tests pass; banglish/contrast gates pass; CI command suspect (F-11) |
| 10 | DevOps / deployment | 5.0 | Dockerfile + compose + on-demand TLS coded; domain placeholder, compose not e2e-proven |
| 11 | Documentation accuracy | 4.0 | Root reports contradict current code; routes doc has encoding mojibake |
| 12 | Business / launch readiness | 5.0 | Owner inputs pending: domain, gateway keys, SMTP, legal details, social URLs |
| | **Weighted overall** | **6.8** | **Fix the surface (brand/gallery/share) before adding features** |

---

## 1. Product & stakeholders ("parties")

| Party | Who | What they need | Current state | Gap |
|---|---|---|---|---|
| **Owner / Super Admin** | Business operator | Revenue control, user/site moderation, audit | Admin panel: users, plans, payments, analytics (MRR/churn/funnel), audit CSV, reconciliation, health | App version still `2.0.0`; no public launch config (domain/keys) |
| **Customer (website owner)** | BD local business, freelancer, shop, clinic | Publish a professional site without coding | Editor (legacy fields + section/content model), 8 presets, media library, shop products/orders, blog, stats, custom-domain field + on-demand TLS check (`/api/domains/check`) | Presets barely differ visually; no appointment/waitlist/gallery sections matching banner promises |
| **Visitor of a customer site** | End audience | Fast, trustworthy, mobile-first site | Published static HTML, bilingual, JSON-LD, cookieless analytics | Hero/section design is plain (single-column cards); no customer logo support in renderer beyond hero image |
| **Employee / Support** | Staff reps | Ticket queue, canned replies, SLA | Staff panel, tickets v2, internal notes | OK; commission reporting still roadmap-only |
| **Developer / Maintainer** | Future devs | Accurate docs, working CI, reproducible setup | `docs/` extensive but partly stale; CI present | Root-pytest invocation fails locally (F-11); no dependency lockfile; `.env.example` company/social fields blank |
| **Partners / Resellers** (future) | Agencies | Whitelabel, referrals | API keys + webhooks + members/team tables exist (39-table schema) | No reseller UI/pricing yet — correctly deferred |

**Business model (verified in `backend/app/services/bootstrap.py` seeds):**
Free ৳0 (1 site, 100 MB) · Pro ৳499/mo or $9 (5 sites, 5 GB) · Business ৳1,499/mo or
$25 (25 sites, 25 GB). Manual bKash/Nagad/bank verification works end-to-end; online
SSLCommerz (BDT) / Stripe (USD) code paths exist with currency matrix enforced —
live merchant keys are an owner input, not a code task.

---

## 2. Technical architecture audit

**Stack:** Python 3.12+/FastAPI + SQLAlchemy 2 + Alembic (SQLite dev → PostgreSQL prod),
vanilla HTML/CSS/JS ES-modules (no build step, no React), Docker + Caddy in production.

**Strengths**

- One-process app factory (`create_app`) gives test isolation; 153 tests pass in 131 s.
- Proper layering: 17 routers (HTTP/auth) → services (business logic) → models (39 tables).
- Security depth is above typical MVP: PBKDF2-600k, rotating refresh families,
  single-use hashed email tokens, TOTP 2FA for admins, login lockout, CSP headers,
  6 MB body limit, append-only audit log, media magic-byte validation + re-encode + EXIF strip.
- Money handling canonicalised (`money.py`) — BDT major units vs USD cents cannot be confused.
- Background scheduler with DB locks (`job_locks`) for expiry warnings and analytics flush.

**Weaknesses**

- No dependency lockfile (`backend/requirements.txt` ranges only) → builds not reproducible.
- Root-level `pytest backend/tests` fails with collection errors (8 files) because the
  `backend/alembic/` directory shadows the `alembic` package when the repo root is on
  `sys.path` (`ImportError: cannot import name 'command' from 'alembic'`). Tests only pass
  when run from `backend/` with the project `.venv`. CI uses the root form — see F-11.
- Renderer (`backend/app/render.py`, 671 lines) is a single large module mixing legacy
  templates, content-model sections, products, blog, and JSON-LD. Works, but hard to extend
  (relevant to Phase 4: new section types for clinic/waitlist/gallery).
- Working tree hygiene: `git status` shows deletions of tracked `backups/*.db` files —
  runtime backups should never be committed (add to `.gitignore`, untrack).

---

## 3. Frontend / UX / UI audit

**What exists:** `landing.html` (hero with live-preview iframes, features, 8-card
template grid with filter/search, pricing, security, FAQ, CTA), `templates.html`
(same grid, standalone), panel SPA (`index.html` + 16 lazy views incl. editor with
section model, products, posts, shop orders, developer/API keys), 7 public pages
(about/contact/terms/privacy/refund/cookies/404), light/dark themes, self-hosted
Inter + Noto Sans Bengali fonts, WCAG contrast gate passing.

**Professional-surface gaps**

| # | Gap | Evidence |
|---|---|---|
| U-1 | Text-only logo everywhere; brand art unused | `.logo` is styled text (`theme.css:150`); grep for `assets/img` / `template-*.jpeg` in `frontend/` = **0 references** |
| U-2 | Favicon is a generic blue square with letter "O" | `frontend/assets/favicon.svg` — does not match any supplied logo |
| U-3 | No social-share image | `og:title/description` present (`landing.html:8-11`) but **no og:image/twitter:image**; `twitter:card` is `summary` not `summary_large_image` |
| U-4 | No canonical, theme-color, apple-touch-icon, manifest | grep across `frontend/` = 0 matches |
| U-5 | Landing hero visual is two live iframes + CSS mock dashboard | `landing.html:59-73` — impressive but heavy and fragile on slow phones |
| U-6 | Footer social links render as placeholder `{{SOCIAL_*}}` hrefs when unset | `landing.html:387-393`; `.env.example` social fields blank by default |
| U-7 | Company legal identity blank | `COMPANY_ADDRESS`, `SUPPORT_EMAIL/PHONE` empty in `.env.example` → legal/contact pages look unfinished when deployed as-is |
| U-8 | Template count copy drift | Landing count text says "4 templates" (`landing.html:149`) while 8 cards render; JS corrects it at runtime (`templates.js:21`) — flash of wrong copy |

---

## 4. Image resources deep analysis — `docs/img Resource/`

### 4.1 Inventory (measured)

All 10 files are JPEG, RGB, no transparency. Total 5.59 MB. Identical copies already
exist (byte-for-byte, MD5-verified) in `frontend/assets/img/` under renamed files —
so the repo currently stores **every image twice** (11.2 MB tracked), and the
frontend copies are served at `/assets/img/*` but referenced by **nothing**.

| # | Source file | Size | Dimensions | Renamed copy in `frontend/assets/img/` | What it actually is |
|---|---|---:|---|---|---|
| 1 | `logo.jpeg` | 413 KB | 1024×1024 | `logo.jpeg` | Light logo: blue→teal "X-circuit arrow" monogram + "OXYCARE **BD**" on near-white bg, ~55% empty whitespace |
| 2 | `logo dark.jpeg` | 334 KB | 1024×1024 | `logo-dark.jpeg` | Dark logo: **different mark** (browser-window + "OX" arrow) + white "OXYCARE BD" + tagline "CREATE. CUSTOMIZE. PUBLISH." on navy |
| 3 | `Business Website.jpeg` | 588 KB | 1344×756 | `template-business.jpeg` | Marketing banner: desktop+laptop mockup, headline baked in, mockup text garbled ("VERTEX SOLUTIONS", "Intradiction") |
| 4 | `clinic website.jpeg` | 626 KB | 1344×756 | `template-business-clinic.jpeg` | Banner: Bengali headline + "CAREPOINT HOSPITAL" mockup, appointment form mock |
| 5 | `Landing Website.jpeg` | 569 KB | 1344×756 | `template-landing.jpeg` | Banner: "Launch. Capture. Convert." SaaS landing mockup |
| 6 | `Landing Waitlist Website.jpeg` | 675 KB | 1344×756 | `template-landing-waitlist.jpeg` | Banner: wishlist→publish workflow mock, gold accent (off-brand) |
| 7 | `Portfolio Website.jpeg` | 574 KB | 1344×756 | `template-portfolio.jpeg` | Banner: "ALEX RAHMAN" portfolio mockup on light site |
| 8 | `Portfolio bold Website.jpeg` | 657 KB | 1344×756 | `template-portfolio-bold.jpeg` | Banner: "WE BUILD DIGITAL LEGACIES", orange/blue gradient (off-brand) |
| 9 | `shop website.jpeg` | 611 KB | 1344×756 | `template-shop.jpeg` | Banner: Bengali headline + "NEW ARRIVALS" shop mockup, product cards |
| 10 | `shop fashion website.jpeg` | 676 KB | 1344×756 | `template-shop-fashion.jpeg` | Banner: fashion portfolio+shop mockup, pink/orange palette (off-brand) |

### 4.2 Brand consistency verdict — FAIL (must fix before wiring)

- **At least 5 different logo marks** appear across the 10 files: square-circuit-X
  (light logo), browser-OX (dark logo), "%-style OX" (business banner), "OX" ligature
  (landing/clinic/portfolio banners), teal "OX" wordmark (waitlist banner). A visitor
  cannot recognise one brand.
- **Palettes drift off-brand:** site brand is `#2563eb` blue (`theme.css:3`); logos add
  teal `#14b8a6`-like gradient (good, can be adopted); waitlist gold, portfolio-bold
  orange, and fashion pink are one-off banner colours with no token behind them.
- **Tagline inconsistent:** only the dark logo carries "CREATE. CUSTOMIZE. PUBLISH.";
  banners repeat it; the website itself never uses it.
- **Baked-in text is unusable at card size:** banner headlines are legible in the full
  1344px image, but at gallery-card width (~360px) body copy and mockup UI text become
  garbled AI pseudo-text. Using them as *template previews* would misrepresent the
  product — the real templates look nothing like the mockups inside the banners.

### 4.3 Format & production-readiness verdict — FAIL (needs an asset pipeline)

| Requirement for professional web use | Supplied assets | Needed |
|---|---|---|
| Logo scalability (header 32px → billboard) | 1024px JPEG, huge whitespace, no transparency | **SVG vector** (light/dark/icon) + transparent PNG fallbacks |
| Favicon set | None | SVG favicon + 180px apple-touch + 192/512 PNG (from a chosen mark) |
| Dark-mode header | Dark JPEG has baked navy background — shows as a solid block on dark UI | Transparent PNG/SVG with `currentColor`-friendly variants |
| Social share (1200×630) | Banners are 1344×756 with baked text — usable cropped, but brand-mixed | One recomposed 1200×630 OG image per page type (Phase 1) |
| Gallery thumbnails | 570–676 KB JPEG each; 8 = ~5 MB if loaded | WebP resized ~800px wide (~80–130 KB each) — or real screenshots (§5) |
| Source ownership | AI-generated images; ensure licence/ownership recorded | Record provenance in `docs/PROVENANCE.md`; keep originals immutable |

**Per-file disposition (detail in Implementation Plan Phase 0–2):**

- `logo.jpeg` / `logo dark.jpeg` → **do not wire as-is.** Pick one mark (recommend the
  browser-OX of the dark logo — it literally depicts a website + growth arrow and reads
  better at small sizes), redraw as SVG, export transparent PNGs. Keep both JPEGs as
  brand-board references only.
- 8 banners → **keep, but demote role:** marketing/category hero art and social-post
  images, after (a) cropping to remove garbled mockup text areas where used small,
  (b) WebP/resize derivatives. **Never** present them as "the template".
- All files → keep `docs/img Resource/` as the immutable source; `frontend/assets/img/`
  becomes generated derivatives only (scripts/build_brand_assets.py). Remove duplication
  by generating, not copying.

---

## 5. Template system: banners promise vs product reality

The gallery shows 8 cards. Underneath: 4 base templates (`business`, `portfolio`,
`shop`, `landing` in `render.py:6`) × 2 presets (`content.py:339-352`). A preset only
applies theme tweaks (brand colour / radius / heading font) + one section reorder
(`_apply_tweak`: clinic = left-align hero + chips first; bold = gallery second;
fashion = shop grid second; waitlist = CTA second).

| Gallery card | Banner promises | Product actually delivers | Honesty risk |
|---|---|---|---|
| Business | Corporate services, testimonials, team, contact forms | Hero + services cards + why-pills + about + CTA (starter copy) | Medium — copy is generic |
| Business — Clinic | Doctor profiles, appointment booking form, chamber hours, map | Same business template, left-aligned hero, sky-blue brand | **High** — no appointment/doctor sections exist |
| Portfolio | Project gallery, skills bars, experience, testimonials | Avatar hero + skill chips + 3 text project cards | Medium — no real gallery items without media uploads |
| Portfolio — Bold | Case-study gallery, client logos, stats band | Same portfolio, centred hero, gallery section moved up | Medium |
| Shop | Product cards with prices, categories, promos | Legacy shop = presentation cards only; **content-model shop_grid renders real products** (`render.py:273-316`) | Low–Medium — depends on path; banner prices imply checkout |
| Shop — Fashion | Lookbook, designer bio, product catalog | Same shop with moved grid, larger radius | Medium |
| Landing | SaaS hero, feature cards, metrics dashboard | Single hero + features + CTA | Low |
| Landing — Waitlist | Wishlist→publish workflow, dashboard, SEO badges | Same landing, CTA moved above features | **High** — "wishlist" workflow does not exist |

**Conclusion:** the gallery must be remade with **real screenshots of the real
previews** (honest + automatically up-to-date), and Phase 4 should add the missing
section types (appointment form, gallery with real images, waitlist/newsletter form)
so the banners' promises become true instead of being deleted.

---

## 6. Cross-cutting audits

### SEO & sharing — 4.0/10
Present: meta description, `og:title/description/type`, JSON-LD Organization,
`sitemap.xml` + `robots.txt` routes, hreflang on customer sites, per-page meta in
content model. Missing everywhere: `og:image`, `twitter:image`,
`summary_large_image`, canonical, `theme-color`, apple-touch-icon, manifest,
FAQ/SoftwareApplication schema on landing. Result: every shared link (Facebook —
the primary BD channel) renders without an image.

### Performance — 5.5/10
Good: no build step, self-hosted fonts (no Google Fonts requests), static published
sites, lazy iframes. Bad: landing loads 11 iframes, templates page 9
(`Select-String <iframe` counts); each iframe is a full second page render.
Adding the 600 KB banners naively would make it worse. Fix = poster-facade pattern
with real screenshots (~100 KB WebP each, `loading=lazy`, `decoding=async`) and
iframe only on demand (Phase 2). No image pipeline exists yet (the media upload
pipeline re-encodes user images — marketing assets need the same treatment).

### Security — 8.5/10
Verified by tests (`test_security_lab.py`, `test_wave5_matrix.py`): strong password
hashing, rotating refresh tokens with reuse detection, TOTP, lockout, audit log,
production secret guards, CSP/body-limit middleware, safe media pipeline.
Residual: `JWT_SECRET` handling and `.env` discipline remain owner responsibilities;
no dependency lockfile means supply-chain drift (F-11/F-12).

### Testing & gates — 8.5/10
153 passed (this run). Gates: banglish ✅, contrast ✅. CI exists but its pytest
invocation replicates the local root-run failure (F-11) — fix the command to run
from `backend/` (or set `pythonpath`), and add `check_contrast.py` + `check_links.py`
to CI. E2E (Playwright) is skipped when browser unavailable — acceptable locally,
should be mandatory in CI for gallery screenshot generation (Phase 2 reuses it).

### DevOps / launch — 5.0/10
Dockerfile (non-root, healthcheck) and compose (Postgres 16 + Caddy) are written;
Caddyfile supports on-demand TLS for customer custom domains (`/api/domains/check`)
but still says `yourdomain.com`. Compose stack has not been run end-to-end.
Whats missing for launch: real domain + wildcard DNS decision, SMTP account,
SSLCommerz/Stripe merchant keys + sandbox proof payment, filled
`COMPANY_*`/`SUPPORT_*`/`SOCIAL_*`, lawyer-reviewed legal pages, backup cron +
restore drill, uptime/error monitoring. All owner/config items — zero code blockers.

### Documentation — 4.0/10
40 Markdown files is a lot of surface to keep true. Root reports are stale (above);
`docs/ROUTES.md` contains mojibake (`â€”` for em-dashes) from an encoding mishap in
generation; `app_version` still `2.0.0`. Fix: mark old reports superseded with a
banner, regenerate routes, bump version policy (Phase 5).

---

## 7. Finding register (prioritised)

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| F-01 | **P0** | Supplied logo/banners unused; site shows text-only wordmark + generic "O" favicon | `.logo` text (`theme.css:150`), `favicon.svg`, 0 refs to `assets/img` in frontend |
| F-02 | **P0** | No single brand mark — light/dark logos differ, banners use ≥3 more marks | §4.2 visual inspection of all 10 files |
| F-03 | **P0** | No og:image/canonical/theme-color/apple-touch/manifest — social shares are imageless | grep `frontend/` = 0 matches; `landing.html:8-14` |
| F-04 | **P0** | Banners would misrepresent templates if used as previews (garbled baked text, fictional UI) | §4.2, §5 |
| F-05 | P1 | Gallery loads 9–11 live iframes per page — slow on mobile data | iframe counts in `landing.html` (11) / `templates.html` (9) |
| F-06 | P1 | Preset variants are cosmetic tweaks; banner-promised sections (appointment, waitlist, gallery) don't exist | `content.py:339-386` |
| F-07 | P1 | Assets duplicated 2× in git (5.59 MB ×2), no derivative pipeline, no provenance record | MD5 match `docs/img Resource/` ↔ `frontend/assets/img/` |
| F-08 | P1 | Launch identity blank (company address/support/social) → unfinished legal/contact pages | `.env.example` COMPANY_ADDRESS/SUPPORT_*/SOCIAL_* empty |
| F-09 | P1 | Caddyfile/compose not launch-configured (placeholder domain, stack not e2e-proven) | `Caddyfile`, `docker-compose.yml:1-6` comment |
| F-10 | P2 | Stale docs (root reports, version `2.0.0`, ROUTES.md mojibake) mislead maintainers/clients | §6 Documentation |
| F-11 | P2 | CI/local test invocation broken from repo root (alembic shadowing); no lockfile | reproduced: 8 collection errors from root; `.github/workflows/ci.yml` uses root form |
| F-12 | P2 | Tracked runtime backups deleted in working tree — backup hygiene | `git status` shows `D backups/*.db` |
| F-13 | P2 | Template count copy flashes wrong number before JS runs | `landing.html:149` vs `templates.js:21` |
| F-14 | P3 | Footer social placeholders render as `{{SOCIAL_*}}` links when unset | `landing.html:387-393` |

**What is already professional (keep, don't remake):** backend security model,
billing/currency matrix, scheduler, media safety pipeline, Banglish i18n system,
panel information architecture, test/gate discipline, Docker hardening basics.
The remake is concentrated in **brand assets + gallery + share/SEO + launch config** —
exactly Phases 0–3 and 5 of the implementation plan.

---

## Appendix A — image file hashes (provenance)

MD5 (first 10) — source and frontend copy identical for every file:
`logo.jpeg 88b281f752` · `logo dark.jpeg fe12352ab9` · `Business Website.jpeg 71d3fcd9c6` ·
`clinic website.jpeg 52487b03e8` · `Landing Website.jpeg 2399a92981` ·
`Landing Waitlist Website.jpeg ca425d06d5` · `Portfolio Website.jpeg 86e62acc83` ·
`Portfolio bold Website.jpeg 4d500526af` · `shop website.jpeg dba4a54b71` ·
`shop fashion website.jpeg 7ec3b03414`.

## Appendix B — how this was verified

```bash
# tests (correct invocation)
cd backend && ..\.venv\Scripts\python.exe -m pytest tests -q   # 153 passed, 131s
# gates
..\scripts\check_banglish.py    # passed
..\scripts\check_contrast.py    # all pairs >= 4.5:1
# images: Pillow dimensions/mode + MD5 source↔frontend; visual read of all 10 files
# grep audits: assets/img refs (0), og:image/canonical/manifest (0), iframe counts (11/9)
```

*Next document: `IMPLEMENTATION_PLAN.md` — phased, file-level tasks to fix F-01…F-14.*
