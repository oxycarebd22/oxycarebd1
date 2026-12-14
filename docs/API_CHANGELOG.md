# API changelog

## Wave 2 (security — includes intentional breaking changes)
- **Sessions (D4):** login/register now return a 15-minute access token in
  `token` (same field) and set an HttpOnly `oxy_rt` refresh cookie
  (path `/api/auth`). New: `POST /api/auth/refresh` (rotation + reuse
  detection), `POST /api/auth/logout`, `POST /api/auth/logout-all`,
  `GET /api/auth/sessions`, `DELETE /api/auth/sessions/{id}`.
  Pre-upgrade 7-day JWTs remain acceptable until their `exp` (no scope).
- **MFA:** login may return `{mfa_required, mfa_token}` (5-min challenge →
  `POST /api/auth/mfa` with `code` or single-use `recovery_code`) or, for
  admins who must enrol, a limited-scope token (`mfa_enroll_required`) that
  can only reach `POST /api/auth/2fa/enroll|verify`. `POST /api/auth/2fa/disable`
  requires password + code.
- **Email verification/reset:** new `POST /api/auth/verify-email`,
  `POST /api/auth/resend-verification`, `POST /api/auth/forgot-password`
  (identical response either way), `POST /api/auth/reset-password` (revokes
  all sessions), `POST /api/auth/change-password`. Unverified users get
  `403 email_not_verified` on publish/checkout/manual-order.
- **Bootstrap admin:** `must_change_password` users get
  `403 password_change_required` everywhere except change-password/logout/me.
- **Fresh auth:** role changes and employee creation require auth within
  10 minutes (`403 fresh_auth_required`); self suspend/demote and removing
  the last active super_admin are rejected (codes `cannot_suspend_self`,
  `cannot_demote_self`, `last_super_admin`).
- **Rate limiting/lockout:** `429 rate_limited`; 5 failed logins lock the
  account 15 min (`401 invalid_credentials`, generic).
- **Headers:** CSP/`nosniff`/`Referrer-Policy`/`Permissions-Policy` (+HSTS on
  HTTPS) on all surfaces; body limit `413 payload_too_large`.
- **Media (breaking):** public URL is now `/media/<public_id>` (random
  12-char); numeric `/media/{id}` returns 404. Uploads are magic-byte
  validated + re-encoded; response gains `public_id`, `thumb_url`, `alt_text`.
- **Plan limits:** site create/publish and media upload enforce
  `403 plan_limit_sites` / `plan_limit_storage` (params: limit/used/plan).
  New `GET /api/me/usage`.
- **Health/debug:** `GET /api/health` returns only `{status, database}`;
  `/api/debug/connections` is admin-only (401/403 unauthenticated/wrong role).
- **Audit:** new `GET /api/admin/audit` (paginated envelope) +
  `GET /api/admin/audit/export.csv` (CSV-injection guarded).
- New error codes: `weak_password`, `invalid_mfa_code`, `invalid_mfa_challenge`,
  `mfa_not_enrolled`, `mfa_enroll_only`, `fresh_auth_required`,
  `password_change_required`, `email_not_verified`, `plan_limit_sites`,
  `plan_limit_storage`, `invalid_image`, `image_too_large`, `invalid_token`,
  `invalid_origin` (see `docs/ERROR_CODES.md`).

## Wave 1 (foundation, backwards compatible)
- Error responses gain additive `code`, `params`, `request_id` fields alongside
  the legacy `detail` (Section 6). Panel translates by `code` when present.
- Internal refactor (routers/services/app factory, Alembic) — no route,
  request, or response-shape changes in Wave 1.
- Pagination envelope helper added (`app/pagination.py`); legacy list
  endpoints keep returning plain lists unless `page`/`page_size` is passed,
  at which point they return the envelope. New Wave-3/5 endpoints always
  return the envelope; each such endpoint is listed here when added.
