"""Shop-1 product catalog helpers: slugs, validation, presenter."""
import re

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import Collection, Media, Product, ProductCollection, ProductVariant, Site, User

PRODUCT_STATUSES = {"draft", "active", "archived"}


def require_shop_site(site_id: int, db: Session, user: User) -> Site:
    """Accessible shop site; M7: shop management needs editor+ on the site."""
    from .members import get_accessible_site, require_site_role

    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, "editor")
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


def product_out(p: Product, db: Session | None = None) -> dict:
    variants = []
    collection_ids: list[int] = []
    price_from = p.price_bdt
    if db is not None:
        variants = [variant_out(v) for v in load_variants(db, p.id)]
        if variants:
            price_from = min(v["price_bdt"] if v["price_bdt"] is not None else p.price_bdt
                             for v in variants)
        collection_ids = [pc.collection_id for pc in
                          db.query(ProductCollection).filter(ProductCollection.product_id == p.id).all()]
    return {
        "id": p.id,
        "site_id": p.site_id,
        "name": p.name,
        "slug": p.slug,
        "description": p.description or "",
        "price_bdt": p.price_bdt,
        "price_from_bdt": price_from,
        "compare_at_bdt": p.compare_at_bdt,
        "stock_qty": p.stock_qty,
        "in_stock": _in_stock(p, variants),
        "status": p.status,
        "image_media_id": p.image_media_id,
        "sort_order": p.sort_order,
        "variants": variants,
        "collection_ids": collection_ids,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def _in_stock(p: Product, variants: list[dict]) -> bool:
    if variants:
        return any(v["stock_qty"] is None or v["stock_qty"] > 0 for v in variants)
    return p.stock_qty is None or p.stock_qty > 0


def load_variants(db: Session, product_id: int) -> list[ProductVariant]:
    return (db.query(ProductVariant).filter(ProductVariant.product_id == product_id)
            .order_by(ProductVariant.sort_order, ProductVariant.id).all())


def variant_out(v: ProductVariant) -> dict:
    return {
        "id": v.id, "product_id": v.product_id, "name": v.name, "sku": v.sku or "",
        "price_bdt": v.price_bdt, "stock_qty": v.stock_qty,
        "in_stock": v.stock_qty is None or v.stock_qty > 0,
        "sort_order": v.sort_order,
        "created_at": v.created_at.isoformat() if v.created_at else None,
    }


def effective_price(p: Product, v: ProductVariant | None) -> int:
    if v is not None and v.price_bdt is not None:
        return v.price_bdt
    return p.price_bdt


def get_owned_variant(site_id: int, product_id: int, variant_id: int,
                      db: Session, user: User) -> ProductVariant:
    get_owned_product(site_id, product_id, db, user)
    v = db.get(ProductVariant, variant_id)
    if not v or v.product_id != product_id:
        raise HTTPException(404, "Variant not found")
    return v


def get_owned_collection(site_id: int, collection_id: int, db: Session, user: User) -> Collection:
    require_shop_site(site_id, db, user)
    c = db.get(Collection, collection_id)
    if not c or c.site_id != site_id:
        raise HTTPException(404, "Collection not found")
    return c


def collection_out(c: Collection, db: Session | None = None) -> dict:
    out = {"id": c.id, "site_id": c.site_id, "name": c.name, "slug": c.slug,
           "description": c.description or "", "sort_order": c.sort_order,
           "created_at": c.created_at.isoformat() if c.created_at else None,
           "product_ids": []}
    if db is not None:
        out["product_ids"] = [pc.product_id for pc in
                              db.query(ProductCollection).filter(ProductCollection.collection_id == c.id).all()]
    return out


def unique_collection_slug(db: Session, site_id: int, wanted: str, exclude_id: int | None = None) -> str:
    base = product_slug(wanted)
    slug, n = base, 2
    while True:
        q = db.query(Collection).filter(Collection.site_id == site_id, Collection.slug == slug)
        if exclude_id is not None:
            q = q.filter(Collection.id != exclude_id)
        if q.first() is None:
            return slug
        slug = f"{base[:190]}-{n}"
        n += 1
