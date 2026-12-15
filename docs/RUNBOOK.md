# Runbook

## Start / stop

- **One-click (Windows):** double-click `START_HERE.bat` — creates `.venv`
  if needed, installs `backend/requirements.txt`, generates a random
  `JWT_SECRET` in `.env` on first run, starts the server, polls
  `/api/health`, opens the homepage. Closing the server window stops it.
- **Manual:** `pip install -r backend/requirements.txt`, copy
  `.env.example` to `.env` (set strong `JWT_SECRET` +
  `BOOTSTRAP_ADMIN_PASSWORD`), then
  `uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000`.
- **Dev tasks:** `scripts/dev.ps1 test|lint|run`.
- Stop: Ctrl+C in the server window / `docker compose down`.

## Backup / restore

- SQLite: before every migration the app copies the DB to
  `<dbdir>/backups/oxycarebd-<timestamp>.db` (newest 5 kept). Manual
  backup = copy `backend/oxycarebd.db` (+ `published_sites/`) anywhere safe.
- Restore: stop the app, replace the DB file with the backup, start.
  Migrations re-run idempotently on startup (`AUTO_MIGRATE`).
- Published sites are plain HTML files under `PUBLISH_DIR` — back them up
  with the DB; they are also regenerable via Publish.

## Migrations

- Alembic revisions live in `backend/alembic/versions/` (0001 baseline,
  0002 security, 0003 data). `init_db` runs `upgrade head` after a
  SQLite backup. Existing `create_all` databases upgrade through the
  idempotent baseline (stamp-equivalent).
- PostgreSQL: set `AUTO_MIGRATE=true` to migrate on startup, or run
  `alembic upgrade head` manually with `backend/alembic.ini`.
- Downgrade one step: `alembic downgrade -1` (tested in the suite).

## Rotating secrets

1. Stop the app. 2. Generate a new value:
   `python -c "import secrets; print(secrets.token_urlsafe(36)[:48])"`.
3. Put it in `.env` (`JWT_SECRET`, gateway keys, `SMTP_PASS`,
   `BOOTSTRAP_ADMIN_PASSWORD` — the latter only matters for a *fresh*
   bootstrap admin; change a live admin's password in Security).
4. Restart. Rotating `JWT_SECRET` invalidates all access tokens
   (refresh cookies survive only if TOTP secrets were encrypted with the
   old secret — re-enrol 2FA after a JWT rotation).

## Adding a language string

1. Add the key to **both** `frontend/assets/i18n/en.json` and
   `bn-mix.json` (same nested path). Banglish rules: Bengali script +
   English technical terms, "আপনি", Latin digits, hyphenated suffixes,
   `।` sentence ends — see `OXYCAREBD_BANGLISH_CORRECTION_PROMPT.md`.
2. Reference it with `data-i18n="ns.key"` in HTML or `t("ns.key")` in JS.
3. Run `python scripts/check_banglish.py` (parity + gates must pass).
4. Error codes: add the code in `backend/app/errors.py` + an `errors.*`
   key in both dicts; clients translate by `code` first.

## Subdomain routing (feature-flagged, untested with real DNS/TLS)

Set `SITE_ROUTING=subdomain` and `BASE_DOMAIN=example.com`. You need:

- Wildcard DNS: `*.example.com A <server-ip>`
- A reverse proxy that forwards any `*.example.com` Host to the app.
  Caddy example (untested here):

```caddy
*.example.com {
    encode gzip
    reverse_proxy app:8000
}
example.com {
    encode gzip
    reverse_proxy app:8000
}
```

The app rewrites `{sub}.example.com/...` to `/site/{sub}/...` internally
and `site_out` URLs use the subdomain form. Wildcard TLS certificates
(e.g. DNS-01 via your provider) are the operator's responsibility.

## Docker

The app image is build- and run-tested (bare `docker run` with
`JWT_SECRET`/`BOOTSTRAP_ADMIN_PASSWORD`/`DATABASE_URL` env boots healthy,
serves `/`, `/app`, and admin login; the image `HEALTHCHECK` reports
healthy). The full compose stack (Postgres + Caddy) is config-only and
has not been run here:

`docker compose up -d --build` after setting `POSTGRES_PASSWORD` in
`.env` (compose refuses to start without it). The app image runs as
`appuser`, healthchecks `/api/health`, and waits for a healthy Postgres
(`service_healthy`). `AUTO_MIGRATE=true` is set for the app service.
The Dockerfile pins `PUBLISH_DIR=/app/published_sites` so a bare
`docker run` (no compose env) also works.
