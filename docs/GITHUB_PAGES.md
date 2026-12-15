# GitHub Pages — https://oxycarebd22.github.io/oxycarebd1/

## What is live there

A **static preview** of the public frontend (landing page, templates, about,
contact, legal pages, and the panel shell), built by
`scripts/build_pages.py` from `frontend/` and deployed by
`.github/workflows/pages.yml` (GitHub Actions → Pages artifact).

GitHub Pages cannot run Python, so the FastAPI backend (auth, publishing,
payments, database) does **not** run there. Public links, template previews,
and both language dictionaries work under the `/oxycarebd1/` project path.
The static `/app` shell displays a backend-required notice; login, registration,
publishing, payments, and contact submissions are intentionally unavailable
there. The contact form is disabled on Pages, and backend requests are stopped
before they can be sent to a missing API route. Do not enter credentials on the
static preview.

- Run **`START_HERE.bat`** locally → http://127.0.0.1:8000/app (full panel:
  register/login, create site, publish, plans, payments).

## How it is built

```bash
python scripts/build_pages.py   # -> _site/ (gitignored), fails on any dead link
```

The builder rewrites root-absolute links (`/assets/...`, `/app`, `/contact`,
…) to relative links so everything resolves under the `/oxycarebd1/` project
subpath, generates static template-preview pages, inlines both language
dictionaries, fills `{{BASE_URL}}`/company placeholders from safe defaults
(never invented contacts), and self-checks emitted HTML links, CSS asset URLs,
JavaScript asset references, and source assets.

## One-time repo setup

Settings → Pages → Source: **GitHub Actions**. After that, every push to
`main` (or manual *Run workflow*) redeploys automatically. Verify locally
before pushing: build + serve `_site` under an `oxycarebd1/` subpath and
crawl it — 0 dead links expected.

The deploy workflow also rechecks the homepage, public pages, panel entry,
404 page, CSS, and JavaScript after deployment. A scheduled 04:17 UTC smoke
test verifies the same live routes daily. This catches CDN propagation,
artifact publication, and missing-file regressions.

## Real deployment (beyond Pages)

For the full platform 24/7, deploy the Docker stack (`docker-compose.yml`:
Caddy + FastAPI + PostgreSQL) on a VPS behind a custom domain — see
`CONNECTION_GUIDE.md`. GitHub Pages is the public preview, not production.
