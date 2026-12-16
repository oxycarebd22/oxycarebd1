# Decisions and assumptions

## Language (Banglish correction, overrides the master prompt §7)

- **Assumption:** “Bangla-English mixed” means Bengali **script** with English
  technical terms (not Bangla in Latin letters). If Roman-script Banglish is
  wanted instead, only `frontend/assets/i18n/bn-mix.json` changes.
- Default locale is `bn-mix` for every visitor; there is no visible language
  button (`SHOW_LANG_SWITCH=false` by default). Plain English is available only
  via `?lang=en` (persisted in the `oxy_lang` cookie for one year).
- `<html lang="bn" data-style="mix">` for Banglish pages, `lang="en"` for English.
- Latin digits everywhere; money via `Intl.NumberFormat("en-US")`
  (BDT major units `৳499`, USD cents `$9.00`); dates like `15 Dec 2026`.
- `bn.json` (pure Bangla) was never created; the legacy translation key `bn` is
  accepted on input and normalised to `bn-mix`.

## Glossary additions (correction §3.2 test applied)

Kept in English (not in the §3.1 list, but everyday Bangladeshi tech speech):
**Billing, Manual, Online, coding, address, device, bank, click, update, hero
(lowercase in template descriptions), grid, section, layout, look, promise,
upgrade, auto-filled, yearly, transaction** (as “Transaction ID”).
Written in Bangla script: welcome, questions, everyday verbs/connectors
(বেছে নিন, তৈরি করুন, দেখুন, পাঠান, শেয়ার করুন…).
Brand `OxyCare BD` is never transliterated. One spelling per term:
`Sign up` (never “Signup”), `Login` (never “Log in”), `bKash`.

Forbidden transliterations enforced by `scripts/check_banglish.py`:
ওয়েবসাইট, ড্যাশবোর্ড, পাবলিশ, টেমপ্লেট, লগইন, ইনভয়েস, সাবডোমেইন, ড্রাফট,
প্ল্যান, সাইট, টিকেট, মিডিয়া, সাপোর্ট, পেমেন্ট, ইমেইল, ডোমেইন, অ্যাকাউন্ট, বিলিং.

## Fonts

Inter (400–800) and Noto Sans Bengali (400–700), latin + bengali subsets, were
downloaded from Google Fonts and bundled locally under
`frontend/assets/fonts/` with `font-display: swap`. No runtime Google Fonts
dependency. Stack: `"Inter","Noto Sans Bengali","Hind Siliguri","Nirmala UI",system-ui,sans-serif`.

## Auto-translation providers

Adapters implemented for `libretranslate`, `deepl`, `google`, and `custom_http`
per each provider's documented HTTP shape; none has been verified against a
live account in this environment (no credentials). Unknown providers raise
`NotImplementedError`; all transport failures return `None` and never block
saving/publishing. Default provider is `none`.
`custom_http` contract: POST JSON `{text, source, target, source_lang,
target_lang}` (Bearer key if set); response JSON may carry the result under
`translated_text`, `translatedText`, `text`, `result`, or `translation`.
Glossary terms are token-protected (`⟦Tn⟧`) before sending; a missing or
duplicated token discards the translation. The cache stores the tokenised
translation keyed by the tokenised-text hash.

## Launcher

`START_HERE.bat` delegates the server window to `run_server.bat` (avoids nested
quote parsing in `start … cmd /c`). The health poll is a single PowerShell loop
(60 × 500 ms). A busy port 8000 that is not this app is reported and exits.
During the first live test the project `.env` still contained the template JWT
secret; the launcher replaced it with a random 48-character secret (never
printed) as designed.

## Payments

Gateway ⇒ currency is enforced server-side (SSLCommerz=BDT major units,
Stripe=USD cents, Paddle=USD stub returning 501). The panel derives the
currency from the gateway choice so an invalid pair cannot be selected.
Invoices show the plan name and a currency-correct display amount.

## Scope choices

- Plan/storage limits are **displayed** in the panel overview but not enforced
  (master prompt out-of-scope list).
- Contact-form rate limiting is in-memory per IP (5 / 10 min), as allowed.
- Static-check audit treats an `id`/`data-view` referenced in the page's
  scripts as wired (event-listener binding instead of inline `onclick`).
- Playwright was installed into the local `.venv` for screenshot verification
  only; it is **not** in `backend/requirements.txt`.
- Screenshots: `docs/screenshots/` (home/panel/generated site at
  360/768/1280 px, Banglish/English, light/dark; zero horizontal overflow).

## Process note

Commit `0df4537` on this branch (containing the Phase 2/UI work plus backend
i18n/translate/render) was created and pushed by another session working in the
same workspace; its message overstates some details (Redis, `/healthz`,
translation modal) that are **not** implemented. History was not rewritten.
Later commits are accurate. The branch is left unpushed from `aa010e7` onward
by this session.

## Upgrade V2 — Wave 1

- **App-factory/settings sync:** routers/services extracted from the monolith
  keep reading legacy `config.*` globals. `create_app(Settings)` stores
  per-app settings/engine on `app.state`; request middleware re-syncs the
  legacy globals only when the active app changes (so existing tests that
  monkeypatch `config.*` keep working). `deps.get_db/get_current_user` always
  use the running app's state — two apps in one process do not share DB state
  (proven by test). Legacy `app.main:app`, `init_db()`, `format_amount`,
  `utcnow` re-exports retained.
- **Alembic baseline is idempotent** (creates missing tables, adds missing
  columns, backfills USD prices), so existing `create_all` databases reach
  head via upgrade (stamp-equivalent) and partial legacy databases also
  upgrade. SQLite backup (`<dbdir>/backups/`, newest 5) runs before upgrade.
  `app/migrations.py` deleted; `app/migrate.run_migrations(engine)` is the
  compat entry used by the updated migration tests. Pillow pinned `<14`
  (Python 3.15 needs 13.x wheels; spec allowed Pillow without a range).
- **Production schema changes use Alembic only:** application startup runs
  migrations when `AUTO_MIGRATE=true` and never calls `create_all`; with
  `AUTO_MIGRATE=false`, the operator owns the migration step and the app
  starts against an already-provisioned schema.
- **Canonical entitlement:** an active `subscriptions` row is the source of
  truth for the user's current paid entitlement. `users.plan_id` remains a
  compatibility field and must be kept synchronized by payment verification,
  expiry downgrade, and admin plan updates. Existing-paid-plan limits resolve
  from the active subscription first, then fall back to `users.plan_id`.
- **Pagination:** legacy list endpoints keep plain-list responses unless
  `page`/`page_size` is passed (then the Section-6 envelope). This avoids
  breaking the 62 pre-existing tests/panel while giving dashboards the
  envelope. Recorded in `docs/API_CHANGELOG.md`.
- Ruff ignores `E702` (pre-existing semicolon style in extracted legacy code)
  and `E741`; everything else enabled (E, F, I) is clean.

## Upgrade V2 — Wave 2

- **Over-limit policy (W2.10):** after a downgrade, existing sites keep
  working; creating a site, newly publishing a draft beyond the limit, or
  uploading beyond the storage quota is blocked with structured
  `plan_limit_*` errors. UI shows an "over limit" notice (Wave 4).
- **Email verification is enforced strictly** (publish/buy blocked until
  verified, including in development). Legacy test auth helpers were updated
  to consume the dev-outbox verification email; functional behaviour follows
  the spec rather than a dev-mode exemption.
- **Rate-limit sizing:** register is limited generously (120/min/IP) because
  shared-IP environments (NAT, test runners) would otherwise lock out real
  users; brute-force protection relies mainly on DB lockout (5 → 15 min),
  which unlike the in-memory limiter works across workers. The in-memory
  `RateLimiter` single-process limitation is documented on the class.
- **TOTP secrets** are stored encrypted (stdlib authenticated encryption
  derived from `JWT_SECRET`); recovery codes are stored only as hashes.
- **Test bootstrap password** changed to `AdminPass123!` in
  `backend/tests/conftest.py` only (real `.env` untouched — the real
  bootstrap admin still has the default password and will be forced to
  change it on first login, per W2.6). Legacy tests' passwords were updated
  from `password123` to policy-passing `Password123!`.
- **Interim panel MFA/token handling (Wave 2):** `panel.js` keeps the access
  token in memory and silently refreshes via the cookie; MFA completion uses
  a temporary prompt until the Wave-4 Security page replaces it. Inline
  styles in panel/public HTML+JS were replaced with CSS utility classes so
  the CSP holds; detailed components arrive in Wave 4.

## Upgrade V2 — Wave 3

- **Soft-delete policy (W3.7):** `DELETE /api/sites/{id}` sets `deleted_at`,
  moves generated files to `published_sites/_trash/<sub>-<ts>`, keeps the
  subdomain reserved (unique row remains), and is restorable for 30 days;
  the scheduler purges row + trash after 30 days. Deleted sites are hidden
  from owner lists/serving; admins still see them with `deleted_at`.
- **Invoice numbering:** `OXY-<year>-<6 digits>` from the max existing
  sequence for that year (per-source idempotency via
  `uq_invoice_source`); company details are snapshotted from env at issue.
  Legacy invoice responses keep `amount` (BDT major / USD cents), `plan_id`,
  `status="paid"`, plus new `amount_minor`/`amount_display`/`number`.
- **Scheduler locks** are DB rows with a 10-minute TTL but are released on
  job completion, so a 60s loop is not locked out by its own previous run;
  concurrent workers still cannot overlap the same job.
- **Analytics day** is the UTC date; the visitor salt rotates daily and
  hashes older than 2 days are purged by the scheduler. Buffer flushes
  every 30s in the scheduler loop and on app shutdown.
- **Tickets:** staff public reply → `pending` (waiting on user), user reply
  → `open`; internal notes never change status and are hidden from users.
  Reopen allowed within 14 days of `resolved_at`. Legacy behaviour change
  (users may now reply; previously staff-only) is recorded in
  `docs/API_CHANGELOG.md` and the legacy step-2 test was updated.

## Upgrade V2 — Wave 6

- **Scan tools** (`pip-audit`, `bandit`) were installed into the local
  `.venv` only for the Wave-6 scan pass; they are not runtime
  dependencies and were not added to `requirements.txt`. Results in
  `docs/SECURITY_SCAN.md` (pip-audit clean; bandit: 8 LOW, dispositioned).
- **Production docs** (`/docs`, `/redoc`, `/openapi.json`) are disabled
  when `APP_ENV=production`; the dev-only `/api/dev/outbox` e2e hook
  returns 404 in production (asserted by the matrix test).
- **Docker changes are config-only and untested here** (no Docker in this
  environment): non-root user, healthcheck, `service_healthy` gating,
  `${POSTGRES_PASSWORD:?...}` with no fallback default, Alembic files now
  copied into the image, `AUTO_MIGRATE` documented.
  _(Superseded in part by the post-release audit below: the image itself
  has since been built and run successfully; the full compose stack with
  Postgres/Caddy remains untested.)_

## Post-release audit fixes (2026-12-15)

Full-project audit found five defects, all fixed minimally:

- **Docker crash (real bug):** bare `docker run` crashed on startup with
  `PermissionError: '/published_sites'` — the default `PUBLISH_DIR`
  resolves outside `/app` in the image layout and the non-root user
  cannot create it (compose masked this via its env var). Fixed by
  setting `ENV PUBLISH_DIR=/app/published_sites` in the Dockerfile;
  verified by rebuild + bare run (health, home, login with cookie,
  Docker `HEALTHCHECK` → healthy).
- **E2E flake:** the screenshot loop reloaded the page per theme, racing
  the refresh boot (`.kpi` timeouts; `browser.close()` errors masked the
  root cause). Now themes flip via the real toggle button with a guarded
  close; two consecutive full e2e runs pass and light/dark screenshots
  verifiably differ.
- **Alembic deprecation:** added `path_separator = os` to
  `backend/alembic.ini` (warning gone from every test run).
- **`scripts/dev.ps1`:** removed a bogus first `Split-Path $ParentPath`
  line that errored on every invocation.
- **Favicon 404:** added `frontend/assets/favicon.svg` and icon links on
  all public/panel pages (console error eliminated).
- **Subdomain routing** (`SITE_ROUTING=subdomain`) is implemented and
  Host-header tested via `TestClient`; wildcard DNS/TLS/Caddy are
  documented in `docs/RUNBOOK.md` and marked untested here.
