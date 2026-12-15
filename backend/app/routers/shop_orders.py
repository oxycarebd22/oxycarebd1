"""Shop-3 orders: public guest checkout + owner inbox."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..deps import get_current_user_flex, get_db, require_api_scope
from ..models import ShopOrder, Site, User
from ..schemas import OrderCreateIn, OrderStatusIn
from ..services.orders import create_order, order_out, transition_order
from ..services.products import require_shop_site

router = APIRouter()


def _published_shop(subdomain: str, db: Session) -> Site:
    site = db.query(Site).filter(Site.subdomain == subdomain).first()
    if (not site or site.template != "shop" or site.status != "published"
            or getattr(site, "deleted_at", None) is not None):
        raise HTTPException(404, "Shop not found")
    return site


@router.post("/api/public/sites/{subdomain}/orders")
def public_create_order(subdomain: str, body: OrderCreateIn, request: Request,
                        db: Session = Depends(get_db)):
    site = _published_shop(subdomain, db)
    payload = body.model_dump()
    payload["items"] = [i.model_dump() if hasattr(i, "model_dump") else i for i in body.items]
    order = create_order(db, site, payload, outbox=getattr(request.app.state, "dev_outbox", None))
    return order_out(order, db)


@router.get("/api/public/sites/{subdomain}/orders/{code}")
def public_order_lookup(subdomain: str, code: str, phone: str, db: Session = Depends(get_db)):
    """Buyer tracking: code + matching phone required."""
    site = _published_shop(subdomain, db)
    order = db.query(ShopOrder).filter(
        ShopOrder.site_id == site.id, ShopOrder.public_code == code).first()
    if not order or order.customer_phone.replace(" ", "").replace("-", "") != phone.replace(" ", "").replace("-", ""):
        raise HTTPException(404, "Order not found")
    return order_out(order, db)


@router.get("/api/sites/{site_id}/orders")
def list_orders(site_id: int, request: Request, status: str | None = None, db: Session = Depends(get_db),
                user: User = Depends(get_current_user_flex)):
    require_api_scope(request, "read")
    site = require_shop_site(site_id, db, user)
    q = db.query(ShopOrder).filter(ShopOrder.site_id == site.id)
    if status:
        q = q.filter(ShopOrder.status == status)
    rows = q.order_by(ShopOrder.created_at.desc(), ShopOrder.id.desc()).limit(200).all()
    return [order_out(o) for o in rows]


@router.get("/api/sites/{site_id}/orders/{order_id}")
def get_order(site_id: int, order_id: int, request: Request, db: Session = Depends(get_db),
              user: User = Depends(get_current_user_flex)):
    require_api_scope(request, "read")
    site = require_shop_site(site_id, db, user)
    order = db.get(ShopOrder, order_id)
    if not order or order.site_id != site.id:
        raise HTTPException(404, "Order not found")
    return order_out(order, db)


@router.put("/api/sites/{site_id}/orders/{order_id}/status")
def set_order_status(site_id: int, order_id: int, request: Request, body: OrderStatusIn,
                     db: Session = Depends(get_db), user: User = Depends(get_current_user_flex)):
    require_api_scope(request, "write")
    site = require_shop_site(site_id, db, user)
    order = db.get(ShopOrder, order_id)
    if not order or order.site_id != site.id:
        raise HTTPException(404, "Order not found")
    order = transition_order(db, order, body.status, actor=user)
    return order_out(order, db)
