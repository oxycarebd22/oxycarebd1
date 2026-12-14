# Upgrade V2 progress

Resume protocol: start at the first unfinished wave. Commit per wave.
Last updated: 2026-12-15 (Wave 2 done; next Wave 3).

## Wave checklist

- [x] Wave 0 — Audit and reconcile (docs only) — commit below
- [x] Wave 1 — Architecture and foundation
- [x] Wave 2 — Security and account hardening
- [ ] Wave 2 — Security and account hardening
- [ ] Wave 3 — Data and billing backbone
- [ ] Wave 4 — UI/UX v2
- [ ] Wave 5 — Role dashboards wired to real data
- [ ] Wave 6 — Quality and release readiness

## Status

- Done: Waves 0–2. Wave 2: rotating refresh sessions (D4) + reuse detection,
  CSP/security headers, rate limiting + DB lockout, email verify/reset,
  TOTP 2FA (+admin-required limited tokens), bootstrap must-change-password,
  audit/security logs, admin self/last-super/fresh-auth guards, media
  hardening (public ids, magic bytes, Pillow re-encode, thumbnails, quotas),
  plan enforcement, `docs/SECURITY_LAB.md` (8 items). 88 tests pass (both
  orders), ruff clean, Banglish gate green.
- In progress: none.
- Next: Wave 3 (invoices/manual payments/scheduler/notifications/analytics/
  drafts/versions/soft-delete/tickets v2).

## Wave commits

| Wave | Commit | Message |
|---|---|---|
| 0 | c4f1d1b | `docs: baseline for upgrade v2` |
| 1 | 00c6099 | `feat(wave-1): modular app factory, Alembic, API conventions` |
| 2 | (this commit) | `feat(wave-2): sessions, headers, lockout, 2FA, audit, media hardening` |

## Notes for the next run

- Default bootstrap password **is** still in force (verified, Wave 0) and
  `.env` JWT secret is random 48 chars. See `BASELINE_V2.md` truth checks.
- Local Git only — do not fetch/pull/push. Branch stays unpushed.
- Allowed new deps installed in `.venv`: alembic, Pillow (13.x for Python
  3.15), segno, ruff. Pin them in `requirements.txt` during Wave 1.
