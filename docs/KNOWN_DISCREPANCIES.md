# Known discrepancies

## Commit `0df4537` message vs code (verified Wave 0, 2026-12-15)

Commit `0df4537` ("feat(i18n): introduce Banglish default locale…", pushed by
another session) claims the following, **none of which is backed by code** in
`backend/app/` or `frontend/` at baseline (grep for `redis`, `healthz`,
`api/langs` returned no files; live TestClient probes confirm):

| Claim in commit message | Verified reality |
|---|---|
| "Redis caching for customer sites" | No Redis import, env var, or client anywhere. Translation cache is the DB `translations` table (`translate_cached`). |
| "Expose `/healthz` … endpoints" | `GET /healthz` → 404 (SPA 404 page). Real health route is `/api/health`. |
| "Expose `/api/langs` endpoints" | `GET /api/langs` → 404 JSON. Languages are negotiated via `?lang=` / cookie, no discovery endpoint. |
| "translation UI modal in admin" (side-by-side editing) | Panel has per-language fields via site editor translations JSON; no dedicated modal in current `panel.js` (checked baseline). Unverifiable as a distinct modal — treat as not implemented. |
| "Update email notifications to use Banglish by default" | Only expiry-warning email is Banglish; other mail paths (contact notification) are English. Partially true. |
| "Bump DB schema … TranslationCache model via migration helper" | Model is named `Translation` (table `translations`); `migrations.py` helper existed. Name in message is inaccurate, substance true. |

History was **not** rewritten (commit is pushed on origin). This file is the
fix, per Upgrade V2 §W0.2.

## Other baseline discrepancies corrected in Wave 0

- Previous analysis once called the default JWT secret "custom": at baseline
  `.env` `JWT_SECRET` is a random 48-char value (non-default, verified by
  length + inequality to the built-in default; value never printed), while
  `BOOTSTRAP_ADMIN_PASSWORD` in `.env` **is** the built-in default
  (`admin12345`, length + equality check only) and the seeded super-admin's
  stored hash verifies against `admin12345` (`True`). So the default bootstrap
  password **is** still in force at baseline. → Wave 2.6 `must_change_password`.
- `docs/DECISIONS.md` (pre-V2) says plan limits are "displayed but not
  enforced" — true at baseline; Upgrade V2 Wave 2.10 changes this.
- README "62 tests" — verified true at baseline (see `BASELINE_V2.md`).
