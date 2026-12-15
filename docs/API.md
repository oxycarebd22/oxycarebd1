# API reference

Generated from the live OpenAPI schema by `scripts/gen_api_docs.py`.
Conventions (error envelope, pagination, money, time): see `docs/API_CHANGELOG.md` and the Upgrade V2 prompt §6.
Authentication: `Authorization: Bearer <access token>`; refresh via the HttpOnly `oxy_rt` cookie.

## _styleguide

| Method | Path | Summary |
|---|---|---|
| GET | `/_styleguide` | Styleguide |

## about

| Method | Path | Summary |
|---|---|---|
| GET | `/about` |  Page Route |

## admin

| Method | Path | Summary |
|---|---|---|
| GET | `/api/admin/analytics/overview` | Admin Analytics Overview |
| GET | `/api/admin/announcements` | List Announcements |
| POST | `/api/admin/announcements` | Create Announcement |
| PUT | `/api/admin/announcements/{announcement_id}` | Update Announcement |
| GET | `/api/admin/audit` | Admin Audit |
| GET | `/api/admin/audit/export.csv` | Admin Audit Export |
| POST | `/api/admin/canned-replies` | Create Canned |
| DELETE | `/api/admin/canned-replies/{canned_id}` | Delete Canned |
| PUT | `/api/admin/canned-replies/{canned_id}` | Update Canned |
| GET | `/api/admin/contact-messages` | Admin Contact Messages |
| POST | `/api/admin/contact-messages/{message_id}/read` | Admin Contact Read |
| POST | `/api/admin/contact-messages/{message_id}/status` | Admin Contact Status |
| GET | `/api/admin/dashboard` | Admin Dashboard |
| POST | `/api/admin/employees` | Create Employee |
| GET | `/api/admin/exports/invoices.csv` | Export Invoices Csv |
| GET | `/api/admin/exports/users.csv` | Export Users Csv |
| GET | `/api/admin/payments` | Admin Payments |
| POST | `/api/admin/payments/{order_id}/reject` | Reject Order |
| POST | `/api/admin/payments/{order_id}/verify` | Verify Order |
| POST | `/api/admin/plans` | Create Plan |
| PUT | `/api/admin/plans/{plan_id}` | Update Plan |
| POST | `/api/admin/plans/{plan_id}/archive` | Archive Plan |
| GET | `/api/admin/reconciliation` | Reconciliation |
| POST | `/api/admin/reconciliation/note` | Reconciliation Note |
| GET | `/api/admin/sites` | Admin Sites |
| POST | `/api/admin/sites/{site_id}/suspend` | Suspend Site |
| POST | `/api/admin/sites/{site_id}/unsuspend` | Unsuspend Site |
| POST | `/api/admin/subscriptions/expire-check` | Expire Check |
| POST | `/api/admin/subscriptions/send-expiry-warnings` | Send Expiry Warnings Endpoint |
| GET | `/api/admin/system` | Admin System |
| POST | `/api/admin/system/test-email` | Admin Test Email |
| GET | `/api/admin/users` | Admin Users |
| GET | `/api/admin/users/{user_id}` | Admin User Detail |
| PATCH | `/api/admin/users/{user_id}` | Update User |
| POST | `/api/admin/users/{user_id}/force-password-reset` | Force Password Reset |
| GET | `/api/admin/users/{user_id}/sessions` | Admin User Sessions |
| DELETE | `/api/admin/users/{user_id}/sessions/{session_id}` | Admin Revoke Session |

## announcements

| Method | Path | Summary |
|---|---|---|
| GET | `/api/announcements/active` | Active Announcements |

## app

| Method | Path | Summary |
|---|---|---|
| GET | `/app` | App Page |

## auth

| Method | Path | Summary |
|---|---|---|
| POST | `/api/auth/2fa/disable` | Totp Disable |
| POST | `/api/auth/2fa/enroll` | Totp Enroll |
| POST | `/api/auth/2fa/verify` | Totp Verify |
| POST | `/api/auth/change-password` | Change Password |
| POST | `/api/auth/forgot-password` | Forgot Password |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/logout` | Logout |
| POST | `/api/auth/logout-all` | Logout All |
| GET | `/api/auth/me` | Me |
| POST | `/api/auth/mfa` | Mfa Verify |
| POST | `/api/auth/refresh` | Refresh |
| POST | `/api/auth/register` | Register |
| POST | `/api/auth/resend-verification` | Resend Verification |
| POST | `/api/auth/reset-password` | Reset Password |
| GET | `/api/auth/sessions` | List Sessions |
| DELETE | `/api/auth/sessions/{session_id}` | Delete Session |
| POST | `/api/auth/verify-email` | Verify Email |

## canned-replies

| Method | Path | Summary |
|---|---|---|
| GET | `/api/canned-replies` | List Canned |

## contact

| Method | Path | Summary |
|---|---|---|
| POST | `/api/contact` | Public Contact |
| GET | `/contact` |  Page Route |

## cookies

| Method | Path | Summary |
|---|---|---|
| GET | `/cookies` |  Page Route |

## debug

| Method | Path | Summary |
|---|---|---|
| GET | `/api/debug/connections` | Debug Connections |

## dev

| Method | Path | Summary |
|---|---|---|
| GET | `/api/dev/outbox` | Dev Outbox |

## employee

| Method | Path | Summary |
|---|---|---|
| GET | `/api/employee/dashboard` | Employee Dashboard |
| GET | `/api/employee/users` | Employee Users |

## health

| Method | Path | Summary |
|---|---|---|
| GET | `/api/health` | Health |

## invoices

| Method | Path | Summary |
|---|---|---|
| GET | `/api/invoices` | List Invoices |
| GET | `/api/invoices/{invoice_id}` | Get Invoice |

## landing

| Method | Path | Summary |
|---|---|---|
| GET | `/landing` | Landing Page Alias |

## me

| Method | Path | Summary |
|---|---|---|
| GET | `/api/me/activity` | My Activity |
| GET | `/api/me/export` | Export My Data |
| PUT | `/api/me/preferences` | Update Preferences |
| GET | `/api/me/usage` | My Usage |

## media

| Method | Path | Summary |
|---|---|---|
| GET | `/api/media` | List Media |
| POST | `/api/media` | Upload Media |
| DELETE | `/api/media/{media_id}` | Delete Media |
| PUT | `/api/media/{media_id}` | Update Media |
| GET | `/media/{public_id}` | Serve Media |

## notifications

| Method | Path | Summary |
|---|---|---|
| GET | `/api/notifications` | List Notifications |
| POST | `/api/notifications/read-all` | Read All |
| GET | `/api/notifications/unread-count` | Unread Count |
| POST | `/api/notifications/{notification_id}/read` | Read One |

## payments

| Method | Path | Summary |
|---|---|---|
| POST | `/api/payments/checkout` | Create Checkout |
| GET | `/api/payments/invoices` | List Invoices |
| GET | `/api/payments/invoices/{invoice_id}` | Get Invoice |
| POST | `/api/payments/manual-orders` | Create Order |
| GET | `/api/payments/manual-orders/{order_id}` | Get Order |
| POST | `/api/payments/webhook/sslcommerz` | Sslcommerz Webhook |
| POST | `/api/payments/webhook/stripe` | Stripe Webhook |

## plans

| Method | Path | Summary |
|---|---|---|
| GET | `/api/plans` | List Plans |

## privacy

| Method | Path | Summary |
|---|---|---|
| GET | `/privacy` |  Page Route |

## refund

| Method | Path | Summary |
|---|---|---|
| GET | `/refund` |  Page Route |

## robots.txt

| Method | Path | Summary |
|---|---|---|
| GET | `/robots.txt` | Robots Txt |

## root

| Method | Path | Summary |
|---|---|---|
| GET | `/` | Landing Page |

## site

| Method | Path | Summary |
|---|---|---|
| GET | `/site/{subdomain}` | Serve Site |
| GET | `/site/{subdomain}/` | Serve Site |

## sitemap.xml

| Method | Path | Summary |
|---|---|---|
| GET | `/sitemap.xml` | Sitemap Xml |

## sites

| Method | Path | Summary |
|---|---|---|
| GET | `/api/sites` | My Sites |
| POST | `/api/sites` | Create Site |
| DELETE | `/api/sites/{site_id}` | Delete Site |
| PUT | `/api/sites/{site_id}` | Update Site |
| PUT | `/api/sites/{site_id}/draft` | Put Draft |
| POST | `/api/sites/{site_id}/preview` | Preview Site |
| GET | `/api/sites/{site_id}/preview/{token}` | Preview Frame |
| POST | `/api/sites/{site_id}/publish` | Publish Site |
| POST | `/api/sites/{site_id}/restore` | Restore Site |
| POST | `/api/sites/{site_id}/rollback/{version}` | Rollback Site |
| GET | `/api/sites/{site_id}/stats` | Site Stats |
| POST | `/api/sites/{site_id}/unpublish` | Unpublish Site |
| GET | `/api/sites/{site_id}/versions` | List Versions |

## templates

| Method | Path | Summary |
|---|---|---|
| GET | `/templates/{template}/preview` | Template Preview |

## terms

| Method | Path | Summary |
|---|---|---|
| GET | `/terms` |  Page Route |

## tickets

| Method | Path | Summary |
|---|---|---|
| GET | `/api/tickets` | List Tickets |
| POST | `/api/tickets` | Create Ticket |
| POST | `/api/tickets/{ticket_id}/assign` | Assign Ticket |
| POST | `/api/tickets/{ticket_id}/close` | Close Ticket |
| POST | `/api/tickets/{ticket_id}/reopen` | Reopen Ticket |
| GET | `/api/tickets/{ticket_id}/replies` | List Replies |
| POST | `/api/tickets/{ticket_id}/replies` | Add Reply |
| POST | `/api/tickets/{ticket_id}/resolve` | Resolve Ticket |
