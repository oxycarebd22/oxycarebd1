# AI EXECUTION PLAN — OxyCare BD

**Project:** OxyCare BD  
**Role:** Principal Software Engineer + Senior Backend Engineer + Application Security Engineer + DevOps Architect + QA Automation Engineer  
**Execution Mode:** Autonomous, Phase-by-Phase, Test-Driven  
**Start Date:** 2026-12-16  
**Branch:** main (behind origin/main by 19 commits, clean tree)

## Overall Mission
Transform the existing OxyCare BD application into a reliable, secure, maintainable and production-ready software platform, improving the existing application without unnecessarily destroying or replacing working functionality.

## Execution Phases

| Phase | Name | Priority | Status |
|-------|------|----------|--------|
| 0 | Full Project Discovery | — | IN_PROGRESS |
| 1 | Critical Billing and Subscription Security (D1) | CRITICAL | PENDING |
| 2 | Atomic Publishing Engine (D2) | CRITICAL | PENDING |
| 3 | Content Validation and Routing Integrity (D3) | HIGH | PENDING |
| 4 | Production Security Configuration (D4) | CRITICAL | PENDING |
| 5 | Reliability and Observability | MEDIUM | PENDING |
| 6 | Database and Migration Integrity | MEDIUM | PENDING |
| 7 | CI/CD Modernization | MEDIUM | PENDING |
| 8 | Frontend, API and UX Quality | MEDIUM | PENDING |
| 9 | Performance and Scalability | MEDIUM | PENDING |
| 10 | Documentation and Deployment | MEDIUM | PENDING |
| 11 | Final Full-System Verification | CRITICAL | PENDING |

## Phase 0 Deliverables
- Verified architecture map
- Repository inventory
- Baseline test report
- Audit discrepancy report
- Implementation roadmap

## Baseline Results (verified at Phase 0)

- **Backend tests:** 169 passed (audit reported 175; current suite has 169)
- **E2E tests:** Not separately run (test_wave6_e2e.py included in 169)
- **Ruff:** All checks passed
- **Test timeout:** Full suite runs ~3 min

## Audit Discrepancies (identified at Phase 0)

| Audit claim | Verified reality |
|-------------|------------------|
| 175 backend tests | 169 tests collected and all pass |
| 4 E2E tests | test_wave6_e2e.py is part of the 169; no separate browser E2E count |
| 15 migrations | 15 revisions verified (0001 through 0015) |
| Zero Medium/High Bandit | Not yet re-verified |
| 50-request load smoke | Not yet re-verified |

## Repository Inventory

**Backend:** `backend/app/` (config.py, models.py, main.py, security.py, database.py, deps.py, errors.py, i18n.py, render.py, translate.py, pagination.py, money.py), `backend/app/routers/` (20 routers), `backend/app/services/` (26 services), `backend/app/data/`, `backend/alembic/` (16 versions: 0001-0015), `backend/tests/` (30 test files), `backend/requirements.txt`, `backend/alembic.ini`

**Frontend:** `frontend/` (index.html, landing.html, pages/, assets/, templates.html, styleguide.html)

**Config:** `.env`, `.env.example`, `docker-compose.yml`, `Dockerfile`, `Caddyfile`, `pyproject.toml`, `compose.debug.yaml`, `.dockerignore`, `.gitignore`

**Docs:** `docs/` (22 markdown files including ARCHITECTURE.md, API.md, SECURITY.md, RUNBOOK.md, DECISIONS.md, KNOWN_DISCREPANCIES.md, etc.)

**CI/CD:** `.github/workflows/` (10 workflows: ci.yml, docker-image.yml, docker-publish.yml, jekyll-docker.yml, label.yml, pages.yml, pylint.yml, python-app.yml, python-package-conda.yml, python-publish.yml)

## Key Architectural Findings

1. **App factory pattern:** `create_app(Settings)` stores settings/engine on `app.state`; routers/services use request-scoped deps
2. **Settings sync:** Legacy `config.*` module globals re-synced per-request from active app Settings
3. **Subscription model:** `Subscription.status` (active|past_due|canceled|expired), `current_period_end` (DateTime, nullable=False)
4. **Billing:** `_upgrade_user_plan()` sets status="active" and `current_period_end`; `_downgrade_expired_subscriptions()` is scheduler-only
5. **Publishing:** `write_published()` deletes old `.html` files BEFORE rendering new ones (defect D2)
6. **Content validation:** `validate_content()` requires first page slug = "home", but no protection against user slug "index" overwriting homepage (defect D3)
7. **Config production guard:** `validate_config()` rejects default JWT_SECRET and BOOTSTRAP_ADMIN_PASSWORD in production
8. **Scheduler:** `scheduler_enabled` defaults to `app_env == "production"`; `expire_subscriptions` job runs every 3600s

## Identified Defects (from Master Prompt + verified)

- **D1 (Billing):** Expired Pro subscriptions can continue receiving paid access when scheduler is disabled/delayed. `effective_plan()` does not check subscription `current_period_end` or `status`. No defense-in-depth at authorization time.
- **D2 (Publishing):** `write_published()` deletes old published files before confirming new rendering succeeds. Non-atomic activation.
- **D3 (Routing):** Slug "index" can overwrite homepage. Blog `post-*` prefix may conflict.
- **D4 (Config):** `.env` has `BOOTSTRAP_ADMIN_PASSWORD=admin12345` (default), `SCHEDULER_ENABLED=false`, `REQUIRE_ADMIN_2FA=false`, `APP_ENV=development`. Production guard only checks at startup.

## Next Action
Proceed to PHASE 1 — Critical Billing and Subscription Security (D1).
