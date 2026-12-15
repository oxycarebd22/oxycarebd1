"""Discount codes: validation + resolution against a subtotal."""
import re
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import DiscountCode, Site, utcnow

KINDS = {"percent", "fixed"}
_CODE_RE = re.compile(r"^[A-Z0-9-]{3,40}$")


def normalize_code(raw: str) -> str:
    code = (raw or "").strip().upper()
    if not _CODE_RE.match(code):
        raise HTTPException(422, "Discount code must be 3-40 letters, digits or dashes")
    return code


def validate_discount_fields(data: dict) -> None:
    kind = data.get("kind")
    if kind is not None and kind not in KINDS:
        raise HTTPException(422, "kind must be percent or fixed")
    value = data.get("value")
    if value is not None:
        if kind == "percent" and not (1 <= value <= 100):
            raise HTTPException(422, "Percent discount value must be 1-100")
        if kind == "fixed" and value < 1:
            raise HTTPException(422, "Fixed discount value must be at least 1")


def parse_expiry(raw: str | None):
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(422, "expires_at must be an ISO datetime")
    return dt


def compute_discount(dc: DiscountCode, subtotal: int) -> int:
    if subtotal <= 0:
        return 0
    if dc.kind == "percent":
        return min(subtotal, subtotal * dc.value // 100)
    return min(subtotal, dc.value)


def resolve_discount(db: Session, site: Site, raw_code: str, subtotal: int) -> tuple[DiscountCode, int]:
    code = normalize_code(raw_code)
    dc = (db.query(DiscountCode)
          .filter(DiscountCode.site_id == site.id, DiscountCode.code == code).first())
    if not dc or not dc.is_active:
        raise HTTPException(422, "Invalid discount code")
    if dc.expires_at is not None:
        exp = dc.expires_at if dc.expires_at.tzinfo else dc.expires_at.replace(tzinfo=None)
        if utcnow().replace(tzinfo=None) > exp:
            raise HTTPException(422, "This discount code has expired")
    if dc.max_uses is not None and dc.used_count >= dc.max_uses:
        raise HTTPException(422, "This discount code is no longer available")
    if dc.min_subtotal_bdt is not None and subtotal < dc.min_subtotal_bdt:
        raise HTTPException(422, f"Add ৳{dc.min_subtotal_bdt - subtotal:,} more to use this code")
    return dc, compute_discount(dc, subtotal)


def discount_out(dc: DiscountCode) -> dict:
    return {
        "id": dc.id, "site_id": dc.site_id, "code": dc.code, "kind": dc.kind,
        "value": dc.value, "min_subtotal_bdt": dc.min_subtotal_bdt,
        "max_uses": dc.max_uses, "used_count": dc.used_count,
        "expires_at": dc.expires_at.isoformat() if dc.expires_at else None,
        "is_active": bool(dc.is_active),
        "created_at": dc.created_at.isoformat() if dc.created_at else None,
    }
