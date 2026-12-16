# AI RISK REGISTER — OxyCare BD

**Project:** OxyCare BD  
**Last Updated:** 2026-12-16  
**Status:** Active

## Risk Log

| ID | Phase | Risk | Severity | Likelihood | Mitigation | Status |
|----|-------|------|----------|------------|------------|--------|
| R1 | 1 | Changing `effective_plan()` could break legitimate grace-period/renewal behavior | High | Medium | Add expiration check that does not revoke access before `current_period_end`; preserve `past_due`/`canceled` with remaining period behavior | Open |
| R2 | 1 | Modifying `_upgrade_user_plan()` or `_downgrade_expired_subscriptions()` could corrupt existing subscriptions | High | Low | Make minimal, backward-compatible changes; test with existing subscription fixtures | Open |
| R3 | 2 | Atomic publishing with temp staging + os.replace may behave differently on Windows vs Linux | High | Medium | Test on Windows (current platform); use safe temp dir within controlled directory | Open |
| R4 | 2 | Concurrent publishing races could corrupt output | High | Low | Use JobLock table (already exists) or file-based lock; serialize publishing per site | Open |
| R5 | 3 | Reserving "index" and "post-*" slugs could break existing content | Medium | Medium | Check existing content for these slugs before reserving; provide migration path | Open |
| R6 | 4 | Production config changes could break local development | Medium | Low | Keep development defaults; production validation only triggers when APP_ENV=production | Open |
| R7 | 4 | Default bootstrap admin password in `.env` must not be changed without user approval | Medium | Low | Document as blocker; do not modify `.env` directly | Open |
| R8 | 5 | Adding structured logging could leak sensitive data (passwords, JWTs) | High | Low | Review all log statements; never log secrets | Open |
| R9 | 6 | Migration changes could cause data loss | Critical | Low | Use temporary isolated databases only; never run destructive migrations against real DB | Open |
| R10 | 7 | CI/CD workflow changes could break GitHub Pages deployment | High | Medium | Keep pages.yml unchanged; audit all workflows before modifying | Open |
| R11 | 10 | Docker not available in this environment — Docker verification marked BLOCKED/NOT VERIFIED | Medium | Low | Record as unverified; do not claim PASSED | Open |

## Blockers

| ID | Description | Phase | Resolution Required |
|----|-------------|-------|---------------------|
| B1 | `.env` contains `BOOTSTRAP_ADMIN_PASSWORD=admin12345` (built-in default). Changing requires explicit user approval. | 4 | Documented as risk; will not modify `.env` without approval |
| B2 | Docker Desktop not available — Docker runtime verification cannot be performed. | 10 | Record as BLOCKED/NOT VERIFIED |
