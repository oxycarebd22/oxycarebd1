"""Shop-3 orders: guest checkout creation + owner status machine.

Stock rules (v1, manual-first):
- create: prices resolved server-side; tracked stock checked, NOT decremented;
- confirm: stock decremented (422 if it no longer suffices);
- cancel from confirmed: stock restored; cancel from pending: no-op;
- delivered/cancelled are terminal.
"""
import os
import re
import secrets

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import Product, ProductVariant, ShopOrder, ShopOrderItem, Site, User, utcnow
from .notify import log_activity, notify
from .products import effective_price

try:
    DELIVERY_CHARGE_BDT = int(os.getenv("SHOP_DELIVERY_CHARGE_BDT") or 60)
except ValueError:
    DELIVERY_CHARGE_BDT = 60

ORDER_STATUSES = {"pending", "confirmed", "delivered", "cancelled"}
TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"delivered", "cancelled"},
    "delivered": set(),
    "cancelled": set(),
}
_PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-]{5,19}$")


def _gen_code(db: Session) -> str:
    while True:
        code = secrets.token_urlsafe(6).replace("-", "").replace("_", "").upper()[:10]
        if not db.query(ShopOrder).filter(ShopOrder.public_code == code).first():
            return code


def _resolve_items(db: Session, site: Site, items_in: list) -> list[dict]:
    resolved = []
    for it in items_in:
        qty = it.get("qty", 1)
        if not isinstance(qty, int) or qty < 1 or qty > 99:
            raise HTTPException(422, "qty must be 1-99")
        p = db.get(Product, it.get("product_id") or 0)
        if not p or p.site_id != site.id or p.status != "active":
            raise HTTPException(422, "A product in this order is unavailable")
        v = None
        if it.get("variant_id"):
            v = db.get(ProductVariant, it["variant_id"])
            if not v or v.product_id != p.id:
                raise HTTPException(422, "A variant in this order is unavailable")
        tracked = v.stock_qty if v is not None else p.stock_qty
        if tracked is not None and tracked < qty:
            raise HTTPException(422, f"Insufficient stock for {p.name}")
        unit = effective_price(p, v)
        resolved.append({"product": p, "variant": v, "unit_price_bdt": unit, "qty": qty})
    return resolved


def create_order(db: Session, site: Site, payload: dict, outbox=None) -> ShopOrder:
    name = (payload.get("customer_name") or "").strip()
    phone = (payload.get("customer_phone") or "").strip()
    address = (payload.get("customer_address") or "").strip()
    delivery_type = payload.get("delivery_type") or "delivery"
    items_in = payload.get("items") or []
    if len(name) < 2 or len(name) > 120:
        raise HTTPException(422, "customer_name must be 2-120 characters")
    if not _PHONE_RE.match(phone):
        raise HTTPException(422, "customer_phone looks invalid")
    if delivery_type not in ("delivery", "pickup"):
        raise HTTPException(422, "delivery_type must be delivery or pickup")
    if delivery_type == "delivery" and len(address) < 8:
        raise HTTPException(422, "Delivery address is required (min 8 characters)")
    if not items_in or len(items_in) > 50:
        raise HTTPException(422, "Order needs 1-50 items")

    resolved = _resolve_items(db, site, items_in)
    subtotal = sum(r["unit_price_bdt"] * r["qty"] for r in resolved)
    discount_bdt = 0
    dc = None
    if (payload.get("discount_code") or "").strip():
        from .discounts import resolve_discount

        dc, discount_bdt = resolve_discount(db, site, payload["discount_code"], subtotal)
    charge = DELIVERY_CHARGE_BDT if delivery_type == "delivery" else 0
    order = ShopOrder(
        site_id=site.id, public_code=_gen_code(db), customer_name=name,
        customer_phone=phone, customer_address=address if delivery_type == "delivery" else "",
        delivery_type=delivery_type, status="pending",
        subtotal_bdt=subtotal, discount_code_id=dc.id if dc else None, discount_bdt=discount_bdt,
        delivery_charge_bdt=charge, total_bdt=subtotal - discount_bdt + charge,
        note=(payload.get("note") or "")[:1000],
    )
    if dc is not None:
        dc.used_count = (dc.used_count or 0) + 1
    db.add(order)
    db.flush()
    for r in resolved:
        db.add(ShopOrderItem(
            order_id=order.id, product_id=r["product"].id,
            variant_id=r["variant"].id if r["variant"] else None,
            name_snapshot=r["product"].name,
            variant_name_snapshot=r["variant"].name if r["variant"] else "",
            unit_price_bdt=r["unit_price_bdt"], qty=r["qty"],
            line_total_bdt=r["unit_price_bdt"] * r["qty"],
        ))
    db.commit()
    db.refresh(order)
    notify(db, site.owner_id, "shop_order_created",
           {"code": order.public_code, "total_bdt": order.total_bdt},
           dedupe_key=f"shop_order:{order.id}", outbox=outbox, email=False)
    db.commit()
    from .webhooks import emit

    emit(db, site.owner_id, "order.created", order_out(order, db))
    return order


def _move_stock(db: Session, order: ShopOrder, sign: int) -> None:
    """sign=-1 decrements (confirm), +1 restores (cancel after confirm)."""
    items = db.query(ShopOrderItem).filter(ShopOrderItem.order_id == order.id).all()
    for it in items:
        target = db.get(ProductVariant, it.variant_id) if it.variant_id else None
        if target is None and it.product_id:
            target = db.get(Product, it.product_id)
        if target is None or target.stock_qty is None:
            continue
        new_qty = target.stock_qty + sign * it.qty
        if new_qty < 0:
            raise HTTPException(422, f"Insufficient stock for {it.name_snapshot}")
        target.stock_qty = new_qty


def transition_order(db: Session, order: ShopOrder, new_status: str,
                     actor: User | None = None) -> ShopOrder:
    if new_status not in ORDER_STATUSES:
        raise HTTPException(422, f"Unknown order status '{new_status}'")
    if new_status not in TRANSITIONS.get(order.status, set()):
        raise HTTPException(409, f"Cannot move order from {order.status} to {new_status}")
    old = order.status
    if new_status == "confirmed":
        _move_stock(db, order, -1)
    elif new_status == "cancelled" and old == "confirmed":
        _move_stock(db, order, +1)
    order.status = new_status
    order.updated_at = utcnow()
    if actor is not None:
        log_activity(db, actor.id, "shop_order_status",
                     {"order_id": order.id, "from": old, "to": new_status})
    db.commit()
    db.refresh(order)
    from .webhooks import emit

    _site = db.get(Site, order.site_id)
    if _site is not None:
        emit(db, _site.owner_id, "order.status_changed",
             {"public_code": order.public_code, "order_id": order.id, "status": new_status})
    return order


def _discount_code_str(order: ShopOrder, db: Session | None) -> str:
    if db is None or not order.discount_code_id:
        return ""
    from ..models import DiscountCode

    dc = db.get(DiscountCode, order.discount_code_id)
    return dc.code if dc else ""


def order_out(order: ShopOrder, db: Session | None = None) -> dict:
    out = {
        "id": order.id, "site_id": order.site_id, "public_code": order.public_code,
        "customer_name": order.customer_name, "customer_phone": order.customer_phone,
        "customer_address": order.customer_address or "",
        "delivery_type": order.delivery_type, "status": order.status,
        "subtotal_bdt": order.subtotal_bdt, "discount_bdt": order.discount_bdt or 0,
        "discount_code": _discount_code_str(order, db),
        "delivery_charge_bdt": order.delivery_charge_bdt,
        "total_bdt": order.total_bdt, "note": order.note or "",
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
        "items": [],
    }
    if db is not None:
        out["items"] = [{
            "id": i.id, "product_id": i.product_id, "variant_id": i.variant_id,
            "name": i.name_snapshot, "variant_name": i.variant_name_snapshot or "",
            "unit_price_bdt": i.unit_price_bdt, "qty": i.qty, "line_total_bdt": i.line_total_bdt,
        } for i in db.query(ShopOrderItem).filter(ShopOrderItem.order_id == order.id)
            .order_by(ShopOrderItem.id).all()]
    return out
