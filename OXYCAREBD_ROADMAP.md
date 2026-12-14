# OxyCare BD — Full Website Publisher Platform
## Complete Plan, Feature List & Step-by-Step Roadmap (Publish First, Earn First)

**Goal:** Users create a website in a control panel → publish it live on a domain → you earn monthly subscription money.
**Rule for this plan:** Build the smallest version that can publish a real site and take real payment first. Employees, resellers, AI builder, marketplace come *after* income starts.

> Current state: no source code was found in the workspace (only planning documents). This roadmap starts a new build in the `oxycarebd` project.

---

## 1. What you are building (in one line)

A multi-user SaaS: **one platform, many users, each user publishes many websites.**

```
Visitor browser ──► your published sites (user1.yourdomain.com / user custom domain)
User ──► User Control Panel ──► create/edit/publish site
Staff ──► Employee Panel ──► help users, manage sites/tickets
You ──► Admin Panel ──► control everything + money
```

## 2. The 4 panels (who sees what)

| Panel | Who | Job |
|---|---|---|
| **Public website** | Everyone | Landing page, pricing, templates, login/signup, published user sites |
| **User Control Panel** | Customers | Create sites, edit, publish, buy plan, custom domain |
| **Admin Panel** | You (owner) | Users, money, plans, moderation, settings, reports |
| **Employee Panel** | Your staff | Support tickets, help publish sites, tasks, their commission |

## 3. Feature list — what to add, in priority order

### P0 — MVP: needed to publish + earn (build first)
**Accounts**
- [ ] Signup / login / logout, email verification, forgot password
- [ ] Roles: Super Admin, Admin, Employee, User (permission-checked on every page/API)

**User Control Panel**
- [ ] Dashboard: my sites, plan, storage used, visits, expiry date
- [ ] Create site: choose template → site name → auto subdomain `mysite.yourdomain.com`
- [ ] Editor (simple): edit text, image, colour, logo, menu, pages (Home, About, Services, Contact), template switch
- [ ] Media library: upload images, storage limit per plan
- [ ] **Publish / Unpublish button** + Preview + Publish history/rollback
- [ ] SEO fields: page title, description, social image; auto sitemap.xml + robots.txt
- [ ] Contact form on published site → messages shown in user dashboard
- [ ] Settings: site name, custom domain (later stage P1), delete site

**Admin Panel**
- [ ] Dashboard: total users, active sites, MRR (monthly money), new signups chart
- [ ] Users: list, search, activate/suspend, change plan, reset password
- [ ] Sites: list all published sites, suspend abusive site
- [ ] Plans & Pricing: create/edit plans (Free/Pro/Business), prices, limits (sites, storage, domain)
- [ ] Orders/Payments: list, verify pending manual payment (bKash/Nagad/bank) → auto-activate plan
- [ ] Coupons, site settings (site name, support email), audit log (who did what)

**Employee Panel**
- [ ] Employee login (same system, Employee role only)
- [ ] My tasks / assigned users & sites, support tickets reply
- [ ] Cannot see payments/passwords, cannot delete users (permission limits)

**Money (earn)**
- [ ] Plans: Free (1 site, subdomain, footer credit) / Pro / Business
- [ ] Payment: manual verification first (fast), Stripe/Paddle + SSLCommerz/bKash online next
- [ ] Invoice/receipt page, plan expiry warning email, downgrade on expiry

**Must-have before public launch**
- [ ] SSL (HTTPS) on platform + published sites, daily backup, terms/privacy/refund pages
- [ ] Abuse protection: rate-limit signup/publish, suspended-site page

### P1 — Grow income (after first paying users)
- [ ] Custom domain connect + DNS checker + automatic SSL
- [ ] Online payment gateway (Stripe/Paddle for USD, SSLCommerz for BDT cards/bKash)
- [ ] Blog module on published sites, Google Analytics embed field
- [ ] Visitor analytics per site (visits, pages, referrers — privacy-light, no cookies needed)
- [ ] Support ticket system (user ↔ employee), email notifications
- [ ] Team members per user account (agency users add staff) — this is also the base for your own employees
- [ ] Discount coupons usage limits, trial period (e.g. 14-day Pro trial), abandoned/expiry reminders
- [ ] Templates gallery (10–15 quality templates beats 100 poor ones)

### P2 — Scale (only when revenue pays for it)
- [ ] Drag-and-drop block builder, AI website generator from a prompt
- [ ] E-commerce add-on for user sites (products, orders)
- [ ] Reseller/whitelabel panel, affiliate commissions + payouts for employees/referrers
- [ ] Multi-language (EN/Bangla), multi-currency pricing
- [ ] Appointments/booking, live chat widget for user sites
- [ ] Template marketplace (sell templates, revenue share)

## 4. Permission matrix (core idea)

| Action | User | Employee | Admin | Super Admin |
|---|---|---|---|---|
| Own sites edit/publish | ✅ own only | ✗ (assist if assigned) | ✅ any | ✅ |
| User accounts suspend/change plan | ✗ | ✗ | ✅ | ✅ |
| Payments verify/refund | ✗ | ✗ | ✅ | ✅ |
| Plans/pricing edit | ✗ | ✗ | ✅ | ✅ |
| Support tickets | own | assigned/all | ✅ | ✅ |
| Platform settings, secrets | ✗ | ✗ | ✗ | ✅ only |

**Employees** = staff role + departments (Support, Sales, Developer), assigned tasks, ticket replies, commission report. **No access** to money settings or passwords.

## 5. Screens to build (checklist per panel)

**Public:** Home/landing · Pricing · Templates · Login · Signup · Forgot password · Terms · Privacy · Refund policy
**User:** Dashboard · My Websites · Create Website · Editor · Media · Pages · Forms/Inbox · Domain · Plan & Billing · Settings · Support
**Admin:** Dashboard · Users · Sites · Plans · Orders/Payments · Coupons · Tickets · Employees · Settings · Audit Logs · Reports
**Employee:** Dashboard · My Tasks · Assigned Sites/Users · Tickets · Knowledge base/help articles

## 6. Recommended simple tech stack (fast to build, cheap to run)

Do not over-engineer. One stack only:

- **Frontend + Panel UI:** React (or Next.js) — one app serves public site + 3 panels
- **Backend API:** FastAPI (Python) — you already work in Python
- **Database:** PostgreSQL (users, sites, plans, orders, tickets)
- **Published sites:** generated static HTML/files stored on disk or S3/R2, served by Nginx/Caddy (auto-HTTPS) — fast, cheap, safe (user site code never runs on your server)
- **Payments:** SSLCommerz (BDT/bKash) + Stripe/Paddle (USD) when ready
- **Deploy:** Docker (one server first: Hetzner/DigitalOcean ~$6–20/mo) — matches your Dockerfile project
- **Emails:** SMTP provider (e.g. Resend/SES) for verification, receipts, expiry warnings

Key design decision: **publish = generate static files + map subdomain/domain**. No per-user servers. This is what makes it cheap and safe.

## 7. Database entities (build these tables in Phase 1)

`users` (role, status) · `plans` · `subscriptions` · `payments/orders` · `sites` (owner, subdomain, custom_domain, template, status, plan) · `pages` · `site_content` (editor JSON) · `media` · `form_submissions` · `tickets` · `ticket_replies` · `employees` (link to user + department) · `tasks` · `coupons` · `audit_logs` · `settings`

## 8. Pricing suggestion (adjust to your cost; test with real users)

| Plan | Price idea | Limits |
|---|---|---|
| Free | ৳0 | 1 site, subdomain only, your footer credit, 100 MB |
| Pro | ৳499/mo or $9/mo | 5 sites, custom domain, no footer, 5 GB, contact forms |
| Business | ৳1,499/mo or $25/mo | 25 sites, team seats, priority support, 25 GB |

Yearly = 2 months free. First goal: **10 paying users before building P1/P2.**

## 9. STEP-BY-STEP ROADMAP

### Phase 0 — Decide & set up (Days 1–3)
- [ ] Finalise P0 scope above (no drag-drop, no marketplace, no AI builder yet)
- [ ] Buy domain + server (`$6–20/mo`), set up GitHub repo `oxycarebd`, Docker skeleton
- [ ] Create accounts: domain DNS, server, email provider
- ✅ Done when: empty app loads at your domain over HTTPS

### Phase 1 — Core platform (Weeks 1–3)
1. Auth + roles (User/Admin/Employee) + email verification
2. Database + Admin: create your Super Admin, Plans CRUD
3. User dashboard shell + Create Site (template + subdomain)
4. Simple editor: 3 templates, edit text/image/colour/pages
5. Media upload with per-plan storage limit
6. **Publish engine:** generate files → serve `mysite.yourdomain.com` → Unpublish/Rollback
7. Published-site contact form → inbox in dashboard
- ✅ Done when: a stranger can signup → create → publish a live site alone, without you touching the server

### Phase 2 — Money (Week 4)
1. Billing page: choose plan → order → pay (manual bKash verification first: user uploads transaction ID, Admin verifies → plan activates instantly)
2. Invoice/receipt, expiry emails (7 days / 1 day before), downgrade to Free on expiry (site stays, subdomain paused per your policy)
3. Admin payments list + coupons (simple % off)
- ✅ Done when: first real payment received and plan activated end-to-end

### Phase 3 — Employee + support basics (Week 5)
1. Employee accounts + departments + permissions (cannot touch payments)
2. Ticket system: user opens ticket → employee replies → email notify
3. Admin audit log + suspend user/site (abuse control)
- ✅ Done when: an employee can resolve a user issue without your admin login

### Phase 4 — Public launch: publish & earn (Weeks 6–7) ⭐ first income point
1. Landing page: headline + demo site + pricing + templates preview
2. Custom domain connect (step-by-step DNS guide in dashboard) + auto SSL
3. Daily backup + restore test, uptime check, Terms/Privacy/Refund pages
4. **Concierge launch:** personally onboard first 10 users (local businesses, freelancers, shops in Bangladesh + online communities). Offer Pro free 30 days in exchange for feedback/testimonial, then convert 3–5 to paid.
5. Announce: Facebook groups, LinkedIn, X, Product Hunt, local business outreach
- ✅ Done when: 5–10 real paying subscribers and at least one custom domain live

### Phase 5 — Automate payments (Weeks 8–10)
1. SSLCommerz (BDT) then Stripe/Paddle (USD) — auto-activation, refund flow
2. Visitor analytics per site, blog module, more templates (10–15)
3. Trial funnel + expiry/abandoned-payment email reminders
- ✅ Done when: user pays online at 2 a.m. with zero manual work

### Phase 6 — Scale features (Month 3+)
Block builder · AI site generator · e-commerce add-on · affiliate/employee commission payouts · Bangla/English UI · reseller panel
- ✅ Rule: each feature must be requested by paying users or clearly increase revenue

## 10. Your first 14 days — do these in order

| Day | Task |
|---|---|
| 1 | Domain + server + GitHub repo + Docker skeleton live on HTTPS |
| 2–3 | Database schema (§7) + auth + roles |
| 4–5 | Admin panel: login, plans CRUD, users list |
| 6–8 | User dashboard + create site + 3 templates (static, hand-made) |
| 9–10 | Simple editor (text/image/colour) + media upload |
| 11–12 | Publish engine (subdomain serving + unpublish/rollback) |
| 13 | Contact form → inbox; SEO fields; sitemap/robots auto |
| 14 | Test with 2 friends end-to-end; fix blockers; show demo to 5 potential users |

Then Weeks 3–4 = money (Phase 2), Week 5 = employees/tickets, Weeks 6–7 = launch.

## 11. Launch checklist (before Phase 4 publicity)

- [ ] Backup taken AND restore actually tested
- [ ] Admin 2FA on, no default passwords, secrets only in server env file
- [ ] Payment verify flow tested with your own money, then refunded
- [ ] Suspended-site and expired-site pages look proper (no errors)
- [ ] Support email inbox monitored daily; ticket reply within same day
- [ ] Pricing page prices match plan table in Admin — no mismatches

## 12. What NOT to build first (common traps)

❌ Drag-and-drop builder · ❌ Native mobile apps · ❌ Marketplace · ❌ AI generator · ❌ 50 templates · ❌ Multi-server hosting panels (like cPanel clone) · ❌ Own payment gateway
✅ Publish works + payment verified + 10 happy users **beats** all of the above.

## 13. Immediate next step

Start Phase 0 today: domain + server + repo. When code starts, build in Phase 1 order (auth → admin/plans → dashboard → editor → publish). Give me the actual `oxycarebd` code/repo access and Phase 1 can be implemented step by step, feature by feature, with tests at each step.
