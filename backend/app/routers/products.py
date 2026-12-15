"""Shop-1: merchant product catalog for shop-template sites.

Owner CRUD under /api/sites/{site_id}/products; public active-only list for
published shop storefronts under /api/public/sites/{subdomain}/products.
Cart/checkout/orders are Shop-3 (see docs/global-research/OXYCARE_COMPETITIVE_GAP_ANALYSIS.md).
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import Product, Site, User, utcnow
from ..schemas import ProductIn, ProductUpdateIn
from ..services.products import (
    get_owned_product,
    product_out,
    require_shop_site,
    unique_slug,
    validate_product_fields,
)

router = APIRouter()


@router.post("/api/sites/{site_id}/products")
def create_product(site_id: int, body: ProductIn, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    site = require_shop_site(site_id, db, user)
    data = body.model_dump()
    validate_product_fields(db, user, data)
    slug = unique_slug(db, site.id, body.slug or body.name)
    p = Product(site_id=site.id, slug=slug, **{k: v for k, v in data.items() if k != "slug"})
    db.add(p)
    db.commit()
    db.refresh(p)
    return product_out(p)


@router.get("/api/sites/{site_id}/products")
def list_products(site_id: int, status: str | None = None, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    site = require_shop_site(site_id, db, user)
    q = db.query(Product).filter(Product.site_id == site.id)
    if status:
        q = q.filter(Product.status == status)
    rows = q.order_by(Product.sort_order, Product.id).all()
    return [product_out(p) for p in rows]


@router.get("/api/sites/{site_id}/products/{product_id}")
def get_product(site_id: int, product_id: int, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    return product_out(get_owned_product(site_id, product_id, db, user))


@router.put("/api/sites/{site_id}/products/{product_id}")
def update_product(site_id: int, product_id: int, body: ProductUpdateIn,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned_product(site_id, product_id, db, user)
    data = body.model_dump(exclude_unset=True)
    # compare_at check needs merged values, not just the patch
    merged = product_out(p)
    merged.update(data)
    validate_product_fields(db, user, merged)
    if "slug" in data and data["slug"]:
        data["slug"] = unique_slug(db, site_id, data["slug"], exclude_id=p.id)
    for k, v in data.items():
        setattr(p, k, v)
    p.updated_at = utcnow()
    db.commit()
    db.refresh(p)
    return product_out(p)


@router.delete("/api/sites/{site_id}/products/{product_id}")
def delete_product(site_id: int, product_id: int, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    """Soft-delete: archive (recoverable via PUT status=active)."""
    p = get_owned_product(site_id, product_id, db, user)
    p.status = "archived"
    p.updated_at = utcnow()
    db.commit()
    db.refresh(p)
    return product_out(p)


@router.get("/api/public/sites/{subdomain}/products")
def public_products(subdomain: str, db: Session = Depends(get_db)):
    site = db.query(Site).filter(Site.subdomain == subdomain).first()
    if (not site or site.template != "shop" or site.status != "published"
            or getattr(site, "deleted_at", None) is not None):
        raise HTTPException(404, "Shop not found")
    rows = (db.query(Product)
            .filter(Product.site_id == site.id, Product.status == "active")
            .order_by(Product.sort_order, Product.id).all())
    return [product_out(p) for p in rows]
