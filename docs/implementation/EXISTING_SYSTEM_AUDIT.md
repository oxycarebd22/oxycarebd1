# OxyCare BD — Existing System Audit (code-verified)

> Phase 1 deliverable. Method: read the actual source (`backend/app/**`,
> `frontend/**`), then **ran the test suite** — do not trust `FINAL_PROJECT_REPORT.md`
> as proof. Where this audit and the old report disagree, this audit wins.
>
> | Item | Value |
> |---|---|
> | Audit date | 15 Dec 2026 |
> | Git HEAD | `091c2b0` (+ uncommitted UI work in tree — see §7) |
> | Test run this audit | `.venv\Scripts\python.exe -m pytest backend/tests -q` → **116 passed, 3 warnings, 96.47 s** |
> | App version | `2.0.0` (`backend/app/config.py`) |
> | Stack | FastAPI + SQLAlchemy 2 + Alembic + SQLite(dev)/Postgres(prod); vanilla JS frontend, no build step (`backend/requirements.txt`) |

Classification legend: ✅ Implemented & verified · ◐ Implemented, needs improvement ·
◑ Partially implemented · ○ UI prototype only · — Not implemented · ⛔ Blocked by external dependency.

---

## 1. Verdict in one paragraph

OxyCare is a **working multi-tenant SaaS core** (auth, sites→publish, media,
billing/invoices, support, notifications, analytics, scheduler, admin) with
116 passing tests. It is **not yet a visual website builder**: sites are
single-page, edited through a 6-field form, rendered from 4 fixed templates,
with no pages/sections/CMS, no commerce backend, and custom domains as a plan
flag. The gap to Wix Studio/Duda/Webflow/Framer is builder depth, not platform
operations. Phase-by-phase evidence below.

## 2. Area-by-area audit

### 2.1 Public landing page — ◐ Implemented, needs improvement (forward work in tree)
- `frontend/landing.html` (~360 lines): sticky header w/ theme toggle,
  hero (badge, H1, sub, dual CTA, trust row, live-iframe device visual),
  6-step how-it-works, features grid w/ SVG icon badges, template gallery
  (category filter chips + search + count, preview modal w/ device switch),
  pricing (live from `/api/plans`, compare table), security section, FAQ
  (`<details>`), CTA band, footer. CSS `landing.css`; JS `landing.js` + `templates.js`.
- Verified present: all sections above in current tree (grep: `id="how|features|templates|pricing|security|faq"`).
- Gaps: no social-proof/testimonials/logo strip (deliberately — no real customers yet;
  honest-copy rule), no per-category sub-landing pages. Remaining polish tracked in gap analysis M1-era UI work.

### 2.2 Registration & login — ✅
- `routers/auth.py`: register/login/MFA/refresh/logout/logout-all, verify-email,
  resend, forgot/reset, change-password, sessions list/revoke, `/api/me/*`
  (usage/preferences/export/activity). Rotating refresh families + reuse-theft
  revocation, TOTP 2FA (admin-required in prod), lockout (`services/security_ops.py`).
- Panel auth screen in `frontend/index.html` + `panel/app.js`; `?mode=register` deep link works via router.

### 2.3 Customer dashboard — ✅ (with editor caveat §2.7)
- Panel SPA (`assets/js/panel/`, `routes.json` 20 routes): overview (KPIs/charts),
  sites, editor, media, billing, invoices, support, notifications, settings,
  security views — each lazy-loaded ES module. Real API data throughout (no mock payloads found).

### 2.4 Admin / staff / super-admin — ✅
- `routers/admin.py`: users CRUD/force-reset/sessions, sites suspend/unsuspend,
  employees, plans (create/update/archive), payments verify/reject, audit+CSV,
  analytics overview (MRR/revenue/conversion/churn/funnel per currency),
  reconciliation, system health, CSV exports, announcements, canned replies.
- `GET /api/employee/dashboard|users` for staff queue. Roles `user|employee|admin|super_admin`
  enforced server-side (`deps.py:require_role`); permission-matrix tests exist (`test_wave5_matrix.py`).

### 2.5 Website editor — ◐ (functional form editor; not a visual builder)
- `views/editor.js` (240 lines): title/hero/template/color(+hex sync + contrast
  check)/hero-image/source-lang fields; autosave draft (800 ms debounce) +
  saves indicator + Ctrl+S + beforeunload guard; live preview via token
  endpoint in sandboxed iframe; **device toggle mobile/tablet/desktop**
  (container classes `preview-mobile|tablet|wide`, `editor.js:68-84`);
  template gallery picker; tabs: Editor / Analytics / Versions / Settings
  (rename, soft-delete, restore).
- Missing vs competitors: no sections, no drag/drop, no per-breakpoint styles,
  no typography controls, no multi-page. This is the #1 product gap (M1).

### 2.6 Four template types — ◐
- `render.py`: `business|portfolio|shop|landing` distinct layouts, HTML-escaped,
  `#RRGGBB`-validated color, OG tags, bn-mix/en resolution, category accents.
- Shop is **presentation-only by explicit note** (`render.py:263-264`):
  "no product/order backend exists for published shops… never a checkout."
- Exactly 1 layout per category; no variants.

### 2.7 Template preview system — ✅
- Public `/templates/{tpl}/preview` (`routers/public.py`) + per-site preview
  tokens (`POST /api/sites/{id}/preview` → sandboxed iframe). Used by landing
  hero/gallery and editor. Draft content never leaks to live URL.

### 2.8 Publishing — ✅
- `services/publish.py`: render → atomic write `published_sites/<sub>/index.html`
  → `site_versions` snapshot. Plan-limit + verified-email gates
  (`services/plans.py`). Unpublish/suspend/soft-delete → visitors 404 instantly;
  rollback per version. Served at `/site/<subdomain>/`; subdomain routing flag
  exists (`security_headers.py:SubdomainMiddleware`, `SITE_ROUTING`) — ⛔ unproven on real DNS.

### 2.9 Media library — ✅
- `routers/media.py`: upload caps, magic-byte sniffing, Pillow re-encode
  (EXIF strip), thumbnails, random `public_id` URLs, alt text, plan storage
  quotas; delete clears hero + republishes affected sites. View `media.js`.

### 2.10 Subscription & billing (platform's own) — ✅ code / ⛔ live keys
- Plans Free ৳0 / Pro ৳499 ($9) / Business ৳1,499 ($25), monthly (`bootstrap.py:16-18`);
  site-count + storage enforced; over-limit policy keeps live sites up.
- Manual bKash/Nagad/bank orders → admin verify/reject(reason) → subscription+invoice.
- Online: SSLCommerz BDT-only / Stripe USD-only enforced server-side (`money.py`
  canonical units); webhooks idempotent (`webhook_events.event_id` unique);
  invoices `OXY-YYYY-000001` once per source.
- Honest limits verified in code: no yearly billing, no gateway auto-renewal,
  no refunds/proration; Paddle = `HTTPException(501)` stub (`services/billing.py:202`).

### 2.11 Analytics — ✅ (visitor) / ◐ (commerce: n/a until Shop)
- Cookieless: buffered counters (30 s flush), daily salted unique hashes,
  bots/referrers/devices → `site_stats_daily` (`services/analytics.py`);
  owner endpoint `/api/sites/{id}/stats`; editor analytics tab charts it.
- Platform analytics (MRR/funnel/churn) in admin — real aggregations (`services/dashboard.py`).

### 2.12 Notifications — ✅
- Typed deduped inbox (`dedupe_key` unique, keys+params rendered in reader lang),
  unread count/read/read-all; announcements w/ schedule window (`routers/inbox.py`).

### 2.13 Scheduler — ✅
- In-process asyncio jobs w/ DB locks (`job_locks`), runs in `job_runs`:
  subscription expiry → Free downgrade, 7d/1d warnings, analytics flush
  (`services/jobs.py`). `SCHEDULER_ENABLED` gate.

### 2.14 Database & migrations — ✅
- 26 tables (`models.py`: User, Plan, Site, PaymentOrder, Ticket, Media,
  TicketReply, PaymentSession, WebhookEvent, Subscription, Translation,
  ContactMessage, RefreshSession, AuthToken, AuditLog, SecurityEvent, Invoice,
  Notification, SiteStatDaily, VisitorHash, SiteVersion, JobRun, JobLock,
  ActivityEvent, Announcement, CannedReply). Alembic 0001–0003; SQLite backup
  before migrate (`migrate.py`); prod refuses default secrets (`config.py` guard).
- **No tables for:** pages/sections, products/orders/variants/collections,
  custom_domains, site_members, api_keys/webhook_endpoints. (M1/M4/M7 gaps.)

### 2.15 Security — ✅
- PBKDF2-600k (+legacy rehash), JWT access + rotating refresh families,
  single-use hashed verify/reset tokens, TOTP+recovery codes, lockout,
  rate limiting, append-only audit, CSP/headers/6 MB body cap, docs hidden in
  prod, media pipeline (§2.9), data export. Dedicated regression file
  `test_security_lab.py` (part of the 116).

### 2.16 Docker / Caddy — ◐
- `Dockerfile` (python:3.12-slim, non-root, healthcheck) build/run-tested per report.
- `docker-compose.yml`: db(postgres:16)+app+caddy; **full stack config-only, not yet run end-to-end** (file header says so).
- `Caddyfile`: placeholder `yourdomain.com`; wildcard subdomain/custom-domain TLS = ⛔ launch step.

### 2.17 Responsive behaviour — ✅
- Gates: screenshots 360/768/1280 × bn/en × light/dark (`docs/screenshots/v2/`),
  `check_contrast.py` (WCAG), `check_links.py` (zero dead controls, live server),
  `test_wave4_ui.py`. Reduced-motion block in `theme.css:143-145`.

### 2.18 i18n / translation — ✅ (platform) / ◐
- Banglish default (`bn-mix`), English via `?lang=en`/cookie; dictionaries w/
  parity enforced by `check_banglish.py`; per-site bilingual content +
  auto-translate cache w/ glossary protection (`translate.py`), provider
  default `none`; failures never block publish.

## 3. Route surface (verified by grep of `@router.*`)
9 routers: auth (16 routes), admin (28), billing (15), sites+media (13+2),
tickets (12), inbox (9), public (health, previews, `/site/{sub}/`, contact),
pages (7 static pages + sitemap/robots). Full generated list: `docs/ROUTES.md`.

## 4. What the old report got right/wrong
- **Right:** architecture, counts (116 tests / 26 tables — re-verified today), honest limits.
- **Stale risk:** `PROJECT_ANALYSIS_REPORT.md` predates v2 (18 tests/10 tables) — ignore its numbers.
- **This audit adds:** editor is form-based (not visual), shop has no backend,
  custom-domain = flag only, full compose stack unrun, working tree carries
  uncommitted landing/UI work (§7) — any redesign must build on it, not overwrite it.

## 5. External blockers (not code defects)
SSLCommerz/Stripe merchant keys · real domain/VPS/DNS+TLS · SMTP account ·
lawyer review of legal drafts (`/terms /privacy /refund /cookies` exist as drafts).

## 6. Test evidence
`116 passed, 3 warnings in 96.47s` (this audit, current tree). Re-run after any
change in this programme; gates: pytest · ruff · `check_banglish.py` ·
`check_links.py` (server up) · `check_contrast.py`.

## 7. Working-tree warning (important for Phase 3)
`git status` at audit time: 31 files modified + untracked `frontend/templates.html`,
`frontend/assets/js/templates.js`, `docs/ui-ux-upgrade/`, `FINAL_PROJECT_REPORT.md`,
`CLIENT_PRESENTATION.html` — a prior landing/UI upgrade in flight (809 insertions).
**Phase 3 must preserve and build on this work**, editing additively and re-running
the zero-dead-controls audit. Do not reset/checkout these files.
