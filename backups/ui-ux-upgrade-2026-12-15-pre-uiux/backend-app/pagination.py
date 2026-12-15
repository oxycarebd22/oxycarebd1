"""Pagination envelope (Section 6) for list endpoints.

Legacy list endpoints return plain lists when no pagination params are
present (backwards compatible); passing `page`/`page_size` (or using the
Wave-3/5 endpoints that always paginate) returns
{"items": [...], "total": n, "page": p, "page_size": s}.
"""
from fastapi import Request


def wants_pagination(request: Request) -> bool:
    return "page" in request.query_params or "page_size" in request.query_params


def page_params(request: Request) -> tuple[int, int]:
    try:
        page = max(1, int(request.query_params.get("page", "1")))
    except ValueError:
        page = 1
    try:
        page_size = int(request.query_params.get("page_size", "20"))
    except ValueError:
        page_size = 20
    return page, max(1, min(100, page_size))


def paginate(items: list, page: int, page_size: int, total: int | None = None) -> dict:
    total = len(items) if total is None else total
    start = (page - 1) * page_size
    return {"items": items[start:start + page_size], "total": total, "page": page, "page_size": page_size}


def envelope_or_list(request: Request, items: list):
    if wants_pagination(request):
        page, page_size = page_params(request)
        return paginate(items, page, page_size)
    return items
