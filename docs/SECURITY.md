# Security model

Companion documents: `docs/SECURITY_LAB.md` (hands-on demonstrations),
`docs/ERROR_CODES.md`, `docs/DECISIONS.md`.

## Controls in place (Wave 2 + Wave 5)

- **Sessions:** 15-minute JWT access tokens held in panel memory; rotating
  HttpOnly `oxy_rt` refresh cookies (`SameSite=Strict`, path `/api/auth`)
  with reuse detection that revokes the whole token family. Real logout,
  logout-all, per-device session list/revoke (own + admin views).
- **2FA:** stdlib TOTP (RFC 6238) + hashed single-use recovery codes;
  required for `admin`/`super_admin` when `REQUIRE_ADMIN_2FA=true`
  (default true in production). Limited-scope enrol token until enrolled.
- **Lockout + rate limiting:** DB lockout (5 failures → 15 min) works
  across workers; per-process in-memory `RateLimiter` guards login,
  register, reset, resend, MFA, test-email, upload, checkout, contact.
  Its single-process limitation is documented on the class.
- **Headers/CSP:** panel CSP (`script-src 'self'`, `frame-ancestors 'none'`),
  generated-site CSP (`default-src 'none'`), `nosniff`,
  `Referrer-Policy`, `Permissions-Policy`, HSTS on HTTPS, body-size limit.
  No inline script/style on panel or public pages (SVG `style` attributes
  in the i18n JSON block are data, not code).
- **Accounts:** password policy (min 8, vendored common-password list,
  no email local-part), hashed single-use verify/reset tokens, generic
  anti-enumeration responses, forced change for the default bootstrap
  password, fresh-auth (≤10 min) for role changes/employee creation,
  self-suspend/demote and last-super-admin guards.
- **Audit:** append-only `audit_logs` + `security_events` for every admin
  action (user/plan/payment/site/employee/export/system), CSV export with
  injection guard. No update/delete endpoints exist.
- **Media:** random public ids (numeric route 404), magic-byte validation,
  Pillow re-encode (EXIF strip), decompression-bomb cap, thumbnails,
  per-plan storage quota, atomic publishes with compensating cleanup.
- **Production:** default secrets refused at startup; API docs/OpenAPI
  disabled in production; migrations back up SQLite before upgrading.

## Public-route allow-list (permission matrix)

Every route not listed here requires a valid access token, and
role-restricted routes additionally require the right role
(`docs` permission-matrix test: `backend/tests/test_wave5_matrix.py`).

Public by design (no token):

| Route | Why |
|---|---|
| `GET /`, `/landing`, `/templates`, `/app`, `/about`, `/contact`, `/terms`, `/privacy`, `/refund`, `/cookies`, `/_styleguide` (dev only) | HTML pages (auth screen is interactive but data requires tokens) |
| `GET /api/health` | Liveness probe; returns only `{status, database}` |
| `GET /api/plans`, `GET /api/announcements/active` | Marketing/public data |
| `POST /api/contact` | Public contact form (honeypot + rate-limited) |
| `POST /api/auth/register|login|forgot-password|reset-password|verify-email` | Credential endpoints themselves (validated; login is rate-limited + locked out) |
| `POST /api/auth/mfa` | Carries its own short-lived challenge token, not an access token |
| `POST /api/auth/refresh` | Carries the HttpOnly refresh cookie (`SameSite=Strict` + `Origin` check) |
| `POST /api/auth/logout` | Idempotent revoke-if-present; clears the cookie either way |
| `POST /api/payments/webhook/sslcommerz|stripe` | Gateway callbacks, authenticated by signature/validation server, idempotent by event id |
| `GET /site/<sub>/`, `GET /site/<sub>/<page>`, `GET /media/<public_id>`, `GET /templates/<tpl>/preview` | Published/customer content addressed by unguessable public ids; M1 subpages are slug-regex only (`[a-z0-9-]{1,40}`) |
| `GET /api/public/sites/<sub>/products` | Shop-1: active products only, and only for a published shop site (404 otherwise) |
| `POST /api/public/sites/<sub>/leads` | Phase 4.1/4.2 appointment/waitlist forms: only when the published site has a visible section of that kind (404 otherwise); honeypot + rate-limited, waitlist dedupes per (site, email); owner inbox (`/api/sites/<id>/messages*`) requires editor+ role |
| `GET /site/<sub>/sitemap.xml`, `GET /site/<sub>/robots.txt` | M2 per-site SEO files generated at publish; 404 unless the site is published |
| `GET /api/domains/check?domain=` | M3 Caddy on-demand TLS ask: 200 only for DNS-verified active custom domains (boolean only, no site data) |
| `X-API-Key` header (selected endpoints) | M8a scoped API keys: hash-only storage, read/write scopes enforced per endpoint; key management itself is Bearer-session-only |
| `GET /sitemap.xml`, `/robots.txt`, `/assets/*` | Static public assets |
| `/docs`, `/redoc`, `/openapi.json` | Development only (disabled in production) |
| `GET /api/dev/outbox` | Development/e2e test hook only; returns 404 when `APP_ENV=production` |

Everything else returns `401` without a token and `403` for the wrong role.
