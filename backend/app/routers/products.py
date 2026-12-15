"""Shop-1: merchant product catalog for shop-template sites.

Owner CRUD under /api/sites/{site_id}/products; public active-only list for
published shop storefronts under /api/public/sites/{subdomain}/products.
Cart/checkout/orders are Shop-3 (see docs/global-research/OXYCARE_COMPETITIVE_GAP_ANALYSIS.md).
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_current_user_flex, get_db, require_api_scope
from ..models import Collection, Product, ProductCollection, ProductVariant, Site, User, utcnow
from ..schemas import (
    AssignProductIn,
    CollectionIn,
    CollectionUpdateIn,
    ProductIn,
    ProductUpdateIn,
    VariantIn,
    VariantUpdateIn,
)
from ..services.products import (
    collection_out,
    get_owned_collection,
    get_owned_product,
    get_owned_variant,
    load_variants,
    product_out,
    require_shop_site,
    unique_collection_slug,
    unique_slug,
    validate_product_fields,
    variant_out,
)

router = APIRouter()


@router.post("/api/sites/{site_id}/products")
def create_product(site_id: int, request: Request, body: ProductIn, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user_flex)):
    require_api_scope(request, "write")
    site = require_shop_site(site_id, db, user)
    data = body.model_dump()
    validate_product_fields(db, user, data)
    slug = unique_slug(db, site.id, body.slug or body.name)
    p = Product(site_id=site.id, slug=slug, **{k: v for k, v in data.items() if k != "slug"})
    db.add(p)
    db.commit()
    db.refresh(p)
    from ..services.webhooks import emit

    emit(db, site.owner_id, "product.created", product_out(p, db))
    return product_out(p, db)


@router.get("/api/sites/{site_id}/products")
def list_products(site_id: int, request: Request, status: str | None = None, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user_flex)):
    require_api_scope(request, "read")
    site = require_shop_site(site_id, db, user)
    q = db.query(Product).filter(Product.site_id == site.id)
    if status:
        q = q.filter(Product.status == status)
    rows = q.order_by(Product.sort_order, Product.id).all()
    return [product_out(p, db) for p in rows]


@router.get("/api/sites/{site_id}/products/{product_id}")
def get_product(site_id: int, product_id: int, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    return product_out(get_owned_product(site_id, product_id, db, user), db)


@router.put("/api/sites/{site_id}/products/{product_id}")
def update_product(site_id: int, product_id: int, request: Request, body: ProductUpdateIn,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user_flex)):
    require_api_scope(request, "write")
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
    from ..services.webhooks import emit

    _site = db.get(Site, site_id)
    emit(db, _site.owner_id if _site else user.id, "product.updated", product_out(p, db))
    return product_out(p, db)


@router.delete("/api/sites/{site_id}/products/{product_id}")
def delete_product(site_id: int, product_id: int, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user_flex)):
    """Soft-delete: archive (recoverable via PUT status=active)."""
    require_api_scope(request, "write")
    p = get_owned_product(site_id, product_id, db, user)
    p.status = "archived"
    p.updated_at = utcnow()
    db.commit()
    db.refresh(p)
    from ..services.webhooks import emit

    _site = db.get(Site, site_id)
    emit(db, _site.owner_id if _site else user.id, "product.archived", product_out(p, db))
    return product_out(p, db)


@router.get("/api/public/sites/{subdomain}/products")
def public_products(subdomain: str, db: Session = Depends(get_db)):
    site = db.query(Site).filter(Site.subdomain == subdomain).first()
    if (not site or site.template != "shop" or site.status != "published"
            or getattr(site, "deleted_at", None) is not None):
        raise HTTPException(404, "Shop not found")
    rows = (db.query(Product)
            .filter(Product.site_id == site.id, Product.status == "active")
            .order_by(Product.sort_order, Product.id).all())
    return [product_out(p, db) for p in rows]


# --- Shop-2: variants ---
@router.post("/api/sites/{site_id}/products/{product_id}/variants")
def create_variant(site_id: int, product_id: int, body: VariantIn, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    get_owned_product(site_id, product_id, db, user)
    dup = db.query(ProductVariant).filter(
        ProductVariant.product_id == product_id, ProductVariant.name == body.name).first()
    if dup:
        raise HTTPException(409, "Variant name already exists for this product")
    v = ProductVariant(product_id=product_id, **body.model_dump())
    db.add(v); db.commit(); db.refresh(v)
    return variant_out(v)


@router.get("/api/sites/{site_id}/products/{product_id}/variants")
def list_variants(site_id: int, product_id: int, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    get_owned_product(site_id, product_id, db, user)
    return [variant_out(v) for v in load_variants(db, product_id)]


@router.put("/api/sites/{site_id}/products/{product_id}/variants/{variant_id}")
def update_variant(site_id: int, product_id: int, variant_id: int, body: VariantUpdateIn,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    v = get_owned_variant(site_id, product_id, variant_id, db, user)
    data = body.model_dump(exclude_unset=True)
    if data.get("name") and data["name"] != v.name:
        dup = db.query(ProductVariant).filter(
            ProductVariant.product_id == product_id, ProductVariant.name == data["name"]).first()
        if dup:
            raise HTTPException(409, "Variant name already exists for this product")
    for k, val in data.items():
        setattr(v, k, val)
    db.commit(); db.refresh(v)
    return variant_out(v)


@router.delete("/api/sites/{site_id}/products/{product_id}/variants/{variant_id}")
def delete_variant(site_id: int, product_id: int, variant_id: int,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    v = get_owned_variant(site_id, product_id, variant_id, db, user)
    db.delete(v); db.commit()
    return {"deleted": True, "id": variant_id}


# --- Shop-2: collections ---
@router.post("/api/sites/{site_id}/collections")
def create_collection(site_id: int, body: CollectionIn, db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    site = require_shop_site(site_id, db, user)
    slug = unique_collection_slug(db, site.id, body.slug or body.name)
    c = Collection(site_id=site.id, slug=slug,
                   **{k: v for k, v in body.model_dump().items() if k != "slug"})
    db.add(c); db.commit(); db.refresh(c)
    return collection_out(c, db)


@router.get("/api/sites/{site_id}/collections")
def list_collections(site_id: int, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    site = require_shop_site(site_id, db, user)
    rows = (db.query(Collection).filter(Collection.site_id == site.id)
            .order_by(Collection.sort_order, Collection.id).all())
    return [collection_out(c, db) for c in rows]


@router.put("/api/sites/{site_id}/collections/{collection_id}")
def update_collection(site_id: int, collection_id: int, body: CollectionUpdateIn,
                      db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = get_owned_collection(site_id, collection_id, db, user)
    data = body.model_dump(exclude_unset=True)
    if data.get("slug"):
        data["slug"] = unique_collection_slug(db, site_id, data["slug"], exclude_id=c.id)
    for k, val in data.items():
        setattr(c, k, val)
    db.commit(); db.refresh(c)
    return collection_out(c, db)


@router.delete("/api/sites/{site_id}/collections/{collection_id}")
def delete_collection(site_id: int, collection_id: int, db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    c = get_owned_collection(site_id, collection_id, db, user)
    db.query(ProductCollection).filter(ProductCollection.collection_id == c.id).delete()
    db.delete(c); db.commit()
    return {"deleted": True, "id": collection_id}


@router.post("/api/sites/{site_id}/collections/{collection_id}/products")
def assign_product(site_id: int, collection_id: int, body: AssignProductIn,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_owned_collection(site_id, collection_id, db, user)
    get_owned_product(site_id, body.product_id, db, user)
    exists = db.query(ProductCollection).filter(
        ProductCollection.collection_id == collection_id,
        ProductCollection.product_id == body.product_id).first()
    if not exists:
        db.add(ProductCollection(collection_id=collection_id, product_id=body.product_id))
        db.commit()
    c = get_owned_collection(site_id, collection_id, db, user)
    return collection_out(c, db)


@router.delete("/api/sites/{site_id}/collections/{collection_id}/products/{product_id}")
def unassign_product(site_id: int, collection_id: int, product_id: int,
                     db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_owned_collection(site_id, collection_id, db, user)
    db.query(ProductCollection).filter(
        ProductCollection.collection_id == collection_id,
        ProductCollection.product_id == product_id).delete()
    db.commit()
    c = get_owned_collection(site_id, collection_id, db, user)
    return collection_out(c, db)


@router.get("/api/public/sites/{subdomain}/collections")
def public_collections(subdomain: str, db: Session = Depends(get_db)):
    site = db.query(Site).filter(Site.subdomain == subdomain).first()
    if (not site or site.template != "shop" or site.status != "published"
            or getattr(site, "deleted_at", None) is not None):
        raise HTTPException(404, "Shop not found")
    out = []
    for c in (db.query(Collection).filter(Collection.site_id == site.id)
              .order_by(Collection.sort_order, Collection.id).all()):
        item = collection_out(c, db)
        pids = set(item["product_ids"])
        item["products"] = [product_out(p, db) for p in
                            db.query(Product).filter(Product.id.in_(pids), Product.status == "active")
                            .order_by(Product.sort_order, Product.id).all()] if pids else []
        out.append(item)
    return out
