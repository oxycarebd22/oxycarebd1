# OxyCare BD — Senior Project Analyst Report (Banglish)

> **Source report analyzed:** `FINAL_PROJECT_REPORT.md` (831 lines, 15 December 2026, v2.0.0) — পুরোটা পড়ে A–Z analysis
> **Analysis date:** 15 December 2026
> **Workspace:** `C:\Users\windows11\Downloads\New folder\oxycarebd`
> **Note:** Message-এ কোনো report paste করা ছিল না, তাই workspace-এর `FINAL_PROJECT_REPORT.md` কে main report হিসেবে ধরা হয়েছে। পাশে থাকা পুরোনো `PROJECT_ANALYSIS_REPORT.md` report অনুযায়ী stale, তাই ওটার numbers quote করা হয়নি।
> **Method:** Read-only analysis. কোনো code modify করা হয়নি, কিছু publish/send করা হয়নি।

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Report Inventory](#2-report-inventory--phase-1)
3. [Project Overview](#3-project-overview--phase-2)
4. [Section-by-Section Analysis](#4-section-by-section-deep-analysis--phase-3)
5. [Relationship Maps](#5-relationship-mapping--phase-4-most-important)
6. [Consistency Check](#6-consistency-check--phase-5)
7. [Insights and Forecast](#7-insights-and-forecast--phase-6)
8. [Recommendations and Action Plan](#8-recommendations-and-action-plan--phase-7)
9. [Gaps and Clarifying Questions](#9-gaps-and-clarifying-questions)
10. [One-Page Cheat Sheet](#10-one-page-cheat-sheet)

---

## 1. Executive Summary

1. OxyCare BD একটা multi-user Website Publisher SaaS — user signup করে, site বানায়, publish করে, monthly pay করে।
2. Report-এর দাবি: v2.0.0 private beta/demo-এর জন্য feature-complete, public launch code-ready, শুধু owner-এর কাছ থেকে keys/domain/VPS/SMTP/legal input বাকি (`FINAL_PROJECT_REPORT.md:55-62`)।
3. Verified numbers report-এ: 121 routes, 26 tables, 116 tests passed, 200 files (`FINAL_PROJECT_REPORT.md:73-77`)।
4. Core loop (signup → create → draft → publish → pay → support → scheduler) পুরোটা built (`FINAL_PROJECT_REPORT.md:119-129`)।
5. সবচেয়ে বড় reality check: live local data-তে মাত্র 4 users, 3 sites, 0 payments/invoices — real customer/revenue এখনো নেই (`FINAL_PROJECT_REPORT.md:80`, `FINAL_PROJECT_REPORT.md:443-451`)।
6. Public launch আটকে আছে 4টা owner-dependent জিনিসে: SSLCommerz/Stripe keys, domain+VPS+DNS/TLS, real SMTP, lawyer review (`FINAL_PROJECT_REPORT.md:59-62`)।
7. Docker Compose full stack এখনো end-to-end run হয়নি, subdomain routing real DNS দিয়ে প্রমাণিত নয় (`FINAL_PROJECT_REPORT.md:643-645`, `FINAL_PROJECT_REPORT.md:672`)।
8. Report নিজেই honest: Paddle stub, yearly billing/auto-renewal/refund নেই, custom domain শুধু plan field (`FINAL_PROJECT_REPORT.md:664-676`)।
9. Spot-check-এ বর্তমান workspace report-এর snapshot থেকে এগিয়ে গেছে: HEAD `30daac4`, 181 routes, 39 tables, 153 test functions — মানে report snapshot outdated হওয়ার ঝুঁকি আছে (§6 দেখুন)।
10. সোজা কথা: demo/beta চালাতে সমস্যা নেই, কিন্তু public launch-এর deadline এখনো calendar date-এ নেই — Report-এ এটা নেই, শুধু step-based roadmap আছে।

> **Recap:** Product built আছে, কিন্তু business proof (paying user) এখনো zero; launch এখন code-এর চেয়ে owner/ops কাজের ওপর নির্ভরশীল।

---

## 2. Report Inventory — Phase 1

| Item | Report যা বলে | Evidence |
|---|---|---|
| Report title | "OxyCare BD — Final Project Report" | `FINAL_PROJECT_REPORT.md:1` |
| Project name | OxyCare BD — Website Publisher Platform (multi-user SaaS) | `FINAL_PROJECT_REPORT.md:9` |
| Reporting period | **Report-এ এটা নেই** — শুধু একটা date আছে | `FINAL_PROJECT_REPORT.md:11` |
| Report date | 15 December 2026 | `FINAL_PROJECT_REPORT.md:11` |
| Author | **Report-এ এটা নেই** — কোনো ব্যক্তি/team-এর নাম নেই, শুধু "generated from live code analysis" লেখা | `FINAL_PROJECT_REPORT.md:828-831` |
| Version | v2.0.0 (`app_version = "2.0.0"`) | `FINAL_PROJECT_REPORT.md:13` |
| Git snapshot | Branch `feature/redesign-bilingual`, HEAD `091c2b0` | `FINAL_PROJECT_REPORT.md:14` |
| Verified test run | `pytest backend/tests -q` → 116 passed, 3 warnings, 51.69 s | `FINAL_PROJECT_REPORT.md:15` |
| Companion file | `CLIENT_PRESENTATION.html` (slide version) | `FINAL_PROJECT_REPORT.md:17` |
| Superseded file | `PROJECT_ANALYSIS_REPORT.md` = old pre-v2 prototype (18 tests/10 tables), stale, quote করবেন না | `FINAL_PROJECT_REPORT.md:18` |

**Sections/headings present (26 numbered blocks + 3 appendices):**
§1 Executive summary, §2 Business & product overview, §3 Users/roles/permissions, §4 Pages & screens, §5 System architecture, §6 Technology stack, §7 Frontend deep dive, §8 Backend deep dive (routers & services), §9 Flowchart: website goes live, §10 Flowchart: payment works, §11 Plans & pricing, §12 Database deep dive (26 tables), §13 Files on disk, §14 Security design, §15 Language/Banglish/auto-translation, §16 Background jobs/analytics/notifications, §17 Quality/tests, §18 Repository inventory, §19 Configuration (.env), §20 Deployment (Docker/Caddy), §21 Honest status: ready vs not yet, §22 Roadmap & launch checklist, §23 How to run/stop/test, Appendix A Routes, Appendix B DB tables, Appendix C Key source files (`FINAL_PROJECT_REPORT.md:24-49`)।

**Report type:** এটা weekly/sprint status report না — এটা একটা **final/executive + technical A–Z project report**। নিজের ভাষায়: "Complete A–Z report… everything in one file" (`FINAL_PROJECT_REPORT.md:3-5`)। Milestone/handover টাইপের, কারণ এখানে launch checklist আর "ready today vs not yet" appraisal আছে।

> **Phase 1 recap:** 1টা file, 831 lines, 26 sections + 3 appendices, v2.0.0 snapshot। Author আর reporting period Report-এ নেই — এটা প্রথম দুইটা gap।

---

## 3. Project Overview — Phase 2

**Goal:** Bangladeshi local business (shop, clinic, coaching centre, freelancer, agency) যারা developer/hosting manage করতে পারে না, তারা template বেছে type করে photo upload করে নিজের website publish করতে পারে (`FINAL_PROJECT_REPORT.md:88-91`)। মানে সহজ ভাষায়: WordPress/hosting-এর ঝামেলা ছাড়া "click Publish, website live"।

**Scope (core loop, 9 steps):** Landing → register/login (+JWT, refresh rotation, admin TOTP) → create site → draft edit + preview + media → Publish → live at `/site/<subdomain>/` → plan কেনা (manual bKash/Nagad/bank বা online SSLCommerz/Stripe) → tickets/support → analytics/admin dashboard → scheduler expiry (`FINAL_PROJECT_REPORT.md:121-129`)।

**Stakeholders:**

- Customer (`user`): নিজের site/media/billing/tickets manage করে (`FINAL_PROJECT_REPORT.md:139`)
- Employee/staff: tickets reply/assign/resolve করে (`FINAL_PROJECT_REPORT.md:140`)
- Admin: operator, সবকিছু except super_admin promotion (`FINAL_PROJECT_REPORT.md:141`)
- Super_admin: owner/bootstrap admin, full control (`FINAL_PROJECT_REPORT.md:142`)
- ব্যক্তিগত নাম/কোম্পানির নাম: **Report-এ এটা নেই** — শুধু role-level stakeholder আছে।

**Team:** Team size, member names, RACI — Report-এ এটা নেই। শুধু role আছে।

**Tech stack (summary, detail §4-এ):** Python 3.12+ + FastAPI, SQLAlchemy, SQLite (dev) → PostgreSQL (prod), Alembic 0001–0003, PyJWT + PBKDF2-SHA256, SSLCommerz/Stripe, Pillow, Vanilla HTML/CSS/JS (no React/build step), Docker + Caddy (`FINAL_PROJECT_REPORT.md:221-235`)।

**Timeline:** কোনো calendar deadline/milestone date Report-এ নেই। শুধু step-based roadmap: Demo → Keys+domain → Sandbox proof → Soft launch → Scale (`FINAL_PROJECT_REPORT.md:690-696`), আর বিস্তারিত Step 4–13 table (`FINAL_PROJECT_REPORT.md:698-707`)।

**Budget:** Actual project budget/spent — Report-এ এটা নেই। শুধু future খরচের estimate: domain ~$10–20/yr, VPS ~$6–24/mo (`FINAL_PROJECT_REPORT.md:650-651`), templates-এর budget ~$20–40 (`FINAL_PROJECT_REPORT.md:702`), gateway % fee per transaction (`FINAL_PROJECT_REPORT.md:700`)।

**Current overall status:** Report-এর নিজের verdict হলো **"private beta/demo-র জন্য On Track, public launch-এর জন্য At Risk (owner-input dependent)"** — কারণ লেখা আছে "feature-complete for a private beta/demo and code-ready for a public launch, pending only things that must come from the business owner" (`FINAL_PROJECT_REPORT.md:55-57`), আর §21-এর table-এ launch blockers গুলো ⚠️ দিয়ে চিহ্নিত (`FINAL_PROJECT_REPORT.md:664-676`)। Evidence: 116 tests passing (`FINAL_PROJECT_REPORT.md:15`), কিন্তু 0 real payments/invoices (`FINAL_PROJECT_REPORT.md:443-451`) আর compose stack untested (`FINAL_PROJECT_REPORT.md:644-645`)।

> **Phase 2 recap:** Product goal পরিষ্কার, stack ছোট monolith, কিন্তু team/budget/deadline-এর কোনো concrete plan Report-এ নেই — launch এখন people/process-এর ওপর নির্ভর করে, শুধু code-এর ওপর না।

---

## 4. Section-by-Section Deep Analysis — Phase 3

প্রতি section-এর জন্য: **Ki bola hoyeche / Keno important / Key numbers / Red flag** একসাথে দেওয়া হলো।

### §1 Executive summary

- **Ki:** v2.0.0 built, beta-ready, launch-এর বাকি শুধু owner inputs; সব core feature + 116 tests (`FINAL_PROJECT_REPORT.md:55-67`)।
- **Keno important:** পুরো report-এর thesis এটাই — বাকি সব section এই দাবির প্রমাণ/ব্যাখ্যা।
- **Numbers:** 121 routes, 26 tables, 116 tests/17 files, 200 files, Python 10,304 lines (`FINAL_PROJECT_REPORT.md:71-80`)।
- **Flag:** "pending only things from owner" (L57) কথাটা optimistic — §20 বলে compose stack run-ই হয়নি (L644-645), অর্থাৎ শুধু owner input না, নিজেদের smoke test-ও বাকি।

### §2 Business & product overview

- **Ki:** Problem (developer hire/hosting কঠিন), monthly subscription model, Banglish-first identity, 9-step core loop (`FINAL_PROJECT_REPORT.md:88-129`)।
- **Keno important:** এটাই business case — কে pay করবে, কেন করবে।
- **Numbers:** Free ৳0/১ site/100MB, Pro ৳499 বা $9/৫ sites/5GB, Business ৳1,499 বা $25/২৫ sites/25GB (`FINAL_PROJECT_REPORT.md:97-103`)।
- **Flag:** Custom-domain "yes\*" — footnote বলে real DNS/TLS routing launch step (`FINAL_PROJECT_REPORT.md:105`), মানে plan-এ field থাকলেও feature এখনো live না। Client-কে এটা স্পষ্ট করে বলতে হবে।

### §3 Users, roles & permissions

- **Ki:** 4 roles (`user/employee/admin/super_admin`), server-side `require_role`, suspended user blocked, email verification ছাড়া site create/publish blocked, prod-এ admin TOTP mandatory (`FINAL_PROJECT_REPORT.md:135-144`)।
- **Keno important:** Access control ভুল হলে পুরো SaaS compromise হয়।
- **Flag:** Role escalation-এর protection আছে (admin, super_admin বানাতে পারে না — L141), ভালো। কিন্তু "who is owner" নাম Report-এ নেই।

### §4 Pages & screens

- **Ki:** Public pages (/, /about, /terms…), panel `/app` (20 routes), staff/admin panel, customer site `/site/<sub>/`, template preview, SEO files, dev-only API docs (`FINAL_PROJECT_REPORT.md:150-165`)।
- **Keno important:** User journey-এর surface এটাই — dead page মানেই lost customer।
- **Flag:** Legal pages-এ স্পষ্ট লেখা "lawyer review required before launch" (`FINAL_PROJECT_REPORT.md:153`) — এটা launch blocker, §21-এও আছে (L671)। Panel route count-টাও ambiguous: "11 user + staff + 7 admin + editor/invoice detail" যোগ করলে 20-এর বেশি হয় (L163-164), counting method পরিষ্কার না।

### §5 System architecture

- **Ki:** একটাই Python process সব serve করে — landing, panel, API, generated sites, media। আলাদা frontend server/Redis/Celery/CDN নেই (`FINAL_PROJECT_REPORT.md:171-173`)। App factory `create_app` প্রতিটা test isolated করে (L209-213)।
- **Keno important:** Simplicity ভালো (এক process deploy করা সহজ), কিন্তু scale/isolated failure-এর সীমাবদ্ধতাও এখান থেকে আসে।
- **Numbers:** 9 routers, 13 services (L78)।
- **Flag:** SQLite → PostgreSQL migration path আছে (L182), কিন্তু prod compose untested — architecture ঠিক থাকলেও ops proof বাকি।

### §6 Technology stack

- **Ki:** FastAPI ≥0.115,<1.0, SQLAlchemy ≥2.0, Alembic, Pydantic, PyJWT HS256 + PBKDF2 600k iterations, stripe SDK, SSLCommerz via httpx, Pillow, segno, pytest+Playwright, Vanilla JS, Docker+Caddy (`FINAL_PROJECT_REPORT.md:221-235`)।
- **Keno important:** Version ranges pinned, lock file নেই ("14 pinned ranges, no lock file" — L219) — reproducibility-র জন্য এটা একটা ছোট risk: পরে install করলে version drift হতে পারে।
- **Flag:** Paddle = stub only (L229) — config-এ থাকলেও feature নেই, §10/§21-এও স্বীকার করা (L365, L675)।

### §7 Frontend deep dive

- **Ki:** Vanilla HTML/CSS/JS ES-modules, no build step, hand-written SVG charts (chart library নেই), bundled fonts (Google Fonts নেই, offline কাজ করে), i18n dictionaries bn-mix 44KB + en 29KB, 360/768/1280px responsive, light/dark (`FINAL_PROJECT_REPORT.md:241-264`)।
- **Keno important:** Build step নেই মানে deploy সহজ, কিন্তু বড় হলে maintainability-র প্রশ্ন ওঠে। Offline fonts local business-এর জন্য practical plus।
- **Numbers:** panel `app.js` 314 lines, admin view সবচেয়ে বড় 372 lines (`FINAL_PROJECT_REPORT.md:246-251`)।
- **Flag:** Accessibility gates আছে (contrast, zero dead controls — L263-264), ভালো; কিন্তু এগুলো script দিয়ে, CI-এর কথা Report-এ নেই।

### §8 Backend deep dive

- **Ki:** Entry `main.py` 142 lines wiring-only; 9 routers (auth 570 lines সবচেয়ে বড়, admin 568, billing 367, sites 356…), 13 services (publish, billing, plans, security_ops 295, invoices, notify, analytics, jobs 242, dashboard, email, bootstrap, site_logic, out) (`FINAL_PROJECT_REPORT.md:270-314`)।
- **Keno important:** কোন file কোথায় আছে জানলে bug খুঁজতে সুবিধা; business logic services-এ, HTTP layer routers-এ — clean separation।
- **Flag:** Router count 9 — spot-check-এ workspace-এ এখন 17 routers আছে (§6), মানে snapshot-এর পরে scope বেড়েছে।

### §9 Flowchart — website goes live

- **Ki:** Publish gate: plan-limit + email-verified check → pass হলে atomic publish (temp file + rename) → version snapshot → LIVE; fail হলে structured Banglish error (`FINAL_PROJECT_REPORT.md:320-338`)।
- **Keno important:** এটা product-এর হৃদয় — publish atomically হলে half-written page থাকে না, rollback এক click (L337-338)।
- **Flag:** Publish blocked হওয়ার দুইটা কারণ (limit, unverified) — কিন্তু downgrade-এর পর existing site চলতে থাকে, নতুনটা block হয় (§2.2, L108-110)। Customer-এর কাছে এটা communicated কিনা Report বলে না।

### §10 Flowchart — payment works + currency matrix

- **Ki:** দুই path: manual (bKash/Nagad/bank order → admin verify/reject → subscription+invoice) আর online (SSLCommerz BDT / Stripe USD → signed webhook → server re-verify → idempotent paid) (`FINAL_PROJECT_REPORT.md:344-371`)।
- **Keno important:** টাকার জায়গায় ভুল মানে business বন্ধ। Currency matrix server-side enforced: SSLCommerz=BDT only (৳499/৳1,499), Stripe=USD only ($9/$25), Paddle stub 501 (L358-365)।
- **Numbers/mechanism:** Webhook dedupe by `event_id` unique, invoice exactly once per source (L367-369) — duplicate callback double-charge/double-extend করবে না, এটা শক্ত design।
- **Flag:** "no yearly billing, no recurring auto-renewal, no refunds/proration" (L370-371) — প্রতিটা payment fresh 30-day period কেনে। Churn আর manual renewal friction বাড়বে, business risk।

### §11 Plans & pricing

- **Ki:** `Money(amount_minor, currency)` canonicalization — BDT major units vs USD cents আলাদা handle করে, classic "৳499 shown as ৳4.99" bug এড়ায় (`FINAL_PROJECT_REPORT.md:379-381`)। Admin plan create/update/archive করতে পারে, archived plan existing subscriber-এর terms রাখে (L382-383)।
- **Keno important:** টাকার unit ভুল হলে সবচেয়ে বড় ক্ষতি; এই section সেই ভয়ের উত্তর।
- **Flag:** Pricing draft (Free/Pro/Business) — final confirm roadmap Step 12-এ (`FINAL_PROJECT_REPORT.md:706`)।

### §12 Database deep dive (26 tables)

- **Ki:** SQLAlchemy models 369 lines, 26 app tables + `alembic_version` = 27 SQLite-এ; groups: Core 12, Wave-2 security 4, Wave-3 backbone 10 (`FINAL_PROJECT_REPORT.md:392-439`)। Migrations 0001–0003, startup-এ SQLite backup (newest 5) তারপর `upgrade head` (`FINAL_PROJECT_REPORT.md:453-461`)।
- **Keno important:** Data model-ই product — user↔site↔plan↔subscription↔invoice সব relation এখানে।
- **Live data (সবচেয়ে গুরুত্বপূর্ণ reality):** plans 3, users 4 (1 super_admin + 3 test, সব Free), sites 3 published, audit_logs 2, refresh_sessions 2, security_events 2 — আর invoices/notifications/stats/versions/jobs/payments/subscriptions সব **0** (`FINAL_PROJECT_REPORT.md:443-451`)। Report নিজেই লিখেছে "demo/test data only, no real customers or revenue yet" (L80)।
- **Flag:** Backup = DB file + `published_sites/` একসাথে copy (L460-461) — একটা ভুললে data/file mismatch। Operational fragility।

### §13 Files on disk

- **Ki:** `published_sites/<sub>/index.html` atomic write; media upload pipeline: 5MB cap → magic-byte sniff → Pillow re-encode (EXIF strip) → thumbnail → random 12-char `public_id` → alt text; plan quota আগে check (`FINAL_PROJECT_REPORT.md:476-489`)।
- **Keno important:** User-uploaded file-ই সবচেয়ে বড় attack surface; re-encode + magic-byte ঠিক approach।
- **Flag:** Subdomain routing flag আছে কিন্তু "needs real DNS/TLS to prove" (L487-489) — path-based `/site/<sub>/` কাজ করে, real subdomain প্রমাণ বাকি।

### §14 Security design

- **Ki:** PBKDF2-SHA256 600k iterations, rotating refresh families (reuse = whole family revoke), single-use hashed email tokens, TOTP 2FA (prod-এ admin mandatory), login lockout + rate limit, append-only audit log + CSV export, CSP/headers/6MB body limit, prod-এ default secret থাকলে app start-ই refuse করে (`FINAL_PROJECT_REPORT.md:495-510`)।
- **Keno important:** এটা SaaS-এর trust layer — ভালো design থাকলে breach risk কমে।
- **Flag:** `test_security_lab.py` 18 tests regression cover করে (L509-510), ভালো। কিন্তু bootstrap admin password "change immediately" দায়িত্ব owner-এর (L616) — ভুল হলে সবচেয়ে বড় hole নিজের দরজায়।

### §15 Language: Banglish default

- **Ki:** Default voice Banglish (bn-mix) সবার জন্য, English `?lang=en`/cookie দিয়ে; dictionaries parity + style check `check_banglish.py` দিয়ে; customer site bilingual (`source_lang` + translations JSON); auto-translation optional (`none|libretranslate|deepl|google|custom_http`, default `none`), failure publish block করে না (`FINAL_PROJECT_REPORT.md:516-528`)।
- **Keno important:** BD audience-এর জন্য এটা product differentiator — "আপনার Website এখন Live!" টাইপ voice (L114)।
- **Flag:** Translation provider default `none` — মানে bilingual content owner-কে নিজে দিতে হবে যতক্ষণ provider সেট না হয়।

### §16 Background jobs, analytics, notifications

- **Ki:** In-process scheduler + DB locks (double-run আটকায়), runs `job_runs`-এ record; jobs: expiry/downgrade, 7d/1d warning emails, analytics flush; analytics cookieless, 30-second buffered flush, daily salted hash uniques, bots আলাদা; notifications deduped keys+params; announcements severity+window; contact form rate-limited (`FINAL_PROJECT_REPORT.md:534-548`)।
- **Keno important:** Scheduler না হলে subscription expire/warning নিজে চলবে না — manual কাজ বাড়ত।
- **Flag:** Job locks in-process design — scale করতে গেলে (multiple workers) lock logic-ই ভরসা, Report-এ scale proof নেই।

### §17 Quality: tests & gates

- **Ki:** 116 tests passing; distribution (`FINAL_PROJECT_REPORT.md:556-575`): security_lab 18, wave4_ui 11, payments 10, wave3_data 10, banglish 8, wave1 8, currency_matrix 7, i18n 7, translate 7, config_guard 5, frontend_links 5, wave5_matrix 5, flow 4, step2 4, migrations 3, templates 2, wave6_e2e 2। Per-release gates: pytest (shuffled run), ruff, check_banglish, check_links, check_contrast (L577-578+)।
- **Keno important:** এই section "116 passed" দাবির প্রমাণ — কোন area বেশি cover হয়েছে দেখা যায়।
- **Flag:** Wave6 Playwright e2e "skipped if browser unavailable" (L574, আর §6 L233) — verified run-এ skip হয়েছিল কিনা Report স্পষ্ট বলে না। "116 passed" বলা হলেও skipped count ambiguous।

### §18 Repository & file inventory

- **Ki:** 200 project files (excl. .venv/caches/binaries): 70 .py, 32 .png, 21 .js, 20 .md, 13 .woff2, 10 .html, 7 .json, 4 .css, 4 .bat (`FINAL_PROJECT_REPORT.md:587-589`)।
- **Keno important:** Handover-এর জন্য inventory দরকার — নতুন developer কোথা থেকে শুরু করবে।
- **Flag:** "misc" category-র সংখ্যা দেওয়া নেই (181 + misc = 200, মানে ~19 misc) — ছোট inventory gap।

### §19 Configuration (.env)

- **Ki:** `.env.example` (84 lines) থেকে copy, root থেকে explicitly load; JWT_SECRET first run-এ random, prod default refuse করে; SMTP blank = dev outbox; payment keys server-only; PADDLE present কিন্তু not implemented (`FINAL_PROJECT_REPORT.md:607-630`)।
- **Keno important:** Secret management-ই launch security — "never commit .env, never share secrets in chat" (L608)।
- **Flag:** Company name/address/social সব blank-ish ("fill real values before launch" — L617) আর BOOTSTRAP_ADMIN password change-এর দায় owner-এর — misconfiguration-ই এখানে সবচেয়ে বড় launch risk।

### §20 Deployment (Docker/Caddy/production)

- **Ki:** Dockerfile (python:3.12-slim, non-root appuser, HEALTHCHECK `/api/health`), compose = db (Postgres 16) + app (AUTO_MIGRATE, waits healthy DB) + caddy (auto-HTTPS); volumes db_data/published_sites/caddy_data (`FINAL_PROJECT_REPORT.md:636-649`)।
- **Keno important:** Local-এ চলা মানে prod-এ চলা না — এটাই সেই সীমারেখা।
- **Red flag (সবচেয়ে বড় operational):** "the full compose stack is config-only and has not been run end-to-end yet — first launch must include a full-stack smoke test" (`FINAL_PROJECT_REPORT.md:643-645`)। Caddyfile-এ placeholder `yourdomain.com`, wildcard DNS/TLS operator-এর দায়িত্ব (L646-649)।

### §21 Honest status: ready today vs not yet

- **Ki:** ✅ Built: core loop, manual payments end-to-end, online checkout/webhook code, admin analytics (MRR/revenue/churn/funnel per currency), Banglish UI, backups; ⚠️ Not yet: online payments live, public domain/HTTPS, real email, legal review, subdomain real DNS, custom domains (Step 13), yearly/auto-renew/refund, Paddle, drag-drop/AI/shop/reseller (Steps 13+) (`FINAL_PROJECT_REPORT.md:657-676`)।
- **Keno important:** এটাই সবচেয়ে honest আর দরকারি section — client-কে এই table-টাই দেখানো উচিত।
- **Flag:** Known docs discrepancy নিজেই স্বীকার: old commit claim করেছিল Redis/`/healthz`/`/api/langs` — আসলে নেই, corrections `KNOWN_DISCREPANCIES.md`-তে (L678-680)। ভালো honesty, কিন্তু দেখায় docs drift একটা recurring problem।

### §22 Roadmap & launch checklist

- **Ki:** Golden rule: previous step-এর proof ছাড়া পরের step-এ যাওয়া যাবে না, secrets শুধু server .env-তে owner type করবে (`FINAL_PROJECT_REPORT.md:686-688`)। Flow: Demo ✓ → Keys+domain → Sandbox proof → Soft launch (10 free → 3+ paid) → Scale (শুধু paying user যা চায়) (L690-696)। Table Step 4–13: প্রতিটার owner-input, proof, approx cost আছে (L698-707)।
- **Keno important:** এটা execution plan — কিন্তু calendar date নেই, শুধু proof gate আছে।
- **Flag:** Mermaid-এর numbering (S1–S5) আর table-এর numbering (Step 4–13) মিলে না — reader confusion হতে পারে। Step 12-এর target: "First 10 paying users" (L706) — এটাই ভালো concrete success metric।

### §23 How to run, stop & test

- **Ki:** Windows-এ `START_HERE.bat` double-click (deps conditionally install, JWT_SECRET generate — never printed, health poll 30s), stop = `STOP_SERVER.bat`; manual: uvicorn; verify commands: pytest/check_banglish/check_links/check_contrast; prod: `docker compose up -d --build` (`FINAL_PROJECT_REPORT.md:715-745`)।
- **Keno important:** Non-technical owner-ও চালাতে পারবে — demo-র জন্য জরুরি।
- **Flag:** First admin `admin@oxycarebd.local` password .env থেকে — "change it on first login" (L723-724)। Again, owner discipline-ই security।

### Appendices A–C

- **A (Routes):** 121 routes total claim (`FINAL_PROJECT_REPORT.md:751`), groups: Auth 21, Sites&media 13+2, Billing 15, Tickets/notifications 15, Admin 28, Public 14 (L753-763)।
- **B (Tables):** 26 tables one-line purpose + key columns (L769-797+)।
- **C (Source files):** Key files with line counts — main.py 142, config.py 321, models.py 369, auth.py 570… (`FINAL_PROJECT_REPORT.md:803-824`)।
- **Flag:** Appendix A-এর group numbers যোগ করলে 21+15+15+15+28+14 = **108**, 121 নয় — 13-এর gap Report ব্যাখ্যা করে না (alias/counting method হতে পারে, কিন্তু লেখা নেই)।

> **Phase 3 recap:** Report-এর ভেতরের design শক্ত (atomic publish, idempotent webhook, rotating refresh, currency matrix), কিন্তু numbers-এ দুইটা arithmetic ambiguity (Appendix A sum, §4 panel count) আর একটা বড় ops gap (compose untested) আছে।

---

## 5. Relationship Mapping — Phase 4 (Most Important)

### 5.1 Task → Milestone → Deliverable → Goal

| Task (Report-এ) | Milestone/Step | Deliverable | Goal-এ অবদান | Confidence | Evidence |
|---|---|---|---|---|---|
| Site create → draft edit → Publish | Demo ✓ (Step 1) | Live site `/site/<sub>/` | Core product proof | **High** | §2.4 steps 3–5 (`FINAL_PROJECT_REPORT.md:123-125`), §9 flow |
| Manual order → admin verify | Demo ✓ | Subscription 30d + invoice | Revenue loop (manual) | **High** | §10 manual path (`FINAL_PROJECT_REPORT.md:347-349`) |
| Online checkout → webhook verify | Sandbox proof (Step 3) | Auto-upgrade, no admin click | Self-serve revenue | **Medium** | Code-path ready, live sandbox proof বাকি (§21 L668, §22 L700) |
| Keys + domain + VPS + DNS | Go live (Step 5) | `https://<domain>/api/health` public | Public launch | **High** (dependency হিসেবে) | §22 table L701; §1 blockers L59-62 |
| Soft launch 10 free → 3+ paid | Soft launch (Step 4/S4) | Paying users + feedback | Product-market fit | **Low** | Target আছে (L694, L706), এখনো 0 paid (L80) |
| Builder/AI/shop/reseller | Scale Step 13 | New features | Growth | **Low** | Gate: "only after paying users ask" (L676, L707) |

সহজ analogy: Task = ইট, Milestone = তলার কাজ শেষ, Deliverable = ঐ তলায় উঠে দেখানো যায় এমন ঘর, Goal = পুরো বাড়িতে মানুষ থাকা। এখন ইট আর প্রথম তলা (demo) আছে, মানুষ (paying user) এখনো আসেনি।

### 5.2 Dependency chains (critical path)

| Cause → Effect | Type | Confidence | Evidence |
|---|---|---|---|
| Owner SSLCommerz/Stripe keys দেয় → online payment live হয় | Hard blocker | **High** | §1 L59, §21 L668 |
| Owner domain+VPS+DNS দেয় → HTTPS public site হয় | Hard blocker | **High** | §21 L669, §22 L701 |
| SMTP account দেয় → real verification mail যায় | Hard blocker (real-user signup-এর জন্য) | **High** | §21 L670, §19 L621 (blank = outbox) |
| Lawyer legal pages review করে → public launch legally safe | Hard blocker | **High** | §4 L153, §21 L671 |
| Email verified হয় → site publish allowed | Gate | **High** | §3 L144 (`require_verified`), §9 gate L324 |
| Plan limit check pass → publish allowed; fail → structured block | Gate | **High** | §8 services `plans.py` (L297), §9 L325 |
| Payment verified/paid → subscription + invoice → 30d পর scheduler downgrade | Chain | **High** | §10 L349/L352/L354 |
| Compose smoke test pass → prod deploy safe | Missing proof | **High** (যে এটা বাকি) | §20 L643-645 |

```mermaid
flowchart LR
    O1[Owner: Merchant keys] --> P1[Online payment live]
    O2[Owner: Domain + VPS + DNS] --> P2[HTTPS public launch]
    O3[Owner: SMTP account] --> P3[Real email delivery]
    O4[Lawyer review] --> P4[Legal-safe launch]
    S1[Compose smoke test<br/>এখনো pending] --> P2
    P1 --> SL[Soft launch<br/>10 free - 3+ paid]
    P2 --> SL
    P3 --> SL
    P4 --> SL
    SL --> SC[Scale: শুধু paying user যা চায়]
```

মানে launch-এর critical path সম্পূর্ণ owner/ops নির্ভর — code-এর বাইরের কাজই আসল critical path।

### 5.3 Risk → Impact → Affected → Mitigation

| Risk | Impact | Affected tasks/milestones | Mitigation (Report-এ যা আছে) | Confidence |
|---|---|---|---|---|
| Compose stack untested | Prod-এ প্রথম deploy fail/hang | Go-live Step 5 | Full-stack smoke test আবশ্যক (L644-645) | High |
| Subdomain routing real DNS-এ untested | `<sub>.<domain>` site না খোলা | Custom-domain/subdomain promise | Wildcard DNS+TLS, path routing fallback (`/site/<sub>/`) | High |
| Bootstrap admin default password / weak JWT_SECRET | Full takeover | Security পুরোটা | Prod guard: default থাকলে start refuse (L505, L612) | High |
| SMTP blank/outbox | Real user verification mail পায় না | Signup → publish gate | SMTP provider + test mail (Step 9, L704) | High |
| Legal pages draft | Compliance/consumer dispute risk | Public launch Step 12 | Lawyer review (L671) | High |
| No auto-renew/refund/yearly | Renewal friction, churn বাড়ে | Revenue retention | Future feature; এখন fresh 30d period (L370-371) | Medium |
| No lock file (version ranges) | Future install drift | Reproducibility | Pinned ranges আছে (L219), lock তৈরি করা উচিত (analyst inference) | Medium |
| DB+published_sites আলাদা backup | Partial restore → broken sites | Ops/backup | দুটো একসাথে copy (L460-461) | High |

### 5.4 Issue → Root cause → Owner → Status

| Issue | Root cause (Report অনুযায়ী) | Owner (role) | Status |
|---|---|---|---|
| Online payment live না | Merchant account/keys এখনো আসেনি | Business owner (unnamed) | ⚠️ Blocked — code sandbox-ready (L668) |
| Domain/HTTPS নেই | Domain/VPS কেনা হয়নি, Caddyfile placeholder | Business owner | ⚠️ Blocked (L669) |
| Real email নেই | SMTP account নেই, dev outbox fallback | Business owner | ⚠️ Fallback চলছে (L670, L621) |
| Legal draft | Company info + lawyer review বাকি | Business owner + lawyer | ⚠️ Draft only (L671) |
| Subdomain real DNS untested | Wildcard DNS/TLS setup হয়নি | Operator/Dev (unnamed) | ⚠️ Flag implemented, proof নেই (L672) |
| Paddle 501 stub | Intentionally build করা হয়নি | — | Stub, offer করা হয় না (L365) |
| Old docs claim (Redis/`/healthz`) ভুল ছিল | Old commit message overstated | Team (unnamed) | Corrected in `KNOWN_DISCREPANCIES.md` (L678-680) |

### 5.5 Budget/Resource → Task → Timeline impact

| Resource/Input | Task | Timeline impact | Evidence/Confidence |
|---|---|---|---|
| Domain ~$10–20/yr + VPS ~$6–24/mo | Go live | টাকা দিলেই শুরু, কিন্তু date Report-এ নেই | L650-651, L701 — **High** (যে খরচ লাগবে) |
| Templates budget ~$20–40 + logo/photos | Step 6 Templates | Content ছাড়া template proof হয় না | L702 — **High** |
| Staff list + commission rule | Step 10–11 | Support rota ছাড়া soft launch risky | L705 — **Medium** |
| Support hours + first customer type confirm | Step 12 Launch | Soft launch-এর আগের gate | L706 — **High** |

আসলে budget এখানে বড় অঙ্ক না — বড় জিনিস হলো **owner-এর সময় আর সিদ্ধান্ত**। Report-এ কোনো calendar date নেই বলে timeline impact সংখ্যায় বলা যায় না।

### 5.6 Owner → Tasks → Workload

| Role | Tasks (Report অনুযায়ী) | Workload info |
|---|---|---|
| Super_admin / owner | Role changes, plans, audit, reconciliation, system health, keys/domain/legal দেওয়া | **Report-এ এটা নেই** — per-person load, team size নেই |
| Admin/employee | Ticket reply/assign/resolve, manual payment verify, canned replies | SLA first-response আছে (§8 tickets), কিন্তু rota/hours শুধু roadmap-এ confirm করার কথা (L706) |
| User/customer | Site create/edit/publish, pay, ticket open | Self-serve design (L139) |

```mermaid
flowchart TD
    DEV[Code: core loop built<br/>116 tests region] --> DEMO[Demo / Private beta<br/>READY]
    DEMO --> GATE{Owner inputs<br/>keys · domain · SMTP · legal}
    GATE -->|সব পেলে| SMOKE[Compose smoke + sandbox proof]
    SMOKE --> SOFT[Soft launch<br/>10 free - 3+ paid]
    GATE -->|একটাও না পেলে| STALL[Demo-তেই আটকে থাকে<br/>revenue loop manual only]
    SOFT --> SCALE[Scale features<br/>শুধু demand থাকলে]
```

### 5.7 Decision → Consequence → Follow-up

| Decision (Report-এ) | Consequence | Follow-up |
|---|---|---|
| D8: draft ≠ live, atomic publish + version snapshot (§9, L295) | Rollback এক click, half-write হয় না | Version history UI চলছে; failed write সুরক্ষিত |
| D7: cookieless analytics (§16, L538) | Privacy-safe uniques, tracking cookie নেই | `site_stats_daily` owner view (`GET /api/sites/{id}/stats`) |
| Money canonicalization (`money.py`) (§11, L379-381) | BDT/USD unit bug এড়ানো | Currency matrix tests (7 tests, L564) |
| Banglish default, switch hidden (§15, L516-518) | BD user-এর জন্য friction কম | `SHOW_LANG_SWITCH=false` default (L618) |
| Golden rule: proof ছাড়া পরের step না (§22, L686-688) | Scope creep আটকায় | Step 13 features paying-user gate-এ (L707) |

Decisions D1–D11 বিস্তারিত `docs/DECISIONS.md`-তে আছে বলে §17 উল্লেখ করে (L581), কিন্তু সেগুলোর contents Report-এ নেই — শুধু D7/D8 এই report-এ ব্যাখ্যা করা।

### 5.8 Metric → Cause → Impact

| Metric | Underlying cause | Business/technical impact | Confidence |
|---|---|---|---|
| 116 tests passed | Wave-wise test suites (security 18, payments 10…) | Confidence বাড়ে, কিন্তু Playwright skip ambiguity (L574) | Medium |
| 0 invoices/payments/subscriptions | এখনো real user নেই | Revenue proof zero — beta ≠ product-market fit | **High** (L443-451) |
| 3 sites published (demo) | Test users দিয়ে demo data | Demo দেখানো যায়, traction প্রমাণ হয় না | High (L447) |
| 121 routes (claimed) | 9 routers-এর API surface | বড় surface = বেশি maintenance; current workspace-এ 181 (spot-check) | Medium |
| MRR/churn/funnel dashboard আছে (code) | Admin analytics real data থেকে | Data না আসা পর্যন্ত metric ফাঁকা — dashboard ≠ revenue | High (L660) |

> **Phase 4 recap:** সবচেয়ে গুরুত্বপূর্ণ relation হলো — code প্রায় শেষ, কিন্তু launch-এর প্রতিটা hard blocker owner/ops-এ। আর business-এর শেষ goal (paying user) এখনো 0, তাই scale-এর সিদ্ধান্ত এখন নেওয়া যাবে না।

---

## 6. Consistency Check — Phase 5

### 6.1 ভেতরের consistency (Report বনাম Report)

| Check | ফলাফল | Evidence |
|---|---|---|
| Test distribution sum | ✅ 18+11+10+10+8+8+7+7+7+5+5+5+4+4+3+2+2 = **116** মিলে | `FINAL_PROJECT_REPORT.md:558-575` |
| DB table groups sum | ✅ Core 12 + Wave2 4 + Wave3 10 = **26** মিলে | `FINAL_PROJECT_REPORT.md:426-437` |
| Appendix A route groups sum | ❌ 21+15+15+15+28+14 = **108 ≠ 121** — 13-এর gap ব্যাখ্যা নেই | `FINAL_PROJECT_REPORT.md:753-763` vs L751 |
| §4 panel route count | ⚠️ "11 user + staff + 7 admin + editor/invoice" যোগফল 20-এর সঙ্গে পরিষ্কার মিলে না | `FINAL_PROJECT_REPORT.md:163-165` |
| "116 passed" vs Playwright skip | ⚠️ Wave6 e2e skip হতে পারে (L574), কিন্তু verified run-এ skip সংখ্যা দেওয়া নেই | `FINAL_PROJECT_REPORT.md:15`, `FINAL_PROJECT_REPORT.md:574` |
| "Code-ready for public launch" vs compose untested | ⚠️ Optimistic tension: L56-57 বনাম L644-645 | দুই জায়গাতেই quote উপরে |
| Step numbering mermaid vs table | ⚠️ S1–S5 বনাম Step 4–13 — reader-এর জন্য confusing | `FINAL_PROJECT_REPORT.md:690-707` |
| Plans/custom-domain | ✅ "yes\*" footnote-এ routing বাকি স্বীকার করা | `FINAL_PROJECT_REPORT.md:103-105` |
| Old report numbers (18 tests) | ✅ FINAL নিজেই stale mark করেছে, quote করতে মানা | `FINAL_PROJECT_REPORT.md:18` |

### 6.2 Facts vs Inferences vs Unknowns

**Facts (Report-এ সরাসরি লেখা):**

- v2.0.0, 15 Dec 2026, branch `feature/redesign-bilingual`, HEAD snapshot `091c2b0` (L11-15)
- 121 routes, 26 tables, 116 tests, 200 files দাবি (L73-77)
- Live data: 4 users, 3 sites, 0 payments/invoices (L80, L443-451)
- Compose untested, subdomain untested, Paddle stub, no auto-renew (L643-645, L672-675)
- Plans ৳0/499/1,499, $0/9/25 (L99-100)

**Inferences (analyst reasoning, Report-এ সরাসরি নেই):**

- Launch deadline আদৌ calendar-এ নেই বলে "on time" বলা যায় না — শুধু "blocked on owner inputs" বলা যায়।
- Manual renewal (auto-renew নেই) churn বাড়াবে — business inference, Report churn risk হিসেবে label করে না।
- Single-process monolith দিয়ে শুরুতে ঠিক আছে, scale হলে Postgres+worker লাগবে — architecture inference।

**Unknowns (Report-এ এটা নেই):**

- Author, reporting period, team members/size, RACI
- Actual budget/spent, কোনো calendar deadline/milestone date
- Formal risk register (probability×impact), KPI targets (MRR/churn target কত?)
- Per-person workload, support rota, support hours
- Restore drill আসলেই করা হয়েছিল কিনা, নাকি শুধু documented (`docs/RUNBOOK.md` উল্লেখ L662) — ambiguous

### 6.3 Workspace spot-check (Report snapshot বনাম বর্তমান ফোল্ডার) — ⚠️ গুরুত্বপূর্ণ

শুধু সংখ্যা মিলিয়ে দেখা হয়েছে, code বদলানো হয়নি। ফলাফল: **বর্তমান workspace Report-এর snapshot থেকে এগিয়ে গেছে** —

| Item | Report-এ (snapshot) | Current workspace (spot-check, 15 Dec 2026) | Confidence |
|---|---|---|---|
| Git HEAD | `091c2b0` (L14) | `30daac4` (2026-12-15 21:25 +0600), branch মিলে `feature/redesign-bilingual` | High |
| Routers | 9 (L78) | `backend/app/routers/`-এ 17 non-init .py (blog, products, domains, ai_assist, api_keys… নতুন) | High |
| Services | 13 (L78) | 24 non-init .py | High |
| Tables | 26 (L74) | `backend/app/models.py`-তে 39টি `__tablename__` (products, shop_orders, blog_posts, custom_domains, discount_codes, api_keys…) | High |
| Routes | 121 (L73) | `docs/ROUTES.md`-এ 181 route lines | High |
| Tests | 116 passed / 17 files (L15, L75) | 25 test files, 153টি `def test_` function (collected count হতে পারে ভিন্ন) | Medium (function count proxy) |
| Version | 2.0.0 (L13) | `VERSION` file 2.0.0, `config.py` `app_version="2.0.0"` — মিলে | High |

এর মানে: Report-এর মূল thesis (core loop built) ভুল প্রমাণ হয় না, কিন্তু **এর numbers এখন পেছনের snapshot**। আরো বড় কথা, Report §21/§22 বলে shop/reseller/custom-domain/AI জাতীয় feature "build only after paying users ask" (L676, L707) — অথচ workspace-এ ঐ জাতীয় module-এর নাম দেখা যাচ্ছে যদিও Report অনুযায়ী paying user এখনো 0। এটা scope creep-এর সম্ভাব্য লক্ষণ (inference, confidence **Medium** — intent/timeline Report-এ নেই)। Client-এর কাছে পুরোনো সংখ্যা quote করার আগে নতুন snapshot দরকার।

> **Phase 5 recap:** Report নিজের ভেতরে বেশিরভাগ জায়গায় consistent, কিন্তু routes-এর arithmetic আর Playwright skip ambiguity আছে; তার চেয়ে বড় হলো workspace এখন report-এর চেয়ে বড় — snapshot refresh ছাড়া client presentation-এ এই numbers ব্যবহার risky।

---

## 7. Insights and Forecast — Phase 6

### Top 5 strengths

1. **Core loop সত্যিই end-to-end** — signup→publish→pay (manual+online code)→invoice→ticket→scheduler (`FINAL_PROJECT_REPORT.md:119-129`, §21 ✅ L659)।
2. **Payment safety design শক্ত** — currency matrix server-side, webhook idempotent, invoice exactly-once (`FINAL_PROJECT_REPORT.md:358-369`)।
3. **Security design mature** — rotating refresh families, TOTP, lockout, audit, prod secret guard (`FINAL_PROJECT_REPORT.md:495-510`)।
4. **Atomic publish + rollback** — half-written live page হয় না, version snapshot আছে (`FINAL_PROJECT_REPORT.md:332-338`)।
5. **Honesty** — §21 "ready vs not yet" আর `KNOWN_DISCREPANCIES.md` স্বীকার করা (L664-680) client trust-এর জন্য ভালো।

### Top 5 concerns

1. **Revenue proof zero** — 0 payments/invoices/subscriptions, 4 demo users (`FINAL_PROJECT_REPORT.md:443-451`)। Beta-ready ≠ business-ready।
2. **Prod path unproven** — compose untested (`FINAL_PROJECT_REPORT.md:643-645`), subdomain real DNS untested (L672)।
3. **Launch সম্পূর্ণ owner-dependent, date নেই** — keys/domain/SMTP/lawyer ছাড়া এগোনো যায় না, কিন্তু কে কবে দেবে Report-এ নেই।
4. **Manual renewal friction** — auto-renew/yearly/refund নেই (L370-371, L674) → churn আর support load বাড়বে।
5. **Snapshot drift** — workspace report-এর চেয়ে বড় (181 routes, 39 tables); client-কে পুরনো numbers দেখালে credibility risk।

### Hidden risks (Report সরাসরি না বললেও data থেকে বোঝা যায়)

- **Scope creep before demand:** workspace-এ shop/blog/AI/custom-domain জাতীয় module আছে, অথচ gate ছিল "paying user চাইলে তবে" (L676) আর paying user 0 — maintenance burden বাড়ছে, focus ছড়াচ্ছে।
- **Single point of failure:** এক process + disk-এ published sites; backup-এ DB+files দুটোই লাগে (L460-461), একটা ভুললে restore অসম্পূর্ণ।
- **Owner-as-single-operator:** super_admin একজন (unnamed), keys/domain/legal সব একজনের হাতে — bus-factor risk।
- **Version drift:** lock file নেই (L219), পরে install করলে behavior বদলাতে পারে।
- **Legal exposure:** drafts দিয়ে launch করলে terms/privacy/refund page দুর্বল থাকবে (L153, L671)।

### Realistic forecast

- **Private beta/demo:** ✅ Deadline meet হবে — আসলে ইতিমধ্যে ready (Report-এর দাবি L55-56, 116 tests L15)।
- **Public launch:** Calendar deadline Report-এ **নেই**, তাই "meet হবে" বলা যায় না। শর্তসাপেক্ষ forecast: owner চারটা input (keys, domain/VPS, SMTP, lawyer) দিলে + compose smoke + sandbox payment proof (~Step 3-5) সম্পন্ন হলে soft launch যৌক্তিক হবে (`FINAL_PROJECT_REPORT.md:692-694`)। একটাও আটকে থাকলে launch অনির্দিষ্টকালের জন্য demo-তেই আটকে থাকবে, কারণ critical path-এর সব blocker code-এর বাইরে (§5.2)।
- **Scale (Step 13):** Paying user ছাড়া forecast করা অসম্ভব/অনুচিত — Report নিজেই gate দিয়েছে (L707)।

> **Phase 6 recap:** Strength code-এ, concern business proof আর ops-এ। Forecast-এর চাবিকাঠি তারিখ না, owner-এর চারটা input + দুইটা proof (smoke test, sandbox payment)।

---

## 8. Recommendations and Action Plan — Phase 7

Effort গুলো analyst estimate (T-shirt size), Report-এর fact নয়। Owner-এর নাম Report-এ নেই, তাই role দিয়ে লেখা হয়েছে।

### P0 — Launch blockers (এগুলো ছাড়া public launch নয়)

| # | Action | Owner (role) | Effort (estimate) | Expected outcome | Evidence |
|---|---|---|---|---|---|
| 1 | Report snapshot refresh করুন — current HEAD/routes/tables/tests দিয়ে FINAL report আপডেট, client-কে পুরনো 121/26/116 quote করবেন না | Dev/PM (unnamed) | S | Numbers বিশ্বাসযোগ্য হয় | Spot-check §6.3; Report L14/L73-75 |
| 2 | Compose full-stack smoke test চালান (db+app+caddy, health, login, publish) | Operator | M | Prod deploy proof | L643-645 |
| 3 | Owner inputs একসাথে সংগ্রহ: SSLCommerz/Stripe keys (.env-তে, chat-এ নয়), domain+VPS+DNS, SMTP, company/legal info | Business owner | M (বাইরের নির্ভরতা) | Sandbox proof → soft launch-এর পথ খোলে | L59-62, L700-704 |
| 4 | Lawyer দিয়ে legal pages review + real company details বসান | Owner + lawyer | S–M | Compliance risk কমে | L153, L671 |
| 5 | Sandbox-এ আসল test payment → auto-upgrade + duplicate webhook proof | Owner + Dev | S | Online payment live-এর প্রমাণ | L668, L700 |

### P1 — Soft launch-এর আগে করা উচিত

| # | Action | Owner | Effort | Expected outcome |
|---|---|---|---|---|
| 6 | Support rota/hours + first customer type ঠিক করুন, ticket SLA owner ঠিক করুন | Owner | S | Soft launch-এ support chaos কমে (L706) |
| 7 | Restore drill আসলেই চালিয়ে দেখুন (DB+published_sites একসাথে) | Operator | S | Backup = আসল backup প্রমাণ (L460-461, L662) |
| 8 | Real subdomain (`<sub>.<domain>`) wildcard DNS/TLS দিয়ে proof করুন, না হলে path routing-কেই official করুন | Operator | M | Customer-কে ভুল promise থেকে বাঁচে (L672, L105) |
| 9 | Dependencies-এর lock file তৈরি করুন | Dev | S | Reproducible install (L219) |
| 10 | Appendix A route arithmetic (108 বনাম 121) আর Playwright skip ambiguity ঠিক করুন | Dev/PM | XS | Internal consistency বাড়ে |

### P2 — Paying user পাওয়ার পর

| # | Action | Owner | Effort | Expected outcome |
|---|---|---|---|---|
| 11 | Auto-renewal/yearly billing/refund policy নিয়ে সিদ্ধান্ত (এখন fresh 30d) | Owner | M–L | Churn কমে, renewal friction কমে (L370-371) |
| 12 | Custom domain routing (Step 13) শুধু paying user চাইলে | Dev | L | Plan promise আসলে fulfill (L673) |
| 13 | Workspace-এ থাকা shop/blog/AI-type module গুলোর status report-এ অন্তর্ভুক্ত করুন বা roadmap-এ ফেরত নিন — scope freeze | PM/Owner | S | Focus আর maintenance burden পরিষ্কার (L676, L707) |
| 14 | Paddle দরকার কিনা সিদ্ধান্ত (এখন stub 501) | Owner | XS decision | Dead config সরানো যায় (L365, L675) |

> **Phase 7 recap:** P0-এর ৫টা কাজ শেষ না হলে P1/P2 নিয়ে ভাবা premature — বিশেষ করে snapshot refresh আর compose smoke test দুটোই নিজেদের হাতে, owner-এর জন্য অপেক্ষা করতে হয় না।

---

## 9. Gaps and Clarifying Questions

### Gaps (Report-এ নেই / ambiguous)

1. **কোন report?** Message-এ report ছিল না; workspace-এর `FINAL_PROJECT_REPORT.md` ধরা হয়েছে — নিশ্চিত করুন এটাই উদ্দিষ্ট report।
2. **Author নেই** — কে report লিখেছে/approve করেছে Report-এ নেই (`FINAL_PROJECT_REPORT.md:828-831`)।
3. **Reporting period নেই** — একটা date (15 Dec 2026, L11), period (weekly/monthly) নেই।
4. **Team/stakeholder নাম নেই** — শুধু role; owner/operator/dev কে, team size কত, Report-এ এটা নেই।
5. **Deadline নেই** — কোনো calendar milestone date নেই; শুধু step/proof gate (L698-707)।
6. **Actual budget/spent নেই** — শুধু future cost estimate (L650-651, L702)।
7. **Formal risk register নেই** — risks §14/§20/§21-এ ছড়িয়ে আছে, probability/impact নেই।
8. **KPI targets নেই** — MRR/churn dashboard আছে (L660), কিন্তু target কত (10 paying users ছাড়া, L706) বলা নেই।
9. **Appendix A arithmetic gap** — groups যোগ 108, দাবি 121 (L751-763)।
10. **Restore drill করা হয়েছিল কিনা ambiguous** — documented (L662) বনাম proof-step (L705)।
11. **Playwright skip** — verified run-এ 2 e2e test skip হয়েছিল কিনা পরিষ্কার নেই (L15, L574)।
12. **Workspace drift** — বর্তমান HEAD/routes/tables/tests report snapshot-এর চেয়ে বড় (§6.3 spot-check); কোন snapshot client-কে দেখানো হবে?

### Questions to ask the project team

1. Report-এর author আর approver কে? Reporting period আর পরের report কবে?
2. Owner (super_admin) কে ব্যক্তিগতভাবে, আর keys/domain/VPS/SMTP-এর দায়িত্ব কার, কবে পাওয়া যাবে?
3. Public launch-এর আসল তারিখ আছে কি? না থাকলে Step 4 (payments) আর Step 5 (go live)-এর target date দিন।
4. Compose smoke test আর sandbox payment proof কবে চালানো হবে, কে করবে?
5. Restore drill কি আসলেই করা হয়েছে? Last successful restore কবে?
6. Appendix A-এর 108 বনাম 121 routes-এর gap কোনটা সঠিক?
7. Workspace-এ নতুন module গুলো (shop/blog/custom-domain/AI/api_keys জাতীয়) কি ইচ্ছাকৃত scope expansion, নাকি snapshot-এর পরে কাজ? Paying-user gate (L707) কি এখনো প্রযোজ্য?
8. Support team কারা, rota/hours কি, SLA target কি?
9. Yearly/auto-renewal/refund নিয়ে business সিদ্ধান্ত কি?
10. Legal pages-এর lawyer review-এর অবস্থা আর company-র আসল বিবরণ কবে বসবে (L617, L671)?

---

## 10. One-Page Cheat Sheet

| প্রশ্ন | উত্তর (এক লাইনে) |
|---|---|
| Product কি? | BD local business-এর জন্য Banglish-first website publisher SaaS — signup → publish → pay (`FINAL_PROJECT_REPORT.md:10`) |
| Status কি? | Private beta/demo-র জন্য ready; public launch owner-inputs-এর জন্য blocked (`FINAL_PROJECT_REPORT.md:55-62`) |
| Numbers (report অনুযায়ী) | v2.0.0, 121 routes, 26 tables, 116 tests, 200 files (`FINAL_PROJECT_REPORT.md:73-77`) |
| Numbers (বর্তমান workspace) | 181 routes, 39 tables, 153 test functions, HEAD `30daac4` — snapshot refresh দরকার (§6.3) |
| টাকা কোথায়? | Plans ৳0/499/1,499, $0/9/25; কিন্তু live data-তে 0 payments/invoices (`FINAL_PROJECT_REPORT.md:99-100`, L443-451) |
| সবচেয়ে শক্ত দিক | Atomic publish+rollback, idempotent webhook, rotating refresh+TOTP, currency matrix (`FINAL_PROJECT_REPORT.md:332-338`, L358-369, L495-510) |
| সবচেয়ে বড় ঝুঁকি | Compose untested (L643-645), subdomain real DNS untested (L672), legal draft (L671), manual renewal (L370-371) |
| Launch-এর চাবিকাঠি | Keys + domain/VPS + SMTP + lawyer — সব owner-এর হাতে, তারিখ নেই (L59-62) |
| Critical path | §5.2 mermaid: 4টা owner input + smoke test → soft launch (10 free → 3+ paid) |
| পরের ধাপ | P0: snapshot refresh, compose smoke, owner inputs, legal, sandbox proof (§8) |
| যে file quote করবেন না | `PROJECT_ANALYSIS_REPORT.md` — stale, 18 tests/10 tables (`FINAL_PROJECT_REPORT.md:18`) |
| এক কথায় forecast | Demo আজই চলে; public launch তারিখহীন, শর্তসাপেক্ষ — code শেষ, ops/business proof বাকি |

---

*Generated 15 December 2026 from read-only analysis of `FINAL_PROJECT_REPORT.md` plus workspace spot-check (git HEAD, `docs/ROUTES.md`, `backend/app/models.py`, `backend/tests/` counts)। কোনো source file modify করা হয়নি।*
