# Changelog

## 2.0.0 — 2026-12-15 (Upgrade V2)

Foundation, security, data backbone, UI/UX v2 and role dashboards.
See `docs/UPGRADE_PROGRESS.md` for the wave-by-wave record and
`docs/API_CHANGELOG.md` for API changes.

- **Wave 0** Baseline audit (`docs/BASELINE_V2.md`, truth checks,
  `docs/KNOWN_DISCREPANCIES.md` for commit `0df4537`).
- **Wave 1** Modular backend with app factory, Alembic migrations,
  error/pagination conventions, canonical money helper, modern password
  hashing with rehash-on-login, request-id observability, ruff tooling.
- **Wave 2** Hardened sessions (rotating HttpOnly refresh cookies),
  CSP/security headers, rate limiting + DB lockout, email
  verification/reset, TOTP 2FA, bootstrap forced password change,
  append-only audit/security logs, admin self/last-super/fresh-auth
  guards, hardened media (public ids, re-encode, quotas), plan-limit
  enforcement, `docs/SECURITY_LAB.md`.
- **Wave 3** Unified invoices, correct manual payments (txn uniqueness,
  reject flow, subscription+invoice on verify), scheduler/jobs,
  notifications/activity/announcements, cookie-less analytics,
  drafts/preview/versions, soft-delete + data export, tickets v2.
- **Wave 4** UI/UX v2: ES-module panel shell + hash router
  (`routes.json`), component library, hand-written accessible SVG
  charts, command palette, live-preview editor, media library,
  billing/invoice printing, support/notifications/settings/security
  pages, homepage v2 (real template previews, FAQ, sitemap/robots).
- **Wave 5** Role dashboards on real data with defined KPIs, admin
  users/plans/payments (incl. reconciliation), audit views, system
  health, guarded CSV exports, permission-matrix test, demo seed.
- **Wave 6** Playwright e2e + screenshots, load smoke, pip-audit/bandit
  scans, feature-flagged subdomain routing, Docker hardening,
  documentation set (`ARCHITECTURE`, `API`, `SECURITY`, `RUNBOOK`).

Pre-2.0 history lives in packaged prompt versions and git log
(`feature/redesign-bilingual` branch).
