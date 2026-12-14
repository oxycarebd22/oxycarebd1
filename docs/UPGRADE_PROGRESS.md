# Upgrade V2 progress

Resume protocol: start at the first unfinished wave. Commit per wave.
Last updated: 2026-12-15 (Wave 0).

## Wave checklist

- [x] Wave 0 — Audit and reconcile (docs only) — commit below
- [ ] Wave 1 — Architecture and foundation
- [ ] Wave 2 — Security and account hardening
- [ ] Wave 3 — Data and billing backbone
- [ ] Wave 4 — UI/UX v2
- [ ] Wave 5 — Role dashboards wired to real data
- [ ] Wave 6 — Quality and release readiness

## Status

- Done: Wave 0. Baseline: 62 tests pass (both orders), Banglish gate green.
  Truth table + measurements in `docs/BASELINE_V2.md`; `0df4537`
  discrepancies in `docs/KNOWN_DISCREPANCIES.md`; routes in `docs/ROUTES.md`.
- In progress: none.
- Next: Wave 1 (modularise `main.py`, app factory, Alembic, conventions).

## Wave commits

| Wave | Commit | Message |
|---|---|---|
| 0 | (this commit) | `docs: baseline for upgrade v2` |

## Notes for the next run

- Default bootstrap password **is** still in force (verified, Wave 0) and
  `.env` JWT secret is random 48 chars. See `BASELINE_V2.md` truth checks.
- Local Git only — do not fetch/pull/push. Branch stays unpushed.
- Allowed new deps installed in `.venv`: alembic, Pillow (13.x for Python
  3.15), segno, ruff. Pin them in `requirements.txt` during Wave 1.
