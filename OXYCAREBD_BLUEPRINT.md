# OxyCare BD — Full Implementation Blueprint
## Every step, in order: what is built, what information YOU must give, what proof means "done"

**Final goal:** A stranger opens OxyCare BD → signs up → creates a website → publishes it live → pays you monthly → your employees support them from their panel. You control everything from Admin Panel.

---

## 1. Current status (already built & tested — 12/12 tests passing)

| Step | Done | Proof |
|---|---|---|
| 1. Foundation | Backend, database, login/register, roles (User/Employee/Admin/Super Admin), Free/Pro/Business plans | Tests + live run |
| 2. Panels | User Control Panel, Admin Panel, Employee Panel, site editor, media upload | Tests + live run |
| 3. Grow sites | Landing page `/`, SEO fields, contact-form inbox, custom domain field + DNS check | Tests + live run |
| — | VS Code ready (`.vscode/`), one-click `START_HERE.bat`, name = **OxyCare BD**, admin login `admin@oxycarebd.local` | Zip delivered |

**Not yet done:** online payment gateway, live server/domain deployment, real email sending, multi-page editor, analytics, backups/monitoring, public launch.

## 2. Master map — all remaining steps in order

| Step | Name | You get | Needs information from you? |
|---|---|---|---|
| 4 | Online payments | Customer pays by card/bKash online, plan auto-upgrades | **Yes** — provider account (Step 4.1) |
| 5 | Go live on internet | Real public URL `oxycarebd.com`, HTTPS, published sites on subdomains | **Yes** — GitHub URL, domain, server (Step 5) |
| 6 | Better website templates | 10 ready templates for BD businesses | **Yes** — your photos/texts/logo choices |
| 7 | Powerful editor | Add/remove sections, pages, preview, version history | No — I build, you approve design |
| 8 | Analytics + SEO upgrade | Visitor counts per site, sitemap/robots files | No |
| 9 | Email system | Verification, receipts, expiry warnings, ticket mails | **Yes** — email provider account |
| 10 | Employee/Admin upgrade | Staff tasks, departments, commissions, reports, coupons | **Yes** — your staff list + commission rule |
| 11 | Security + backup | Admin 2FA, daily backup, uptime monitoring, legal pages | **Yes** — business name/address for legal pages |
| 12 | Launch & earn | First 10–50 paying users through a set launch plan | **Yes** — final prices + your support hours |
| 13 | Scale (after revenue) | Drag-builder, AI site maker, shop add-on, reseller panel | Only when paying users ask for it |

**Golden rule:** never move to a step until the previous step's proof test passes. No step needs your passwords in chat — secrets go only into the server `.env` typed by you.

## 3. Detailed steps

### STEP 4 — Online payments (publish → earn automatically)
**Build:** checkout page in panel → pay → provider confirms by webhook (signed) → plan upgrades automatically → invoice page → expiry reminders → expired plan downgrades safely.
**Information needed from you (give to provider yourself, never to me):**
- SSLCommerz (BDT/bKash/cards): trade licence, bank account, TIN, business address — apply at sslcommerz.com
- Stripe/Paddle (USD): identity + bank verification on their site
- Until account ready: manual bKash verification (already working) stays live.
**Proof:** sandbox test payment → plan changes with no Admin click; duplicate callback does not double-charge/double-extend.

### STEP 5 — Go live on the internet (your own house)
**Build:** Docker deploy (app + PostgreSQL + Caddy auto-HTTPS), wildcard subdomain routing so `myshop.oxycarebd.com` serves that user's site (today locally it is `/site/myshop/` — production routing is added here), daily backup job.
**Information needed from you, in this order:**
1. GitHub: create free account + empty repo named `oxycarebd` → send me **repo URL only**
2. Domain: choose `oxycarebd.com` or `oxycarebd.com.bd` (approx $10–20/yr — registrar price) and buy it
3. Server: VPS 1–2 GB (approx $6–24/mo — Hetzner/DigitalOcean class) in your name
4. On server you type: `.env` secrets, domain DNS `A @` and `A *` → server IP
**Proof:** `https://oxycarebd.com/api/health` answers publicly; a new user publishes a site on a real subdomain over HTTPS.

### STEP 6 — Template upgrade (sites look professional)
**Build:** 10 templates aimed at BD customers — clinic/healthcare, pharmacy, shop/e-commerce-front, restaurant, portfolio, agency, coaching, real-estate, NGO, landing page. Each: hero, about, services, gallery, contact, WhatsApp button, Google-map place for address.
**Information needed from you:** logo file, 3–5 sample business photos/texts you like, which businesses you will target first. (I can draft sample content; you approve.)
**Proof:** each template publishes, looks correct on phone + computer.

### STEP 7 — Editor upgrade (user adds sections like Lego)
**Build:** section blocks (add/remove/reorder: hero, text, images, services, gallery, video, map, FAQ), multi-page sites with menu, draft preview link, publish history with one-click rollback.
**Information needed:** none — you only approve the design once shown.
**Proof:** user adds a section → preview → publish → live page changed; rollback restores old version.

### STEP 8 — Analytics + SEO upgrade
**Build:** per-site visitor count/pages (lightweight, no tracking cookies), sitemap.xml + robots.txt per site, social-share image field.
**Proof:** visit a published site → number appears in owner dashboard next day view.

### STEP 9 — Email system
**Build:** welcome/verification mail, payment receipt, plan-expiry warnings (7d/1d), ticket reply mail, new-contact-message mail to site owner.
**Information needed from you:** create free email-provider account (Resend/SES/your mailbox SMTP) → you paste SMTP keys into server `.env` yourself.
**Proof:** test signup receives real mail; inbox shows delivery.

### STEP 10 — Employee & Admin upgrade
**Build:** employee departments (Support/Sales/Developer), task assignment board, employee commission % per sale they close, Admin reports (users, revenue, churn) with CSV download, coupons with expiry, announcement/news banner to users, full audit log.
**Information needed from you:** staff names/emails (I create accounts), commission rule (e.g. 10% of first payment), who is Super Admin (you).
**Proof:** employee closes a sale → commission appears; Admin exports report.

### STEP 11 — Security, backup, legal
**Build:** admin 2FA, login rate-limit, daily automated backup + tested restore, uptime monitor on `/api/health`, error logging, Terms / Privacy / Refund pages.
**Information needed from you:** legal business name, address, support email/phone for those pages.
**Proof:** restore drill succeeds on a clean folder; monitor alerts when server stopped in test.

### STEP 12 — Launch & earn (first income plan)
**Build/support:** final pricing page, demo site, signup funnel emails, ticket/support rota.
**Information needed from you:** confirm final prices (current draft: Free ৳0 / Pro ৳499/mo / Business ৳1,499/mo), your daily support hours, first customer type (e.g. local shops/clinics/freelancers).
**Plan:** days 1–7 personally onboard 10 users free 30 days → collect feedback → convert at least 3 → outreach (Facebook groups, local shops, LinkedIn) → target: first 10 paying = proof model works.
**Proof:** real payments in Admin dashboard revenue count.

### STEP 13 — Scale only after revenue
Drag-and-drop builder · AI website-from-prompt · online shop add-on for user sites · reseller/white-label panel · affiliate payouts · Bangla UI toggle. Each feature only if paying users ask or it clearly raises income.

## 4. MASTER INFORMATION LIST — everything I will ever need from you

| # | Information | Why | When | Give like this |
|---|---|---|---|---|
| 1 | GitHub repo URL | Code connection, backup, deploy | Step 5 (can do now) | URL only in chat |
| 2 | Domain name choice + purchase | Your public address | Step 5 | Domain name, buy yourself |
| 3 | Server/VPS account | Runs site 24/7 | Step 5 | You create; never share password |
| 4 | Trade licence / bank / TIN | SSLCommerz merchant account | Step 4 | Directly to provider only |
| 5 | SMTP email account keys | Sending real emails | Step 9 | Into server `.env` by you |
| 6 | Logo + sample photos/texts | Templates look real | Step 6 | Upload files in chat |
| 7 | Legal name/address/phone/email | Terms/Privacy pages | Step 11 | Plain text in chat is fine |
| 8 | Final prices confirmation | Pricing page + payments | Step 12 (draft exists) | Just say yes/change numbers |
| 9 | Staff names/emails + commission % | Employee panel | Step 10 | Plain list in chat |
| 10 | Target first customers + your support hours | Launch plan | Step 12 | Plain text in chat |

**Never needed in chat:** any password, API key, card/bank number, OTP. If anyone asks, refuse.

## 5. Cost estimate (approx — check provider price when buying)
Domain ~$10–20/yr · VPS ~$6–24/mo · Email free tier exists · SSLCommerz/Stripe = % per transaction (provider sets). Starting budget roughly **$20–40 to go live**.

## 6. DO THIS NOW — your first 3 actions (in order)
1. **GitHub:** create account → new empty repo `oxycarebd` → send me the URL here.
2. **Domain:** decide + buy `oxycarebd.com` (or `.com.bd`) — only after step 1, any registrar.
3. **Type "continue"** → I build Step 4 (online payment system, sandbox-ready) while you do 1–2.

## 7. What "successful" means at the end
- [ ] Stranger publishes a website alone, no help from you
- [ ] Stranger pays online at night, plan upgrades automatically
- [ ] Employee solves a ticket without your admin login
- [ ] Server goes down → backup restore brings it back
- [ ] 10 paying users and revenue visible in Admin Panel

*Blueprint version: after Step 3. Update this file at the end of every step.*
