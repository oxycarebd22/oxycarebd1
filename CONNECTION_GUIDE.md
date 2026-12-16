# OxyCare BD — Connection Guide
## What is needed to connect everything, step by step

**Golden rule:** passwords / API keys go only in the server's `.env` file (typed by you on the server). Never send them in chat, never commit `.env`.

## Connection map (what connects to what)

```
Browser (User/Admin/Employee panel)
   │  HTTPS
   ▼
Caddy/Nginx (SSL auto) ──► FastAPI backend (this repo)
                              ├──► PostgreSQL (prod) / SQLite (dev)   ← users, sites, plans, orders
                              ├──► published_sites storage            ← publish engine writes HTML here
                              ├──► SMTP email service                 ← verification, receipts, expiry
                               └──► Payment gateway (code-ready)       ← SSLCommerz (BDT) / Stripe (USD); merchant accounts pending
GitHub ──► (push code) ──► GitHub Actions (CI + Pages + container image)
                                      │
                                      └── operator deploys Docker on VPS
Domain DNS ──► *.yourdomain.com ──► server IP (published user sites)
```

## Status today (verified by running it)

| Connection | Status | Notes |
|---|---|---|
| Frontend ↔ Backend API | ✅ Works | `/app` page calls API, tested live |
| Backend ↔ Database | ✅ Works (SQLite dev) | Postgres via `DATABASE_URL` in prod |
| Auth + roles (user/admin/employee) | ✅ Works | JWT, permission checks tested (403 for user→admin) |
| Publish engine (site → HTML file → served page) | ✅ Works | Tested live: `/site/smoke-shop/` returned 200 |
| Plans + manual payment verify (Admin) | ✅ Works | Tested: order → admin verify → plan assigned |
| Tickets (user → employee) | ✅ Works (basic) | Create/list; employee dashboard counts |
| Docker / Compose | ⏳ App image verified; full stack pending | Python 3.12 image, DB healthcheck, publish flow and persistent volume passed against disposable PostgreSQL 16; Compose config validates, but Caddy/VPS deployment needs a real domain |
| GitHub Pages | ✅ Static preview live | Public pages and representative assets return HTTP 200; Pages cannot host the API or PostgreSQL |
| GitHub repository | ✅ Exists | Pushes to `main` trigger the Pages workflow; CI must pass on the pushed revision |
| Domain + DNS + SSL | ❌ Needs you | Buy domain, point DNS to server |
| Server/VPS | ❌ Needs you | Any 1–2 GB VPS works to start |
| PostgreSQL | ✅ Integration smoke-tested; production pending | Fresh PostgreSQL 16 migration, 39 tables, all 50 model foreign keys, registration and site publishing verified in a disposable local container; no production DB was accessed |
| Email SMTP | ⏳ Code-ready, dev mode = off | Add provider keys to server `.env`; verify sender/domain and test delivery |
| SSLCommerz / Stripe | ⏳ Code-ready, accounts pending | Checkout/webhook code exists (sandbox-tested in unit tests only); needs merchant accounts/keys, business/trade licence docs, sandbox transactions, then live approval |
| Custom domains | ⏳ Code-ready, operator setup pending | Plan-gated DNS-TXT verification + host routing exist; needs a real domain, DNS records, and TLS on the server |
| Yearly billing | ✅ Implemented (code + tests) | Monthly or yearly (10× monthly); no gateway auto-renewal |

## Step-by-step: connect each thing (in this order)

### Step 1 — GitHub (code connection) — already set up
1. The repository is `oxycarebd22/oxycarebd1`; its GitHub Pages preview is live at `https://oxycarebd22.github.io/oxycarebd1/`.
2. Pushes to `main` run CI, publish the static Pages preview, and build/publish the container image. They do **not** automatically deploy the full app to a VPS.
3. Keep access tokens and passwords out of chat and source control. Configure production secrets only on the server.

### Step 2 — Domain (your brand)
1. Buy domain at any registrar (e.g. Porkbun/Cloudflare/Namecheap) — e.g. `oxycarebd.com`.
2. In registrar DNS, add later (after server): `A  @  → SERVER_IP` and `A  *  → SERVER_IP` (the `*` makes `usersite.yourdomain.com` work).

### Step 3 — Server (where it runs 24/7)
1. VPS 1–2 GB RAM (Hetzner cheapest ~€4–6/mo, or DigitalOcean). OS: Ubuntu 24.04.
2. Install Docker + Git on it (3 commands — I will give exact commands when you have the server).
3. `docker compose up -d` starts: app + PostgreSQL + Caddy (auto SSL).

### Step 4 — Server `.env` (all secrets, typed by YOU on server)
Copy `.env.example` → `.env`, set: strong `JWT_SECRET`, required
`POSTGRES_PASSWORD` (long random URL-safe value; Compose builds `DATABASE_URL`),
your admin email/password, `BASE_DOMAIN=yourdomain.com`, and SMTP keys
(Step 5).

### Step 5 — Email (SMTP)
Provider options: Resend, Amazon SES, or your domain mailbox SMTP. Create account → get SMTP host/user/pass → put in server `.env` → restart. Until then app runs in dev mode (no mails sent, nothing breaks).

### Step 6 — Payments (earn)
- **Now (Phase 1):** manual bKash/Nagad — user sends money to your number + submits txn-id in panel → Admin clicks Verify → plan activates. Zero setup.
- **Phase 2:** SSLCommerz account (needs trade licence/bank — apply on their site) → keys in `.env` → auto-activation. Stripe/Paddle similarly for USD.

### Step 7 — Backups + monitoring (before public launch)
Daily database backup to a second location (script provided at launch phase), uptime check (free UptimeRobot account → monitor `https://yourdomain.com/api/health`).

## Debug endpoints already built in
- `GET /api/health` — API + database alive?
- `GET /api/debug/connections` — every connection: connected yes/no, never shows secrets.

## Run locally right now (no accounts needed)
Windows (from the project root; `START_HERE.bat` automates all of this):

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend
# open http://127.0.0.1:8000/app
# bootstrap admin: BOOTSTRAP_ADMIN_EMAIL / BOOTSTRAP_ADMIN_PASSWORD from .env
# (defaults are email admin@oxycarebd.local + a built-in dev password;
#  production refuses to start until the password is changed — never commit .env)
.venv\Scripts\python.exe -m pytest backend\tests -q   # 170 tests
```

Note: the GitHub Pages preview (`https://oxycarebd22.github.io/oxycarebd1/`)
is static only — sign-in, publishing, payments, and mail require this
local/real backend.
