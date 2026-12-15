"""Discount codes API (owner team) + public resolve for storefronts."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import DiscountCode, Site, User
from ..schemas import DiscountIn, DiscountUpdateIn
from ..services.blog import get_site
from ..services.discounts import (
    discount_out,
    normalize_code,
    parse_expiry,
    resolve_discount,
    validate_discount_fields,
)

router = APIRouter()


def _get_discount(site_id: int, discount_id: int, db: Session, user: User) -> DiscountCode:
    get_site(site_id, db, user, "editor")
    dc = db.get(DiscountCode, discount_id)
    if not dc or dc.site_id != site_id:
        raise HTTPException(404, "Discount code not found")
    return dc


@router.post("/api/sites/{site_id}/discounts")
def create_discount(site_id: int, body: DiscountIn, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    site = get_site(site_id, db, user, "editor")
    data = body.model_dump()
    validate_discount_fields(data)
    code = normalize_code(data["code"])
    dup = db.query(DiscountCode).filter(
        DiscountCode.site_id == site.id, DiscountCode.code == code).first()
    if dup:
        raise HTTPException(409, "This code already exists on this site")
    dc = DiscountCode(site_id=site.id, code=code, kind=data["kind"], value=data["value"],
                      min_subtotal_bdt=data["min_subtotal_bdt"], max_uses=data["max_uses"],
                      expires_at=parse_expiry(data["expires_at"]), is_active=bool(data["is_active"]))
    db.add(dc); db.commit(); db.refresh(dc)
    return discount_out(dc)


@router.get("/api/sites/{site_id}/discounts")
def list_discounts(site_id: int, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    site = get_site(site_id, db, user, "viewer")
    rows = (db.query(DiscountCode).filter(DiscountCode.site_id == site.id)
            .order_by(DiscountCode.id.desc()).all())
    return [discount_out(d) for d in rows]


@router.put("/api/sites/{site_id}/discounts/{discount_id}")
def update_discount(site_id: int, discount_id: int, body: DiscountUpdateIn,
                    db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    dc = _get_discount(site_id, discount_id, db, user)
    data = body.model_dump(exclude_unset=True)
    validate_discount_fields({**discount_out(dc), **data})
    if data.get("code"):
        code = normalize_code(data["code"])
        dup = db.query(DiscountCode).filter(
            DiscountCode.site_id == site_id, DiscountCode.code == code,
            DiscountCode.id != dc.id).first()
        if dup:
            raise HTTPException(409, "This code already exists on this site")
        data["code"] = code
    if "expires_at" in data:
        data["expires_at"] = parse_expiry(data["expires_at"])
    for k, v in data.items():
        setattr(dc, k, v)
    db.commit(); db.refresh(dc)
    return discount_out(dc)


@router.delete("/api/sites/{site_id}/discounts/{discount_id}")
def delete_discount(site_id: int, discount_id: int, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    dc = _get_discount(site_id, discount_id, db, user)
    db.delete(dc); db.commit()
    return {"deleted": True, "id": discount_id}


@router.get("/api/public/sites/{subdomain}/discounts/{code}")
def resolve_public_discount(subdomain: str, code: str, subtotal_bdt: int = 0,
                            db: Session = Depends(get_db)):
    site = db.query(Site).filter(Site.subdomain == subdomain).first()
    if (not site or site.template != "shop" or site.status != "published"
            or getattr(site, "deleted_at", None) is not None):
        raise HTTPException(404, "Shop not found")
    dc, amount = resolve_discount(db, site, code, max(0, subtotal_bdt))
    return {"code": dc.code, "discount_bdt": amount, "kind": dc.kind, "value": dc.value}
