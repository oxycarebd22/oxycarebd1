# Upgrade V2 progress

Resume protocol: start at the first unfinished wave. Commit per wave.
Last updated: 2026-12-15 (Wave 6 done — release ready).

## Wave checklist

- [x] Wave 0 — Audit and reconcile (docs only) — commit below
- [x] Wave 1 — Architecture and foundation
- [x] Wave 2 — Security and account hardening
- [x] Wave 3 — Data and billing backbone
- [x] Wave 4 — UI/UX v2
- [x] Wave 5 — Role dashboards wired to real data
- [x] Wave 6 — Quality and release readiness
- [ ] Wave 2 — Security and account hardening
- [ ] Wave 3 — Data and billing backbone
- [ ] Wave 4 — UI/UX v2
- [ ] Wave 5 — Role dashboards wired to real data
- [ ] Wave 6 — Quality and release readiness

## Status

- Done: Waves 0–5. Wave 4: ES-module panel (shell/hash router driven by
  `routes.json`, lazy views, components incl. DataTable/Modal/palette,
  hand-written SVG charts), editor with live preview/drafts/versions,
  media library, billing/invoices, support/notifications/settings/security
  pages, staff + admin dashboards. Homepage v2 (real template previews,
  FAQ, live plan table, OG/JSON-LD, sitemap/robots). Perf: initial JS
  12.9 KB gzip, CSS 6.1 KB gzip.
- Wave 5 remainder (this commit): permission-matrix test over every
  OpenAPI operation (401 unauthenticated / 403 wrong role, explicit
  public allow-list in `docs/SECURITY.md`), production docs disabled,
  `scripts/seed_demo.py` (refuses production, idempotent, clearly
  marked), CSV exports with injection guard + audit entries.
  114 tests pass, ruff clean.
- Wave 6 (this commit): Playwright e2e flow + 12 screenshots
  (`docs/screenshots/v2/`), load smoke (p50≈86 ms, p95≈129 ms, zero lost
  analytics hits), pip-audit clean + bandit (8 LOW, dispositioned),
  tracked-files secrets scan clean, feature-flagged subdomain routing
  (Host-tested, DNS/TLS untested), Docker hardening (config only,
  untested), full documentation set (`ARCHITECTURE`, `API`, `SECURITY`,
  `SECURITY_SCAN`, `RUNBOOK`, `CHANGELOG`, `VERSION`, `requirements.lock.txt`).
  Fresh-copy cold start 63.1 s (venv 4.9 + pip 42.2 + boot 16.1).
- In progress: none. **All waves complete.**
- Next: owner decisions (see final report §10) — branch remains unpushed.

## Wave commits

| Wave | Commit | Message |
|---|---|---|
| 0 | c4f1d1b | `docs: baseline for upgrade v2` |
| 1 | 00c6099 | `feat(wave-1): modular app factory, Alembic, API conventions` |
| 2 | 206d753 | `feat(wave-2): sessions, headers, lockout, 2FA, audit, media hardening` |
| 3 | 0738fc6 | `feat(wave-3): invoices, scheduler, notifications, analytics, drafts, tickets v2` |
| 4 | 13a0cff | `feat(wave-4): UI/UX v2 shell, router, components, charts, dashboards` |
| 5 | d20abd2 | `feat(wave-5): permission matrix, demo seed, security docs` |
| 6 | (this commit) | `feat(wave-6): e2e, load/security scans, subdomain flag, Docker, docs` |

## Notes for the next run

- Default bootstrap password **is** still in force (verified, Wave 0) and
  `.env` JWT secret is random 48 chars. See `BASELINE_V2.md` truth checks.
- Local Git only — do not fetch/pull/push. Branch stays unpushed.
- Allowed new deps installed in `.venv`: alembic, Pillow (13.x for Python
  3.15), segno, ruff. Pin them in `requirements.txt` during Wave 1.
