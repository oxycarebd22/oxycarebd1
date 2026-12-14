# Upgrade V2 progress

Resume protocol: start at the first unfinished wave. Commit per wave.
Last updated: 2026-12-15 (Wave 4 done; Wave 5 endpoints landed with Wave 4, matrix/seed remain).

## Wave checklist

- [x] Wave 0 — Audit and reconcile (docs only) — commit below
- [x] Wave 1 — Architecture and foundation
- [x] Wave 2 — Security and account hardening
- [x] Wave 3 — Data and billing backbone
- [x] Wave 4 — UI/UX v2
- [ ] Wave 2 — Security and account hardening
- [ ] Wave 3 — Data and billing backbone
- [ ] Wave 4 — UI/UX v2
- [ ] Wave 5 — Role dashboards wired to real data
- [ ] Wave 6 — Quality and release readiness

## Status

- Done: Waves 0–4. Wave 4: ES-module panel (shell/hash router driven by
  `routes.json`, lazy views, components incl. DataTable/Modal/palette,
  hand-written SVG charts), editor with live preview/drafts/versions,
  media library, billing/invoices, support/notifications/settings/security
  pages, staff + admin dashboards wired to Wave-5 endpoints (analytics
  overview, user filters/detail, plans edit/archive, reconciliation,
  system health, CSV exports — delivered here since the UI needs them;
  Wave 5 adds the permission-matrix test + demo seed). Homepage v2
  (real template previews, FAQ, live plan table, OG/JSON-LD, sitemap/robots).
  Perf: initial JS 12.9 KB gzip, CSS 6.1 KB gzip. 109 tests pass, ruff clean,
  Banglish + link audits green, contrast ≥4.5:1 for all checked pairs.
- In progress: none.
- Next: Wave 5 remainder (permission-matrix test, `scripts/seed_demo.py`,
  seeded-render verification), then Wave 6.

## Wave commits

| Wave | Commit | Message |
|---|---|---|
| 0 | c4f1d1b | `docs: baseline for upgrade v2` |
| 1 | 00c6099 | `feat(wave-1): modular app factory, Alembic, API conventions` |
| 2 | 206d753 | `feat(wave-2): sessions, headers, lockout, 2FA, audit, media hardening` |
| 3 | 0738fc6 | `feat(wave-3): invoices, scheduler, notifications, analytics, drafts, tickets v2` |
| 4 | (this commit) | `feat(wave-4): UI/UX v2 shell, router, components, charts, dashboards` |

## Notes for the next run

- Default bootstrap password **is** still in force (verified, Wave 0) and
  `.env` JWT secret is random 48 chars. See `BASELINE_V2.md` truth checks.
- Local Git only — do not fetch/pull/push. Branch stays unpushed.
- Allowed new deps installed in `.venv`: alembic, Pillow (13.x for Python
  3.15), segno, ruff. Pin them in `requirements.txt` during Wave 1.
