# OxyCare BD — Website Publisher Platform (build in progress)

Multi-user platform: users create websites in a control panel and publish them live.
Panels: User Control Panel · Admin Panel · Employee Panel · Public site.

**Plan:** see `OXYCAREBD_ROADMAP.md`
**Connections (GitHub, domain, server, payments…):** see `CONNECTION_GUIDE.md`

## Run locally — one double-click (Windows)
Double-click **`START_HERE.bat`** in the project root. It finds Python, creates `.venv`
(installs `backend/requirements.txt` only when it changed), creates `.env` from
`.env.example` with a generated random JWT secret if needed, starts the server in a
window titled “OxyCare BD Server”, waits until `/api/health` is healthy, then opens
the **homepage** at `http://127.0.0.1:8000/`. A second double-click reopens the homepage
without starting a duplicate server. Stop it with **`STOP_SERVER.bat`**.

- Home: `http://127.0.0.1:8000/` · Panel: `/app` · API docs: `/docs`
- `.env` is loaded explicitly from the project root; the database defaults to an
  absolute path to `backend\oxycarebd.db`. In production (`APP_ENV=production`) the
  app refuses to start with the built-in default JWT secret / admin password.

Manual (any platform):
```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
python -m pytest tests/ -q
```

## What's built & tested (Step 1)
- [x] FastAPI backend + SQLite dev DB (Postgres via `DATABASE_URL` in prod)
- [x] Auth: register/login/JWT, roles `user | employee | admin | super_admin`, permission checks
- [x] Plans seeded: Free ৳0 / Pro ৳499 / Business ৳1499
- [x] Sites: create → **publish engine generates HTML** → served at `/site/<subdomain>/`, unpublish
- [x] Manual payments: order → Admin verify → user plan upgraded
- [x] Tickets + employee dashboard counts
- [x] Frontend panel (`frontend/index.html`): login, create site, publish, order, ticket
- [x] Debug: `/api/health`, `/api/debug/connections` (no secrets leaked)
- [x] Tests: 4 passed (auth flow, publish flow, RBAC 403s, payment verify)

## Step 2 — editor, media, admin/employee panels (done, tested)
- [x] Site editor: `PUT /api/sites/{id}` edit title/hero/colour/template/hero image; published sites re-publish live on save; ownership + validation (422) enforced
- [x] Media library: upload images only (png/jpg/webp/gif, max 5 MB), list/serve/delete; deleting a hero image safely re-renders affected sites
- [x] Admin panel API + UI: dashboard stats (users/employees/sites/revenue), users list (suspend/activate, change plan; role change = super_admin only), all-sites list + suspend/unsuspend, payments queue + verify, create employee accounts
- [x] Employee panel API + UI: dashboard counts, users list, ticket replies + close (staff only — users get 403), users see replies on their tickets
- [x] Tests: 8 passed total (Step 1: 4 + Step 2: 4), frontend JS syntax checked, full live smoke test passed

## Next build steps
1. Custom domain + DNS checker, SEO fields, contact-form inbox on published sites
2. Landing page (public/pricing/templates) using the same panels
3. Docker deployment on VPS (compose file included, needs server test)
4. SSLCommerz/Stripe online payments
