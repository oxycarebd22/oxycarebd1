"""Error envelope (Section 6): {detail, code, params, request_id}.

`code` is snake_case; clients translate by code first (see errors.* i18n).
Legacy `detail` text is preserved verbatim for backwards compatibility.
"""
import re
import uuid

from fastapi import HTTPException as FastAPIHTTPException

_STATUS_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    413: "payload_too_large",
    422: "validation_error",
    429: "rate_limited",
    501: "not_implemented",
    502: "bad_gateway",
    503: "not_configured",
    500: "internal_error",
}

# detail-substring -> code (first match wins; specific before generic)
_DETAIL_CODES = [
    ("Email already registered", "email_taken"),
    ("Invalid email or password", "invalid_credentials"),
    ("Login required", "unauthorized"),
    ("not found or suspended", "unauthorized"),
    ("Invalid or expired token", "invalid_token"),
    ("Site suspended", "site_suspended"),
    ("Subdomain already taken", "subdomain_taken"),
    ("Unknown template", "unknown_template"),
    ("source_lang must be", "invalid_source_lang"),
    ("color must be", "invalid_color"),
    ("Hero image not found", "hero_image_not_found"),
    ("Media not found", "media_not_found"),
    ("Media file missing", "media_file_missing"),
    ("Only images allowed", "unsupported_media_type"),
    ("File too large", "file_too_large"),
    ("Empty file", "empty_file"),
    ("Plan not found", "plan_not_found"),
    ("Plan not available", "plan_not_available"),
    ("Free plan does not require payment", "free_plan_no_payment"),
    ("Already subscribed", "already_subscribed"),
    ("Unknown gateway", "unknown_gateway"),
    ("only supports", "gateway_currency_mismatch"),
    ("not configured", "gateway_not_configured"),
    ("Only super_admin can change roles", "role_change_forbidden"),
    ("Unknown role", "unknown_role"),
    ("status must be", "invalid_status"),
    ("Too many messages", "rate_limited"),
    ("not implemented", "not_implemented"),
]


def code_for(detail: str, status_code: int) -> str:
    text = str(detail or "")
    for needle, code in _DETAIL_CODES:
        if needle in text:
            return code
    if status_code == 404:
        return "not_found"
    if status_code == 422:
        return "validation_error"
    base = _STATUS_CODES.get(int(status_code), "internal_error") if str(status_code).isdigit() else "internal_error"
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:48]
    return base if status_code in _STATUS_CODES else (slug or base)


class ApiError(FastAPIHTTPException):
    def __init__(self, status_code: int, detail: str, code: str | None = None, params: dict | None = None):
        super().__init__(status_code=status_code, detail=detail)
        self.code = code or code_for(detail, status_code)
        self.params = params or {}


def envelope(detail, status_code: int, request_id: str | None = None, code: str | None = None, params=None) -> dict:
    return {
        "detail": str(detail),
        "code": code or code_for(str(detail), int(status_code)),
        "params": params or {},
        "request_id": request_id or uuid.uuid4().hex,
    }
