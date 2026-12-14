# OxyCare BD — Website Publisher Platform (build in progress)

Multi-user platform: users create websites in a control panel and publish them live.
Panels: User Control Panel · Admin Panel · Employee Panel · Public site.

**Plan:** see `OXYCAREBD_ROADMAP.md`
**Connections (GitHub, domain, server, payments…):** see `CONNECTION_GUIDE.md`

## Run locally (dev, no accounts needed)
```bash
cd backend
pip install -r requirements.txt
python3 -m uvicorn app.main:app --port 8000
# Panel: http://localhost:8000/app
# Admin login: admin@oxycarebd.local / admin12345  (change via .env BOOTSTRAP_ADMIN_* before real use)
python3 -m pytest tests/ -q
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
