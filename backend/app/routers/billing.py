from fastapi import APIRouter

router = APIRouter()

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import config
from ..deps import get_current_user, get_db, require_role
from ..models import PaymentOrder, PaymentSession, Plan, Subscription, User, WebhookEvent, utcnow
from ..schemas import CheckoutIn, PaymentIn, PlanIn
from ..services.billing import (
    PERIODS,
    _downgrade_expired_subscriptions,
    _paddle_checkout,
    _sslcommerz_checkout,
    _stripe_checkout,
    _upgrade_user_plan,
    _validate_gateway_currency,
    normalize_period,
    price_for_period,
)
from ..services.email import send_expiry_warnings
from ..services.invoices import create_invoice, invoice_out
from ..services.notify import log_activity, notify
from ..services.plans import require_verified
from ..services.security_ops import log_event


class RejectIn(BaseModel):
    reason: str


@router.get("/api/plans")
def list_plans(db: Session = Depends(get_db)):
    yearly = PERIODS["yearly"]["multiplier"]
    return [{"id": p.id, "name": p.name, "price_bdt": p.price_bdt, "price_usd": p.price_usd,
             "price_bdt_yearly": int(p.price_bdt or 0) * yearly,
             "price_usd_yearly": int(p.price_usd or 0) * yearly,
             "max_sites": p.max_sites, "storage_mb": p.storage_mb, "custom_domain": p.custom_domain}
            for p in db.query(Plan).filter(Plan.is_active.is_(True)).all()]


@router.post("/api/admin/plans")
def create_plan(body: PlanIn, request: Request, db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    p = Plan(**body.model_dump())
    db.add(p)
    db.flush()
    log_event(db, admin.id, "plan.created", "plan", p.id, request=request)
    db.commit(); db.refresh(p)
    return {"id": p.id, "name": p.name, "price_bdt": p.price_bdt, "price_usd": p.price_usd}


def _order_out(o) -> dict:
    timeline = [{"status": "submitted", "at": o.created_at.isoformat() if o.created_at else None}]
    if o.status == "verified":
        timeline.append({"status": "verified", "at": o.verified_at.isoformat() if o.verified_at else None})
    elif o.status == "rejected":
        timeline.append({"status": "rejected", "at": o.rejected_at.isoformat() if o.rejected_at else None,
                         "reason": o.reject_reason})
    else:
        timeline.append({"status": "pending", "at": o.created_at.isoformat() if o.created_at else None})
    return {"id": o.id, "amount_bdt": o.amount_bdt, "status": o.status, "plan_id": o.plan_id,
            "period": getattr(o, "period", "monthly") or "monthly",
            "method": o.method, "txn_id": o.txn_id, "reject_reason": o.reject_reason or "",
            "created_at": o.created_at.isoformat() if o.created_at else None,
            "verified_at": o.verified_at.isoformat() if o.verified_at else None,
            "rejected_at": o.rejected_at.isoformat() if o.rejected_at else None,
            "timeline": timeline}


@router.post("/api/payments/manual-orders")
def create_order(body: PaymentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_verified(user)
    plan = db.get(Plan, body.plan_id)
    if not plan:
        raise HTTPException(404, "Plan not found")
    if plan.name == "Free" or not (plan.price_bdt or 0):
        raise HTTPException(400, "Free plan does not require payment")
    txn = (body.txn_id or "").strip()
    if not txn:
        from ..errors import ApiError

        raise ApiError(422, "Transaction id is required", code="txn_required")
    dup = db.query(PaymentOrder).filter(PaymentOrder.method == body.method,
                                        PaymentOrder.txn_id == txn).first()
    if dup:
        from ..errors import ApiError

        raise ApiError(409, "Transaction id already used", code="duplicate_txn",
                       params={"order_id": dup.id})
    period = normalize_period(body.period)
    amount_bdt = price_for_period(plan, "BDT", period)
    if amount_bdt <= 0:
        raise HTTPException(400, "Plan not available in BDT")
    o = PaymentOrder(user_id=user.id, plan_id=plan.id, amount_bdt=amount_bdt,
                     method=body.method, txn_id=txn, status="pending", period=period)
    db.add(o); db.commit(); db.refresh(o)
    return _order_out(o)


@router.get("/api/payments/manual-orders/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    o = db.get(PaymentOrder, order_id)
    if not o or o.user_id != user.id:
        raise HTTPException(404, "Order not found")
    return _order_out(o)


@router.post("/api/admin/payments/{order_id}/verify")
def verify_order(order_id: int, request: Request, db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    o = db.get(PaymentOrder, order_id)
    if not o:
        raise HTTPException(404, "Order not found")
    if o.status == "verified":
        return _order_out(o) | {"user_plan_id": o.plan_id}
    o.status = "verified"
    o.verified_at = utcnow()
    period = getattr(o, "period", "monthly") or "monthly"
    _upgrade_user_plan(db, o.user_id, o.plan_id, o.method or "manual", f"manual:{o.id}", period=period)
    inv = create_invoice(db, o.user_id, o.plan_id, int(o.amount_bdt) * 100, "BDT",
                         method=o.method, gateway="manual", source_type="payment_order",
                         source_id=o.id, issued_at=o.verified_at, period=period)
    notify(db, o.user_id, "payment_verified", {"invoice_number": inv.number if inv else None,
                                                "plan_id": o.plan_id, "order_id": o.id, "period": period},
           dedupe_key=f"payment_verified:order:{o.id}",
           outbox=getattr(request.app.state, "dev_outbox", None))
    log_activity(db, o.user_id, "payment_verified", {"order_id": o.id, "plan_id": o.plan_id})
    log_event(db, admin.id, "payment.verified", "payment_order", o.id, request=request,
              meta={"user_id": o.user_id, "plan_id": o.plan_id})
    db.commit()
    out = _order_out(o)
    out["user_plan_id"] = o.plan_id
    if inv:
        out["invoice_id"] = inv.id
        out["invoice_number"] = inv.number
    return out


@router.post("/api/admin/payments/{order_id}/reject")
def reject_order(order_id: int, body: RejectIn, request: Request, db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    from ..errors import ApiError

    reason = (body.reason or "").strip()
    if not reason:
        raise ApiError(422, "Rejection reason is required", code="reason_required")
    o = db.get(PaymentOrder, order_id)
    if not o:
        raise HTTPException(404, "Order not found")
    if o.status == "verified":
        raise ApiError(409, "Order already verified", code="already_verified")
    o.status = "rejected"
    o.reject_reason = reason[:500]
    o.rejected_at = utcnow()
    notify(db, o.user_id, "payment_rejected", {"order_id": o.id, "reason": o.reject_reason},
           dedupe_key=f"payment_rejected:order:{o.id}",
           outbox=getattr(request.app.state, "dev_outbox", None))
    log_event(db, admin.id, "payment.rejected", "payment_order", o.id, request=request,
              meta={"reason": o.reject_reason})
    db.commit()
    return _order_out(o)


@router.post("/api/payments/checkout")
def create_checkout(body: CheckoutIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_verified(user)
    plan = db.get(Plan, body.plan_id)
    if not plan:
        raise HTTPException(404, "Plan not found")
    if plan.name == "Free":
        raise HTTPException(400, "Free plan does not require payment")
    
    currency = body.currency.upper()
    gateway = body.gateway.lower()
    period = normalize_period(body.period)
    _validate_gateway_currency(gateway, currency)
    amount = price_for_period(plan, currency, period)
    if amount <= 0:
        raise HTTPException(400, f"Plan not available in {currency}")
    
    # Check if user already has active subscription for this plan
    existing_sub = db.query(Subscription).filter(
        Subscription.user_id == user.id,
        Subscription.plan_id == plan.id,
        Subscription.status == "active"
    ).first()
    if existing_sub and existing_sub.current_period_end > utcnow():
        raise HTTPException(409, "Already subscribed to this plan")
    
    if gateway == "sslcommerz":
        return _sslcommerz_checkout(user, plan, amount, db, period=period)
    elif gateway == "stripe":
        return _stripe_checkout(user, plan, amount, db, period=period)
    elif gateway == "paddle":
        return _paddle_checkout(user, plan, amount, db, period=period)
    else:
        raise HTTPException(400, f"Unknown gateway: {gateway}")


def _paid_side_effects(db, ps, request=None):
    cur = (ps.currency or "BDT").upper()
    minor = int(ps.amount) if cur == "USD" else int(ps.amount) * 100
    period = getattr(ps, "period", "monthly") or "monthly"
    inv = create_invoice(db, ps.user_id, ps.plan_id, minor, cur, method=ps.gateway,
                         gateway=ps.gateway, source_type="payment_session", source_id=ps.id,
                         issued_at=ps.paid_at, period=period)
    notify(db, ps.user_id, "payment_verified",
           {"invoice_number": inv.number if inv else None, "plan_id": ps.plan_id,
            "session_id": ps.session_id, "period": period},
           dedupe_key=f"payment_verified:session:{ps.id}",
           outbox=getattr(request.app.state, "dev_outbox", None) if request else None)
    log_activity(db, ps.user_id, "payment_verified", {"session_id": ps.id, "plan_id": ps.plan_id})
    return inv


@router.post("/api/payments/webhook/sslcommerz")
async def sslcommerz_webhook(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    data = dict(form)
    
    tran_id = data.get("tran_id")
    val_id = data.get("val_id")
    status = data.get("status")
    
    # Idempotency: check if we've processed this validation ID
    event_id = f"sslcommerz_{val_id or tran_id}"
    existing = db.query(WebhookEvent).filter(WebhookEvent.event_id == event_id).first()
    if existing:
        return {"status": "already_processed"}
    
    # Verify with SSLCommerz
    verified = False
    if val_id and config.SSLCOMMERZ_STORE_ID and config.SSLCOMMERZ_STORE_PASSWORD:
        import httpx
        try:
            verify_resp = httpx.post(
                f"{config.SSLCOMMERZ_BASE_URL}/validator/api/validationserverAPI.php",
                data={
                    "val_id": val_id,
                    "store_id": config.SSLCOMMERZ_STORE_ID,
                    "store_passwd": config.SSLCOMMERZ_STORE_PASSWORD,
                    "format": "json",
                },
                timeout=15
            )
            verify_data = verify_resp.json()
            verified = verify_data.get("status") == "VALID" and verify_data.get("tran_id") == tran_id
        except Exception:
            verified = False
    
    # Log webhook event
    event = WebhookEvent(
        gateway="sslcommerz",
        event_id=event_id,
        event_type="payment_status",
        payload=str(data),
        processed=verified,
        error="" if verified else "Validation failed",
    )
    db.add(event)
    
    if verified and status in ("VALID", "VALIDATED"):
        ps = db.query(PaymentSession).filter(PaymentSession.session_id == tran_id).first()
        if ps and ps.status != "paid":
            ps.status = "paid"
            ps.paid_at = utcnow()
            _upgrade_user_plan(db, ps.user_id, ps.plan_id, "sslcommerz", val_id,
                               period=getattr(ps, "period", "monthly") or "monthly")
            _paid_side_effects(db, ps, request)
            event.processed_at = utcnow()
    
    db.commit()
    return {"status": "ok"}


@router.post("/api/payments/webhook/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    if not config.STRIPE_WEBHOOK_SECRET:
        raise HTTPException(503, "Stripe webhook secret not configured")
    
    import stripe
    stripe.api_key = config.STRIPE_SECRET_KEY
    
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, config.STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.error.SignatureVerificationError) as e:
        raise HTTPException(400, f"Webhook signature verification failed: {e}")
    
    # Idempotency
    event_id = f"stripe_{event.id}"
    existing = db.query(WebhookEvent).filter(WebhookEvent.event_id == event_id).first()
    if existing:
        return {"status": "already_processed"}
    
    webhook_event = WebhookEvent(
        gateway="stripe",
        event_id=event_id,
        event_type=event.type,
        payload=payload.decode(),
        processed=False,
    )
    db.add(webhook_event)
    
    if event.type == "checkout.session.completed":
        session = event.data.object
        user_id = int(session.metadata.get("user_id", 0))
        plan_id = int(session.metadata.get("plan_id", 0))
        
        ps = db.query(PaymentSession).filter(PaymentSession.session_id == session.id).first()
        if ps and ps.status != "paid":
            ps.status = "paid"
            ps.paid_at = utcnow()
            _period = (getattr(ps, "period", None) or session.metadata.get("period") or "monthly")
            _upgrade_user_plan(db, user_id, plan_id, "stripe", session.id, period=_period)
            _paid_side_effects(db, ps, request)
            webhook_event.processed = True
            webhook_event.processed_at = utcnow()
    
    db.commit()
    return {"status": "ok"}


def _list_invoices(db, user):
    from ..models import Invoice

    rows = db.query(Invoice).filter(Invoice.user_id == user.id).order_by(Invoice.issued_at.desc()).all()
    out = []
    for inv in rows:
        item = invoice_out(db, inv)
        item["created_at"] = item["issued_at"]
        item["paid_at"] = item["issued_at"]
        out.append(item)
    return out


def _get_invoice(invoice_id, db, user):
    from ..models import Invoice

    inv = db.get(Invoice, invoice_id)
    if inv is None:
        # Legacy fallback: a paid session id resolves to its unified invoice.
        inv = db.query(Invoice).filter(Invoice.source_type == "payment_session",
                                       Invoice.source_id == invoice_id).first()
    if inv is None or inv.user_id != user.id:
        raise HTTPException(404, "Invoice not found")
    item = invoice_out(db, inv)
    item["created_at"] = item["issued_at"]
    item["paid_at"] = item["issued_at"]
    return item


@router.get("/api/payments/invoices")
@router.get("/api/invoices")
def list_invoices(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _list_invoices(db, user)


@router.get("/api/payments/invoices/{invoice_id}")
@router.get("/api/invoices/{invoice_id}")
def get_invoice(invoice_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _get_invoice(invoice_id, db, user)


@router.post("/api/admin/subscriptions/expire-check")
def expire_check(db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    count = _downgrade_expired_subscriptions(db)
    return {"downgraded": count}


@router.post("/api/admin/subscriptions/send-expiry-warnings")
def send_expiry_warnings_endpoint(db: Session = Depends(get_db),
                                   admin: User = Depends(require_role("admin", "super_admin"))):
    count = send_expiry_warnings(db)
    return {"sent": count}
