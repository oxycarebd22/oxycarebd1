# Security scan results (Wave 6.3, 2026-12-15)

Scan-only tools were installed into the local `.venv` for this pass
(`pip-audit`, `bandit`); they are **not** runtime dependencies and are not
in `backend/requirements.txt` (see `docs/DECISIONS.md`).

## pip-audit

```
pip-audit -r backend/requirements.txt
No known vulnerabilities found   (42 dependencies checked)
```

## bandit (`bandit -r backend/app`, 5,211 LOC)

8 findings, all LOW severity (0 MEDIUM, 0 HIGH):

| ID | Where | Finding | Disposition |
|---|---|---|---|
| B105 | `config.py:27-28` | Hardcoded password constants (dev defaults) | Intentional dev-only defaults; production startup refuses them (`validate_config`) |
| B105 | `routers/public.py:36` | Default-secret comparison for the admin debug "configured" boolean | Boolean only, admin-only endpoint; value never returned |
| B110 | `migrate.py`, `public.py`, `services/bootstrap.py`, `services/notify.py`, `services/site_logic.py` | `try/except/pass` best-effort blocks (engine dispose, analytics republish, notification email, backfill) | Intentional non-critical paths; failures are logged where a logger exists |

No HIGH/MEDIUM findings. Run again with:
`.venv\Scripts\python.exe -m pip install bandit pip-audit` then the commands above.

## Secrets scan over tracked files

Pattern scan (private keys, AWS keys, live Stripe secrets, JWT/password
assignments) over all `git ls-files` (175 tracked files): **no real
secrets found**. Hits were only: code references to `JWT_SECRET`, the
documented dev-default constants in `config.py`, the launcher generating
a random secret at runtime, and throwaway test-fixture passwords in
`backend/tests/`. `.env` is untracked (gitignored) and was verified by
length/equality only during Wave 0 — never printed.
