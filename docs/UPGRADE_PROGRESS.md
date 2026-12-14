# Upgrade V2 progress

Resume protocol: start at the first unfinished wave. Commit per wave.
Last updated: 2026-12-15 (Wave 3 done; next Wave 4).

## Wave checklist

- [x] Wave 0 — Audit and reconcile (docs only) — commit below
- [x] Wave 1 — Architecture and foundation
- [x] Wave 2 — Security and account hardening
- [x] Wave 3 — Data and billing backbone
- [ ] Wave 2 — Security and account hardening
- [ ] Wave 3 — Data and billing backbone
- [ ] Wave 4 — UI/UX v2
- [ ] Wave 5 — Role dashboards wired to real data
- [ ] Wave 6 — Quality and release readiness

## Status

- Done: Waves 0–3. Wave 3: unified invoices (+backfill) with sequential
  numbers, manual-payment txn uniqueness/reject+t timeline, verify creates
  subscription+invoice+notification, scheduler/jobs with DB locks,
  notifications/activity/announcements, cookie-less analytics, drafts/
  preview/versions (last 10), soft-delete/restore + data export, tickets v2
  (user replies, internal notes, assignee, canned replies), contact workflow.
  Alembic 0003_data. 98 tests pass (both orders), ruff clean.
- In progress: none.
- Next: Wave 4 (UI/UX v2: routes.json shell/router, components, charts,
  command palette, editor with live preview, media library, billing/security
  pages, homepage v2).

## Wave commits

| Wave | Commit | Message |
|---|---|---|
| 0 | c4f1d1b | `docs: baseline for upgrade v2` |
| 1 | 00c6099 | `feat(wave-1): modular app factory, Alembic, API conventions` |
| 2 | 206d753 | `feat(wave-2): sessions, headers, lockout, 2FA, audit, media hardening` |
| 3 | (this commit) | `feat(wave-3): invoices, scheduler, notifications, analytics, drafts, tickets v2` |

## Notes for the next run

- Default bootstrap password **is** still in force (verified, Wave 0) and
  `.env` JWT secret is random 48 chars. See `BASELINE_V2.md` truth checks.
- Local Git only — do not fetch/pull/push. Branch stays unpushed.
- Allowed new deps installed in `.venv`: alembic, Pillow (13.x for Python
  3.15), segno, ruff. Pin them in `requirements.txt` during Wave 1.
