# Error codes

Every error response is `{detail, code, params, request_id}` (HTTP status
unchanged). Clients translate by `code` first (`errors.*` i18n keys), then
fall back to the English `detail`. Source of truth: `backend/app/errors.py`
(`_DETAIL_CODES` + `_STATUS_CODES`); Wave 2 adds security codes there too.

| Code | HTTP | Meaning |
|---|---|---|
| `bad_request` | 400 | Generic bad request (gateway/currency detail below) |
| `gateway_currency_mismatch` | 400 | Gateway does not support the requested currency |
| `unknown_gateway` | 400 | Gateway not in {sslcommerz, stripe, paddle} |
| `free_plan_no_payment` | 400 | Free plan needs no checkout |
| `plan_not_available` | 400 | Plan has no price in the requested currency |
| `unauthorized` | 401 | Login required / user suspended |
| `invalid_credentials` | 401 | Wrong email/password (generic, no enumeration) |
| `invalid_token` | 401 | JWT invalid/expired |
| `forbidden` | 403 | Role lacks permission |
| `role_change_forbidden` | 403 | Only super_admin may change roles |
| `site_suspended` | 403 | Site suspended by admin cannot publish |
| `not_found` | 404 | Resource (or route) not found |
| `plan_not_found` / `media_not_found` / `media_file_missing` / `hero_image_not_found` | 404 | Specific missing resources |
| `conflict` | 409 | Generic conflict |
| `email_taken` | 409 | Email already registered |
| `subdomain_taken` | 409 | Subdomain already taken |
| `already_subscribed` | 409 | Active subscription to this plan exists |
| `payload_too_large` / `file_too_large` | 413 | Body/file exceeds limit |
| `validation_error` | 422 | Validation failed |
| `invalid_source_lang` / `invalid_color` / `invalid_status` / `unknown_role` / `unknown_template` / `unsupported_media_type` / `empty_file` | 422 | Field-level validation |
| `rate_limited` | 429 | Too many requests |
| `internal_error` | 500 | Unhandled error (generic detail + request_id) |
| `not_implemented` | 501 | e.g. Paddle checkout stub |
| `bad_gateway` | 502 | Upstream payment gateway failed |
| `gateway_not_configured` | 503 | Gateway keys not configured |
| `not_configured` | 503 | Stripe webhook secret not configured |
