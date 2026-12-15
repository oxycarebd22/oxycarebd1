"""Shop-1 product catalog helpers: slugs, validation, presenter."""
import re

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import Media, Product, Site, User
from .publish import get_owned_site

PRODUCT_STATUSES = {"draft", "active", "archived"}


def require_shop_site(site_id: int, db: Session, user: User) -> Site:
    """Owned, non-deleted site that uses the shop template."""
    site = get_owned_site(site_id, db, user)
    if site.template != "shop":
        raise HTTPException(422, "Products require a shop template site")
    return site


def product_slug(raw: str) -> str:
    s = re.sub(r"[^a-z0-9-]", "-", (raw or "").lower()).strip("-")
    s = re.sub(r"-+", "-", s)[:200].strip("-")
    return s or "product"


def unique_slug(db: Session, site_id: int, wanted: str, exclude_id: int | None = None) -> str:
    base = product_slug(wanted)
    slug, n = base, 2
    while True:
        q = db.query(Product).filter(Product.site_id == site_id, Product.slug == slug)
        if exclude_id is not None:
            q = q.filter(Product.id != exclude_id)
        if q.first() is None:
            return slug
        slug = f"{base[:190]}-{n}"
        n += 1


def validate_product_fields(db: Session, user: User, data: dict) -> None:
    status = data.get("status")
    if status is not None and status not in PRODUCT_STATUSES:
        raise HTTPException(422, f"status must be one of {sorted(PRODUCT_STATUSES)}")
    if data.get("compare_at_bdt") is not None and data.get("price_bdt") is not None:
        if data["compare_at_bdt"] < data["price_bdt"]:
            raise HTTPException(422, "compare_at_bdt must be >= price_bdt")
    media_id = data.get("image_media_id")
    if media_id:
        m = db.get(Media, media_id)
        if not m or (user.role == "user" and m.owner_id != user.id):
            raise HTTPException(404, "Product image not found")


def get_owned_product(site_id: int, product_id: int, db: Session, user: User) -> Product:
    require_shop_site(site_id, db, user)
    p = db.get(Product, product_id)
    if not p or p.site_id != site_id:
        raise HTTPException(404, "Product not found")
    return p


def product_out(p: Product) -> dict:
    return {
        "id": p.id,
        "site_id": p.site_id,
        "name": p.name,
        "slug": p.slug,
        "description": p.description or "",
        "price_bdt": p.price_bdt,
        "compare_at_bdt": p.compare_at_bdt,
        "stock_qty": p.stock_qty,
        "in_stock": p.stock_qty is None or p.stock_qty > 0,
        "status": p.status,
        "image_media_id": p.image_media_id,
        "sort_order": p.sort_order,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }
