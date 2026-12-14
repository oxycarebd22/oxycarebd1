# Upgrade V2 progress

Resume protocol: start at the first unfinished wave. Commit per wave.
Last updated: 2026-12-15 (Wave 1 done; next Wave 2).

## Wave checklist

- [x] Wave 0 — Audit and reconcile (docs only) — commit below
- [x] Wave 1 — Architecture and foundation
- [ ] Wave 2 — Security and account hardening
- [ ] Wave 3 — Data and billing backbone
- [ ] Wave 4 — UI/UX v2
- [ ] Wave 5 — Role dashboards wired to real data
- [ ] Wave 6 — Quality and release readiness

## Status

- Done: Waves 0–1. Wave 1: modularised `main.py` (1359 → <150 lines) into
  routers/services/schemas/deps, `create_app(Settings)` factory with isolated
  engine per app, Alembic baseline (idempotent; SQLite backup before upgrade),
  error envelope + request-id, Money helper, pbkdf2_sha256$600000$ hashing with
  legacy verify + rehash-on-login, ruff clean. 70 tests pass (both orders).
- In progress: none.
- Next: Wave 2 (sessions/CSP/rate-limit/2FA/audit/media hardening/Security Lab).

## Wave commits

| Wave | Commit | Message |
|---|---|---|
| 0 | c4f1d1b | `docs: baseline for upgrade v2` |
| 1 | (this commit) | `feat(wave-1): modular app factory, Alembic, API conventions` |

## Notes for the next run

- Default bootstrap password **is** still in force (verified, Wave 0) and
  `.env` JWT secret is random 48 chars. See `BASELINE_V2.md` truth checks.
- Local Git only — do not fetch/pull/push. Branch stays unpushed.
- Allowed new deps installed in `.venv`: alembic, Pillow (13.x for Python
  3.15), segno, ruff. Pin them in `requirements.txt` during Wave 1.
