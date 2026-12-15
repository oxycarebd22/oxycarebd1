# GitHub Pages — https://oxycarebd22.github.io/oxycarebd1/

## What is live there

A **static preview** of the public frontend (landing page, templates, about,
contact, legal pages, and the panel shell), built by
`scripts/build_pages.py` from `frontend/` and deployed by
`.github/workflows/pages.yml` (GitHub Actions → Pages artifact).

GitHub Pages cannot run Python, so the FastAPI backend (auth, publishing,
payments, database) does **not** run there. Pages that need the server
(`/app` panel, contact form submit) show a banner pointing to the full app:

- Run **`START_HERE.bat`** locally → http://127.0.0.1:8000/app (full panel:
  register/login, create site, publish, plans, payments).

## How it is built

```bash
python scripts/build_pages.py   # -> _site/ (gitignored), fails on any dead link
```

The builder rewrites the app's root-absolute links (`/assets/...`, `/app`,
`/contact`, …) to relative links so everything resolves under the
`/oxycarebd1/` project subpath, fills `{{BASE_URL}}`/company placeholders
from safe defaults (never invented contacts), inlines the Banglish
dictionary like the server does, and self-checks every emitted link/asset.

## One-time repo setup

Settings → Pages → Source: **GitHub Actions**. After that, every push to
`main` (or manual *Run workflow*) redeploys automatically. Verify locally
before pushing: build + serve `_site` under an `oxycarebd1/` subpath and
crawl it — 0 dead links expected.

## Real deployment (beyond Pages)

For the full platform 24/7, deploy the Docker stack (`docker-compose.yml`:
Caddy + FastAPI + PostgreSQL) on a VPS behind a custom domain — see
`CONNECTION_GUIDE.md`. GitHub Pages is the public preview, not production.
