# API changelog

## Wave 1 (foundation, backwards compatible)
- Error responses gain additive `code`, `params`, `request_id` fields alongside
  the legacy `detail` (Section 6). Panel translates by `code` when present.
- Internal refactor (routers/services/app factory, Alembic) — no route,
  request, or response-shape changes in Wave 1.
- Pagination envelope helper added (`app/pagination.py`); legacy list
  endpoints keep returning plain lists unless `page`/`page_size` is passed,
  at which point they return the envelope. New Wave-3/5 endpoints always
  return the envelope; each such endpoint is listed here when added.
