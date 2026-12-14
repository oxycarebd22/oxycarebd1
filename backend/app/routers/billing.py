from fastapi import APIRouter

router = APIRouter()

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import config
from ..deps import get_current_user, get_db, require_role
from ..models import PaymentOrder, PaymentSession, Plan, Subscription, User, WebhookEvent, utcnow
from ..schemas import CheckoutIn, PaymentIn, PlanIn
from ..services.billing import (
    _downgrade_expired_subscriptions,
    _get_plan_price,
    _paddle_checkout,
    _sslcommerz_checkout,
    _stripe_checkout,
    _upgrade_user_plan,
    _validate_gateway_currency,
    format_amount,
)
from ..services.email import send_expiry_warnings
from ..services.plans import require_verified
from ..services.security_ops import log_event


@router.get("/api/plans")
def list_plans(db: Session = Depends(get_db)):
    return [{"id": p.id, "name": p.name, "price_bdt": p.price_bdt, "price_usd": p.price_usd,
             "max_sites": p.max_sites, "storage_mb": p.storage_mb, "custom_domain": p.custom_domain}
            for p in db.query(Plan).all()]


@router.post("/api/admin/plans")
def create_plan(body: PlanIn, db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    p = Plan(**body.model_dump())
    db.add(p); db.commit(); db.refresh(p)
    return {"id": p.id, "name": p.name, "price_bdt": p.price_bdt, "price_usd": p.price_usd}


@router.post("/api/payments/manual-orders")
def create_order(body: PaymentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    require_verified(user)
    plan = db.get(Plan, body.plan_id)
    if not plan:
        raise HTTPException(404, "Plan not found")
    o = PaymentOrder(user_id=user.id, plan_id=plan.id, amount_bdt=plan.price_bdt,
                     method=body.method, txn_id=body.txn_id, status="pending")
    db.add(o); db.commit(); db.refresh(o)
    return {"id": o.id, "amount_bdt": o.amount_bdt, "status": o.status, "plan_id": o.plan_id}


@router.post("/api/admin/payments/{order_id}/verify")
def verify_order(order_id: int, request: Request, db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    o = db.get(PaymentOrder, order_id)
    if not o:
        raise HTTPException(404, "Order not found")
    o.status = "verified"
    u = db.get(User, o.user_id)
    if u:
        u.plan_id = o.plan_id
    log_event(db, admin.id, "payment.verified", "payment_order", o.id, request=request,
              meta={"user_id": o.user_id, "plan_id": o.plan_id})
    db.commit()
    return {"id": o.id, "status": o.status, "user_plan_id": o.plan_id}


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
    _validate_gateway_currency(gateway, currency)
    amount = _get_plan_price(plan, currency)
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
        return _sslcommerz_checkout(user, plan, amount, db)
    elif gateway == "stripe":
        return _stripe_checkout(user, plan, amount, db)
    elif gateway == "paddle":
        return _paddle_checkout(user, plan, amount, db)
    else:
        raise HTTPException(400, f"Unknown gateway: {gateway}")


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
            _upgrade_user_plan(db, ps.user_id, ps.plan_id, "sslcommerz", val_id)
    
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
            _upgrade_user_plan(db, user_id, plan_id, "stripe", session.id)
            webhook_event.processed = True
    
    db.commit()
    return {"status": "ok"}


@router.get("/api/payments/invoices")
def list_invoices(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    sessions = db.query(PaymentSession).filter(
        PaymentSession.user_id == user.id,
        PaymentSession.status == "paid"
    ).order_by(PaymentSession.paid_at.desc()).all()
    
    plans_by_id = {p.id: p for p in db.query(Plan).all()}
    return [{
        "id": s.id,
        "plan_id": s.plan_id,
        "plan_name": plans_by_id[s.plan_id].name if s.plan_id in plans_by_id else "Unknown",
        "amount": s.amount,
        "amount_display": format_amount(s.amount, s.currency),
        "currency": s.currency,
        "gateway": s.gateway,
        "status": s.status,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "paid_at": s.paid_at.isoformat() if s.paid_at else None,
    } for s in sessions]


@router.get("/api/payments/invoices/{invoice_id}")
def get_invoice(invoice_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.get(PaymentSession, invoice_id)
    if not s or s.user_id != user.id:
        raise HTTPException(404, "Invoice not found")
    
    plan = db.get(Plan, s.plan_id)
    return {
        "id": s.id,
        "plan_name": plan.name if plan else "Unknown",
        "amount": s.amount,
        "amount_display": format_amount(s.amount, s.currency),
        "currency": s.currency,
        "gateway": s.gateway,
        "status": s.status,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "paid_at": s.paid_at.isoformat() if s.paid_at else None,
    }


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
