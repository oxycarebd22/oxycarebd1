import uuid
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import config
from ..models import PaymentSession, Plan, Subscription, User, utcnow

GATEWAY_CURRENCY = {"sslcommerz": "BDT", "stripe": "USD", "paddle": "USD"}

# Phase 4.4 yearly billing: yearly = 10x monthly ("2 months free" on a
# 12-month period). Plan rows keep storing monthly prices only; every
# charged amount is derived here so the BDT/USD currency matrix is
# preserved by construction (BDT major units and USD cents scale alike).
PERIODS = {
    "monthly": {"days": 30, "multiplier": 1},
    "yearly": {"days": 365, "multiplier": 10},
}


def normalize_period(value) -> str:
    period = (value or "monthly").strip().lower() if isinstance(value, str) else value
    if period not in PERIODS:
        raise HTTPException(400, "period must be monthly or yearly")
    return period


def period_days(period: str) -> int:
    return PERIODS[normalize_period(period)]["days"]


def price_for_period(plan: Plan, currency: str, period: str = "monthly") -> int:
    monthly = _get_plan_price(plan, currency)
    return int(monthly or 0) * PERIODS[normalize_period(period)]["multiplier"]


def _validate_gateway_currency(gateway: str, currency: str) -> None:
    expected = GATEWAY_CURRENCY.get(gateway)
    if expected is None:
        raise HTTPException(400, f"Unknown gateway: {gateway}")
    if currency != expected:
        raise HTTPException(
            400,
            f"{gateway} only supports {expected}; got {currency}. "
            f"Use {expected} with {gateway}.",
        )


def _get_plan_price(plan: Plan, currency: str) -> int:
    if currency == "USD":
        return plan.price_usd
    return plan.price_bdt


def format_amount(amount: int, currency: str) -> str:
    """BDT is major units (499 -> ৳499); USD is cents (900 -> $9.00)."""
    if (currency or "").upper() == "USD":
        return f"${amount / 100:,.2f}"
    return f"৳{amount:,}"


def _upgrade_user_plan(db: Session, user_id: int, plan_id: int, gateway: str, gateway_sub_id: str | None = None,
                       period: str = "monthly"):
    """Upgrade user's plan and create/update subscription (30d monthly / 365d yearly)."""
    user = db.get(User, user_id)
    plan = db.get(Plan, plan_id)
    if not user or not plan:
        return False

    user.plan_id = plan_id

    # Create or update subscription
    sub = db.query(Subscription).filter(Subscription.user_id == user_id).first()
    now = utcnow()
    period = normalize_period(period)
    period_end = now + timedelta(days=period_days(period))

    if sub:
        sub.plan_id = plan_id
        sub.gateway = gateway
        sub.gateway_subscription_id = gateway_sub_id
        sub.period = period
        sub.status = "active"
        sub.current_period_start = now
        sub.current_period_end = period_end
        sub.canceled_at = None
        sub.updated_at = now
    else:
        sub = Subscription(
            user_id=user_id,
            plan_id=plan_id,
            gateway=gateway,
            gateway_subscription_id=gateway_sub_id,
            period=period,
            status="active",
            current_period_start=now,
            current_period_end=period_end,
        )
        db.add(sub)
    
    db.commit()
    return True


def _downgrade_expired_subscriptions(db: Session):
    """Downgrade users with expired subscriptions to Free plan."""
    now = utcnow()
    expired_subs = db.query(Subscription).filter(
        Subscription.status == "active",
        Subscription.current_period_end < now
    ).all()
    
    free_plan = db.query(Plan).filter(Plan.name == "Free").first()
    if not free_plan:
        return 0
    
    count = 0
    for sub in expired_subs:
        sub.status = "expired"
        user = db.get(User, sub.user_id)
        if user:
            user.plan_id = free_plan.id
        count += 1
    
    if count:
        db.commit()
    return count


def _period_label(period: str) -> str:
    return "Yearly" if normalize_period(period) == "yearly" else "Monthly"


def _sslcommerz_checkout(user: User, plan: Plan, amount: int, db: Session, period: str = "monthly"):
    if not config.SSLCOMMERZ_STORE_ID or not config.SSLCOMMERZ_STORE_PASSWORD:
        raise HTTPException(503, "SSLCommerz not configured")
    
    import httpx
    tran_id = f"OXC_{user.id}_{plan.id}_{uuid.uuid4().hex[:8]}"
    
    payload = {
        "store_id": config.SSLCOMMERZ_STORE_ID,
        "store_passwd": config.SSLCOMMERZ_STORE_PASSWORD,
        "total_amount": float(amount),  # plan.price_bdt is stored in BDT (major units)
        "currency": "BDT",
        "tran_id": tran_id,
        "success_url": f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app#payment-success",
        "fail_url": f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app#payment-failed",
        "cancel_url": f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app#payment-cancelled",
        "ipn_url": f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/api/payments/webhook/sslcommerz",
        "cus_name": user.name,
        "cus_email": user.email,
        "cus_phone": "01700000000",
        "cus_add1": "Dhaka",
        "cus_city": "Dhaka",
        "cus_country": "Bangladesh",
        "shipping_method": "NO",
        "product_name": f"OxyCare BD {plan.name} Plan ({_period_label(period)})",
        "product_category": "Subscription",
        "product_profile": "general",
    }
    
    try:
        resp = httpx.post(f"{config.SSLCOMMERZ_BASE_URL}/gwprocess/v4/api.php", data=payload, timeout=15)
        data = resp.json()
    except Exception as e:
        raise HTTPException(502, f"SSLCommerz request failed: {e}")
    
    if data.get("status") == "SUCCESS":
        session_url = data.get("GatewayPageURL")
        ps = PaymentSession(
            user_id=user.id,
            plan_id=plan.id,
            gateway="sslcommerz",
            session_id=tran_id,
            amount=amount,
            currency="BDT",
            period=normalize_period(period),
            status="initiated",
            gateway_response=resp.text,
            expires_at=utcnow() + timedelta(hours=24),
        )
        db.add(ps); db.commit()
        return {"gateway": "sslcommerz", "session_url": session_url, "session_id": tran_id,
                "period": normalize_period(period)}
    else:
        raise HTTPException(400, f"SSLCommerz error: {data.get('failedreason', 'Unknown')}")


def _stripe_checkout(user: User, plan: Plan, amount: int, db: Session, period: str = "monthly"):
    if not config.STRIPE_SECRET_KEY:
        raise HTTPException(503, "Stripe not configured")
    
    import stripe
    stripe.api_key = config.STRIPE_SECRET_KEY
    
    try:
        session = stripe.checkout.Session.create(
            mode="payment",
            customer_email=user.email,
            line_items=[{
                "price_data": {
                    "currency": "usd",
                    "product_data": {"name": f"OxyCare BD {plan.name} Plan ({_period_label(period)})"},
                    "unit_amount": amount,
                },
                "quantity": 1,
            }],
            success_url=f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app#payment-success",
            cancel_url=f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app#payment-cancelled",
            metadata={"user_id": str(user.id), "plan_id": str(plan.id), "period": normalize_period(period)},
        )
    except stripe.error.StripeError as e:
        raise HTTPException(400, f"Stripe error: {e.user_message or str(e)}")
    
    ps = PaymentSession(
        user_id=user.id,
        plan_id=plan.id,
        gateway="stripe",
        session_id=session.id,
        amount=amount,
        currency="USD",
        period=normalize_period(period),
        status="initiated",
        gateway_response=f'{{"session_id": "{session.id}"}}',
        expires_at=utcnow() + timedelta(hours=24),
    )
    db.add(ps); db.commit()
    return {"gateway": "stripe", "session_url": session.url, "session_id": session.id,
            "period": normalize_period(period)}


def _paddle_checkout(user: User, plan: Plan, amount: int, db: Session, period: str = "monthly"):
    if not config.PADDLE_VENDOR_ID or not config.PADDLE_API_KEY:
        raise HTTPException(503, "Paddle not configured")
    
    # Paddle implementation would go here (similar pattern)
    raise HTTPException(501, "Paddle not implemented yet")
