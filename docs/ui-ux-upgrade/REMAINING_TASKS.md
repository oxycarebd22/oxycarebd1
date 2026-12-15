# OxyCare BD — Remaining Tasks (honest backlog)

> Everything below needs design/schema work or input that does not exist yet. Nothing here is
> claimed as working in the UI. Ordered by value/effort.

## 1. Owner-editable template sections (highest value)

Today `Site` stores only `template/title/hero_text/color/hero_image_id/source_lang` +
translations; templates render bilingual **starter** cards for services/skills/features.
To make sections owner-editable without breaking draft/publish (D8):

- Add `sections` JSON column to `sites` (Alembic 0004) holding per-template structured content
  (e.g. business services `[{title_en,title_bn,body_en,body_bn}]`, portfolio projects/skills,
  shop featured items, landing features), localized like `translations`.
- Extend `SiteIn/SiteUpdateIn`, `_live_dict`/`_apply_values`/`_sync_draft_to_live`, preview and
  publish paths, version snapshots — with size/shape validation and the existing escape-everything
  renderer rules.
- Editor UI: repeatable item editors per template (add/remove/reorder), mirroring the media
  hardening pattern. Tests: template markers, draft-vs-live, rollback with sections, plan limits.

## 2. Real shop commerce (only if productised)

Product/category/order models + storage of customer orders, admin order views, and a payment
decision (platform SSLCommerz/Stripe are for **plan subscriptions**, not per-shop checkout —
reusing them needs a merchant-of-record design). Until then the shop template must stay
presentation-only (current state). Do not add fake cart/checkout buttons.

## 3. More templates per category

Exactly 1 template/category exists today (shown honestly in UI). Adding variants = new keys in
`TEMPLATES` (`schemas.py`, `render.py` dispatch, `routers/public.py` preview list, editor
galleries, `test_templates` distinctness). Each new template needs its own layout/CSS identity —
avoid colour-swap clones.

## 4. Custom domains

`Plan.custom_domain` field exists but routing does not. Needs DNS/TLS automation design (Caddy
on-demand TLS is the natural fit with the current stack), verification flow, and only then can
the landing FAQ answer change from "planned" to live.

## 5. Yearly billing

Monthly only today (stated in pricing copy). Needs plan/price model change (`billing_period`),
checkout proration rules, invoice semantics.

## 6. Pre-launch checklist (unchanged from FINAL_PROJECT_REPORT)

Verify email transport live (dev outbox → real SMTP), run under PostgreSQL once, legal review
of Terms/Privacy/Refund/Cookies drafts, then commit this branch. The running dev server on
port 8000 predates this upgrade — restart it (or use START_HERE) to see the new UI; nothing was
deployed or pushed.
