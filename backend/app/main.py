import html as _html
import json
import re
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import config
from .database import Base, SessionLocal, db_ok, engine, get_db
from .i18n import COOKIE_NAME, inject_i18n, lang_headers, load_dictionary, pick_lang, wants_cookie
from .migrations import run_migrations
from .models import ContactMessage, Media, PaymentOrder, Plan, Site, Ticket, TicketReply, Translation, User, utcnow, PaymentSession, WebhookEvent, Subscription
from .render import available_langs, parse_translations, render_site, source_lang_of
from .security import create_token, get_current_user, hash_password, require_role, verify_password
from .translate import translate_cached

# ---------- email scaffold ----------
def send_email(to: str, subject: str, body: str):
    """Send email via SMTP. In dev mode (no SMTP_HOST), just log."""
    if not config.SMTP_HOST:
        print(f"[DEV EMAIL] To: {to} | Subject: {subject} | Body: {body[:100]}...")
        return True
    try:
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        msg = MIMEMultipart()
        msg["From"] = config.SMTP_FROM
        msg["To"] = to
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "html"))
        
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as server:
            server.starttls()
            if config.SMTP_USER and config.SMTP_PASS:
                server.login(config.SMTP_USER, config.SMTP_PASS)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")
        return False


def send_expiry_warnings(db: Session):
    """Send plan expiry warnings (7 days and 1 day before). Returns count sent."""
    from datetime import timedelta
    now = utcnow()
    sent = 0
    
    for days_before in [7, 1]:
        target_date = now + timedelta(days=days_before)
        subs = db.query(Subscription).filter(
            Subscription.status == "active",
            Subscription.current_period_end >= target_date,
            Subscription.current_period_end < target_date + timedelta(days=1)
        ).all()
        
        for sub in subs:
            user = db.get(User, sub.user_id)
            plan = db.get(Plan, sub.plan_id)
            if user and plan:
                # Banglish email voice (default bn-mix; plain English is not
                # auto-selected after the Banglish correction).
                subject = f"আপনার {plan.name} Plan {days_before} দিনের মধ্যে শেষ হবে"
                body = f"""
                <p>স্বাগতম, {user.name}!</p>
                <p>আপনার <strong>{plan.name}</strong> Plan শেষ হবে <strong>{sub.current_period_end.strftime('%Y-%m-%d')}</strong> তারিখে।</p>
                <p>{plan.max_sites}টি Site আর {plan.storage_mb} MB Storage চালিয়ে যেতে অনুগ্রহ করে Renew করুন।</p>
                <p><a href="{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app">Renew করতে Login করুন</a></p>
                """
                if send_email(user.email, subject, body):
                    sent += 1
    return sent

# ---------- startup: create tables + seed plans + bootstrap admin ----------
def _migrate_sqlite():
    """Backwards-compatible alias; real logic lives in app.migrations."""
    run_migrations(engine)


def init_db():
    # Production refuses to start with built-in default secrets.
    config.validate_config()
    Base.metadata.create_all(bind=engine)
    run_migrations(engine)
    db = SessionLocal()
    try:
        if db.query(Plan).count() == 0:
            db.add_all([
                Plan(name="Free", price_bdt=0, price_usd=0, max_sites=1, storage_mb=100, custom_domain="no"),
                Plan(name="Pro", price_bdt=499, price_usd=900, max_sites=5, storage_mb=5120, custom_domain="yes"),
                Plan(name="Business", price_bdt=1499, price_usd=2500, max_sites=25, storage_mb=25600, custom_domain="yes"),
            ])
            db.commit()
        if db.query(User).filter(User.email == config.BOOTSTRAP_ADMIN_EMAIL).first() is None:
            free = db.query(Plan).filter(Plan.name == "Free").first()
            db.add(User(
                name=config.BOOTSTRAP_ADMIN_NAME,
                email=config.BOOTSTRAP_ADMIN_EMAIL,
                hashed_password=hash_password(config.BOOTSTRAP_ADMIN_PASSWORD),
                role="super_admin",
                plan_id=free.id if free else None,
            ))
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="OxyCare BD Website Publisher API", version="0.1.0", lifespan=lifespan)


# ---------- schemas ----------
class RegisterIn(BaseModel):
    name: str = Field(min_length=2)
    email: str
    password: str = Field(min_length=8)


class LoginIn(BaseModel):
    email: str
    password: str


class SiteIn(BaseModel):
    name: str = Field(min_length=2)
    subdomain: str = Field(min_length=3, max_length=63)
    template: str = "business"
    title: str = ""
    hero_text: str = ""
    color: str = "#2563eb"
    hero_image_id: int | None = None
    source_lang: str = "en"
    title_en: str | None = None
    hero_text_en: str | None = None
    title_bn: str | None = None
    hero_text_bn: str | None = None


class SiteUpdateIn(BaseModel):
    name: str | None = None
    template: str | None = None
    title: str | None = None
    hero_text: str | None = None
    color: str | None = None
    hero_image_id: int | None = None
    source_lang: str | None = None
    title_en: str | None = None
    hero_text_en: str | None = None
    title_bn: str | None = None
    hero_text_bn: str | None = None


class UserUpdateIn(BaseModel):
    role: str | None = None
    status: str | None = None
    plan_id: int | None = None


class EmployeeCreateIn(BaseModel):
    name: str = Field(min_length=2)
    email: str
    password: str = Field(min_length=8)


class ReplyIn(BaseModel):
    message: str = Field(min_length=1)


TEMPLATES = {"business", "portfolio", "shop", "landing"}
ROLES = {"user", "employee", "admin", "super_admin"}


class PlanIn(BaseModel):
    name: str
    price_bdt: int = 0
    price_usd: int = 0
    max_sites: int = 1
    storage_mb: int = 100
    custom_domain: str = "no"


class PaymentIn(BaseModel):
    plan_id: int
    txn_id: str = ""
    method: str = "manual_bkash"


class TicketIn(BaseModel):
    subject: str = Field(min_length=3)
    message: str = ""


def user_out(u: User):
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role,
            "status": u.status, "plan_id": u.plan_id}


def _public_url(path: str) -> str:
    return f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}{path}"


def site_out(s: Site):
    # The URL the server actually serves (no unimplemented subdomain routing).
    url = f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/site/{s.subdomain}/"
    return {"id": s.id, "name": s.name, "subdomain": s.subdomain, "template": s.template,
            "title": s.title, "hero_text": s.hero_text, "color": s.color,
            "hero_image_id": s.hero_image_id, "source_lang": getattr(s, "source_lang", None) or "en",
            "translations": getattr(s, "translations", None) or "{}",
            "auto_translate": (config.TRANSLATE_PROVIDER or "none").strip().lower() != "none",
            "status": s.status, "owner_id": s.owner_id, "url": url}


def slugify(s: str) -> str:
    s = re.sub(r"[^a-z0-9-]", "-", s.lower()).strip("-")
    s = re.sub(r"-+", "-", s)
    return s[:63] or "mysite"


_LANG_FIELDS = ("title_en", "hero_text_en", "title_bn", "hero_text_bn")


def _check_source_lang(value) -> str | None:
    if value is None:
        return None
    v = str(value).lower()
    if v in ("bn", "bn-mix", "bn-bd", "bn-in"):
        return "bn-mix"
    if v != "en":
        raise HTTPException(422, "source_lang must be en or bn")
    return v


def _apply_manual_translations(site: Site, data: dict) -> None:
    """Store owner-typed other-language text; pops lang fields from data.
    API fields title_bn/hero_text_bn map to the bn-mix entry."""
    trans = parse_translations(site)
    touched = False
    for api_lang, lang in (("en", "en"), ("bn", "bn-mix")):
        tk, hk = f"title_{api_lang}", f"hero_text_{api_lang}"
        if tk in data or hk in data:
            entry = dict(trans.get(lang) or {})
            if data.get(tk) is not None:
                entry["title"] = data[tk]
            if data.get(hk) is not None:
                entry["hero_text"] = data[hk]
            entry["manual"] = True
            trans[lang] = entry
            touched = True
        data.pop(tk, None)
        data.pop(hk, None)
    if touched:
        site.translations = json.dumps(trans, ensure_ascii=False)


def _autofill_translations(db: Session, site: Site) -> None:
    """Auto-translate missing other-language title/hero; never blocks, never
    overwrites a manual entry. No-op when no provider is configured."""
    try:
        if (config.TRANSLATE_PROVIDER or "none").strip().lower() == "none":
            return
        src = source_lang_of(site)
        other = "bn-mix" if src == "en" else "en"
        trans = parse_translations(site)
        entry = dict(trans.get(other) or {})
        if entry.get("manual"):
            return
        changed = False
        for field, value in (("title", site.title or site.name), ("hero_text", site.hero_text)):
            if value and not (entry.get(field) or "").strip():
                result = translate_cached(db, value, src, other)
                if result:
                    entry[field] = result
                    changed = True
        if changed:
            entry.setdefault("manual", False)
            trans[other] = entry
            site.translations = json.dumps(trans, ensure_ascii=False)
            db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass


# ---------- health / debug connections ----------
@app.get("/api/health")
def health():
    return {"status": "ok", "database": "ok" if db_ok() else "FAIL",
            "env": config.APP_ENV, "payment_mode": config.PAYMENT_MODE}


@app.get("/api/debug/connections")
def debug_connections():
    """Connection checklist. Shows configured/not-configured only — never secrets."""
    storage_ok = config.PUBLISH_DIR.exists() and os_writable(config.PUBLISH_DIR)
    return {
        "database": {"connected": db_ok(), "type": "sqlite-dev" if config.DATABASE_URL.startswith("sqlite") else "postgres"},
        "jwt_secret": {"configured": config.JWT_SECRET != "dev-only-change-me-in-production"},
        "publish_storage": {"connected": storage_ok, "path": str(config.PUBLISH_DIR)},
        "email_smtp": {"connected": bool(config.SMTP_HOST), "note": "blank = dev mode, no mails sent"},
        "payments": {"mode": config.PAYMENT_MODE, "note": "manual = Admin verifies txn-id in panel"},
        "base_domain": config.BASE_DOMAIN,
    }


def os_writable(p: Path) -> bool:
    try:
        t = p / ".write_test"
        t.write_text("ok")
        t.unlink()
        return True
    except Exception:
        return False


# ---------- auth ----------
@app.post("/api/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(409, "Email already registered")
    free = db.query(Plan).filter(Plan.name == "Free").first()
    u = User(name=body.name, email=body.email.lower(),
             hashed_password=hash_password(body.password), role="user",
             plan_id=free.id if free else None)
    db.add(u); db.commit(); db.refresh(u)
    return {"token": create_token(u), "user": user_out(u)}


@app.post("/api/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.email == body.email.lower()).first()
    if not u or not verify_password(body.password, u.hashed_password):
        raise HTTPException(401, "Invalid email or password")
    return {"token": create_token(u), "user": user_out(u)}


@app.get("/api/auth/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    out = user_out(user)
    plan = db.get(Plan, user.plan_id) if user.plan_id else None
    out["plan_name"] = plan.name if plan else None
    out["max_sites"] = plan.max_sites if plan else None
    out["storage_mb"] = plan.storage_mb if plan else None
    out["sites_used"] = db.query(Site).filter(Site.owner_id == user.id).count()
    used = db.query(Media).filter(Media.owner_id == user.id).all()
    out["storage_used_mb"] = round(sum(m.size_bytes or 0 for m in used) / (1024 * 1024), 2)
    out["media_count"] = len(used)
    return out


# ---------- plans ----------
@app.get("/api/plans")
def list_plans(db: Session = Depends(get_db)):
    return [{"id": p.id, "name": p.name, "price_bdt": p.price_bdt, "price_usd": p.price_usd,
             "max_sites": p.max_sites, "storage_mb": p.storage_mb, "custom_domain": p.custom_domain}
            for p in db.query(Plan).all()]


@app.post("/api/admin/plans")
def create_plan(body: PlanIn, db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    p = Plan(**body.model_dump())
    db.add(p); db.commit(); db.refresh(p)
    return {"id": p.id, "name": p.name, "price_bdt": p.price_bdt, "price_usd": p.price_usd}


@app.get("/api/admin/users")
def admin_users(db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    return [user_out(u) for u in db.query(User).all()]


# ---------- sites + publish engine ----------
@app.post("/api/sites")
def create_site(body: SiteIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if body.template not in TEMPLATES:
        raise HTTPException(422, f"Unknown template. Use one of {sorted(TEMPLATES)}")
    if body.hero_image_id:
        m = db.get(Media, body.hero_image_id)
        if not m or (user.role == "user" and m.owner_id != user.id):
            raise HTTPException(404, "Hero image not found")
    sub = slugify(body.subdomain)
    if db.query(Site).filter(Site.subdomain == sub).first():
        raise HTTPException(409, "Subdomain already taken")
    src_lang = _check_source_lang(body.source_lang) or "en"
    s = Site(owner_id=user.id, name=body.name, subdomain=sub, template=body.template,
             title=body.title or body.name, hero_text=body.hero_text, color=body.color,
             hero_image_id=body.hero_image_id, source_lang=src_lang)
    data = body.model_dump(exclude_unset=True)
    _apply_manual_translations(s, data)
    db.add(s); db.commit(); db.refresh(s)
    _autofill_translations(db, s)
    db.refresh(s)
    return site_out(s)


@app.get("/api/sites")
def my_sites(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Site)
    if user.role == "user":
        q = q.filter(Site.owner_id == user.id)
    return [site_out(s) for s in q.all()]


def get_owned_site(site_id: int, db: Session, user: User) -> Site:
    s = db.get(Site, site_id)
    if not s or (user.role == "user" and s.owner_id != user.id):
        raise HTTPException(404, "Site not found")
    return s


def write_published(s: Site):
    """Write index.html (source language) + index.<lang>.html per version."""
    out_dir = config.PUBLISH_DIR / s.subdomain
    out_dir.mkdir(parents=True, exist_ok=True)
    src = source_lang_of(s)
    (out_dir / "index.html").write_text(render_site(s, lang=src), encoding="utf-8")
    for lang in available_langs(s):
        if lang != src:
            (out_dir / f"index.{lang}.html").write_text(render_site(s, lang=lang), encoding="utf-8")


@app.post("/api/sites/{site_id}/publish")
def publish_site(site_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.get(Site, site_id)
    if not s or (user.role == "user" and s.owner_id != user.id):
        raise HTTPException(404, "Site not found")
    if s.status == "suspended":
        raise HTTPException(403, "Site suspended by admin")
    _autofill_translations(db, s)
    write_published(s)
    s.status = "published"
    s.published_at = utcnow()
    db.commit(); db.refresh(s)
    return site_out(s)


@app.post("/api/sites/{site_id}/unpublish")
def unpublish_site(site_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.get(Site, site_id)
    if not s or (user.role == "user" and s.owner_id != user.id):
        raise HTTPException(404, "Site not found")
    s.status = "draft"; db.commit(); db.refresh(s)
    return site_out(s)


@app.get("/site/{subdomain}/")
@app.get("/site/{subdomain}")
def serve_site(subdomain: str, request: Request, db: Session = Depends(get_db)):
    s = db.query(Site).filter(Site.subdomain == subdomain).first()
    base = config.PUBLISH_DIR / subdomain / "index.html"
    if not s or s.status != "published" or not base.exists():
        return JSONResponse({"error": "Site not published"}, status_code=404)
    lang = pick_lang(request)
    f = base
    if lang != source_lang_of(s):
        alt = config.PUBLISH_DIR / subdomain / f"index.{lang}.html"
        if alt.exists():
            f = alt
    resp = FileResponse(f, media_type="text/html", headers=lang_headers())
    if wants_cookie(request, lang):
        resp.set_cookie(COOKIE_NAME, lang, max_age=365 * 24 * 3600, samesite="lax")
    return resp


# ---------- payments (manual Phase 1) ----------
@app.post("/api/payments/manual-orders")
def create_order(body: PaymentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    plan = db.get(Plan, body.plan_id)
    if not plan:
        raise HTTPException(404, "Plan not found")
    o = PaymentOrder(user_id=user.id, plan_id=plan.id, amount_bdt=plan.price_bdt,
                     method=body.method, txn_id=body.txn_id, status="pending")
    db.add(o); db.commit(); db.refresh(o)
    return {"id": o.id, "amount_bdt": o.amount_bdt, "status": o.status, "plan_id": o.plan_id}


@app.post("/api/admin/payments/{order_id}/verify")
def verify_order(order_id: int, db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    o = db.get(PaymentOrder, order_id)
    if not o:
        raise HTTPException(404, "Order not found")
    o.status = "verified"
    u = db.get(User, o.user_id)
    if u:
        u.plan_id = o.plan_id
    db.commit()
    return {"id": o.id, "status": o.status, "user_plan_id": o.plan_id}


# ---------- online payments (Phase 2) ----------
class CheckoutIn(BaseModel):
    plan_id: int
    gateway: str  # sslcommerz|stripe|paddle
    currency: str = "BDT"  # BDT|USD


class InvoiceOut(BaseModel):
    id: int
    user_id: int
    plan_name: str
    amount: int
    currency: str
    gateway: str
    status: str
    created_at: str
    paid_at: str | None = None


# Gateway ⇒ the only currency it may charge. Enforced server-side so a
# mismatched pair can never under/over-charge (Stripe+BDT sent $4.99 for ৳499).
GATEWAY_CURRENCY = {"sslcommerz": "BDT", "stripe": "USD", "paddle": "USD"}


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


def _upgrade_user_plan(db: Session, user_id: int, plan_id: int, gateway: str, gateway_sub_id: str | None = None):
    """Upgrade user's plan and create/update subscription."""
    user = db.get(User, user_id)
    plan = db.get(Plan, plan_id)
    if not user or not plan:
        return False
    
    user.plan_id = plan_id
    
    # Create or update subscription
    from datetime import timedelta
    sub = db.query(Subscription).filter(Subscription.user_id == user_id).first()
    now = utcnow()
    period_end = now + timedelta(days=30)
    
    if sub:
        sub.plan_id = plan_id
        sub.gateway = gateway
        sub.gateway_subscription_id = gateway_sub_id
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


@app.post("/api/payments/checkout")
def create_checkout(body: CheckoutIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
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


def _sslcommerz_checkout(user: User, plan: Plan, amount: int, db: Session):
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
        "product_name": f"OxyCare BD {plan.name} Plan",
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
            status="initiated",
            gateway_response=resp.text,
        )
        db.add(ps); db.commit()
        return {"gateway": "sslcommerz", "session_url": session_url, "session_id": tran_id}
    else:
        raise HTTPException(400, f"SSLCommerz error: {data.get('failedreason', 'Unknown')}")


def _stripe_checkout(user: User, plan: Plan, amount: int, db: Session):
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
                    "product_data": {"name": f"OxyCare BD {plan.name} Plan (Monthly)"},
                    "unit_amount": amount,
                },
                "quantity": 1,
            }],
            success_url=f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app#payment-success",
            cancel_url=f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app#payment-cancelled",
            metadata={"user_id": str(user.id), "plan_id": str(plan.id)},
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
        status="initiated",
        gateway_response=f'{{"session_id": "{session.id}"}}',
    )
    db.add(ps); db.commit()
    return {"gateway": "stripe", "session_url": session.url, "session_id": session.id}


def _paddle_checkout(user: User, plan: Plan, amount: int, db: Session):
    if not config.PADDLE_VENDOR_ID or not config.PADDLE_API_KEY:
        raise HTTPException(503, "Paddle not configured")
    
    # Paddle implementation would go here (similar pattern)
    raise HTTPException(501, "Paddle not implemented yet")


@app.post("/api/payments/webhook/sslcommerz")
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


@app.post("/api/payments/webhook/stripe")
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


@app.get("/api/payments/invoices")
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


@app.get("/api/payments/invoices/{invoice_id}")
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


@app.post("/api/admin/subscriptions/expire-check")
def expire_check(db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    count = _downgrade_expired_subscriptions(db)
    return {"downgraded": count}


@app.post("/api/admin/subscriptions/send-expiry-warnings")
def send_expiry_warnings_endpoint(db: Session = Depends(get_db),
                                   admin: User = Depends(require_role("admin", "super_admin"))):
    count = send_expiry_warnings(db)
    return {"sent": count}


# ---------- employee + tickets ----------
@app.get("/api/employee/dashboard")
def employee_dashboard(db: Session = Depends(get_db),
                       emp: User = Depends(require_role("employee", "admin", "super_admin"))):
    return {"users": db.query(User).count(), "sites": db.query(Site).count(),
            "published_sites": db.query(Site).filter(Site.status == "published").count(),
            "open_tickets": db.query(Ticket).filter(Ticket.status == "open").count(),
            "pending_payments": db.query(PaymentOrder).filter(PaymentOrder.status == "pending").count()}


@app.post("/api/tickets")
def create_ticket(body: TicketIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    t = Ticket(user_id=user.id, subject=body.subject, message=body.message)
    db.add(t); db.commit(); db.refresh(t)
    return {"id": t.id, "subject": t.subject, "status": t.status}


@app.get("/api/tickets")
def list_tickets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Ticket)
    if user.role == "user":
        q = q.filter(Ticket.user_id == user.id)
    return [{"id": t.id, "subject": t.subject, "status": t.status, "user_id": t.user_id} for t in q.all()]


# ---------- site editor (Step 2) ----------
@app.put("/api/sites/{site_id}")
def update_site(site_id: int, body: SiteUpdateIn, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    s = get_owned_site(site_id, db, user)
    data = body.model_dump(exclude_unset=True)
    if "template" in data and data["template"] not in TEMPLATES:
        raise HTTPException(422, f"Unknown template. Use one of {sorted(TEMPLATES)}")
    if "color" in data and data["color"] and not re.fullmatch(r"#[0-9a-fA-F]{6}", data["color"]):
        raise HTTPException(422, "color must be like #2563eb")
    if data.get("hero_image_id"):
        m = db.get(Media, data["hero_image_id"])
        if not m or (user.role == "user" and m.owner_id != user.id):
            raise HTTPException(404, "Hero image not found")
    if "source_lang" in data:
        sl = _check_source_lang(data["source_lang"])
        if sl:
            s.source_lang = sl
        data.pop("source_lang", None)
    _apply_manual_translations(s, data)
    for k, v in data.items():
        setattr(s, k, v)
    db.commit(); db.refresh(s)
    _autofill_translations(db, s)
    db.refresh(s)
    republished = False
    if s.status == "published":  # editor saves go live immediately
        write_published(s)
        republished = True
    out = site_out(s)
    out["republished"] = republished
    return out


# ---------- media library (Step 2) ----------
ALLOWED_MEDIA = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                 ".webp": "image/webp", ".gif": "image/gif"}


def media_out(m: Media):
    return {"id": m.id, "original_name": m.original_name, "content_type": m.content_type,
            "size_bytes": m.size_bytes, "url": f"/media/{m.id}", "owner_id": m.owner_id}


@app.post("/api/media")
async def upload_media(file: UploadFile = File(...), db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_MEDIA:
        raise HTTPException(422, f"Only images allowed: {sorted(ALLOWED_MEDIA)}")
    content = await file.read()
    if len(content) > config.MAX_MEDIA_BYTES:
        raise HTTPException(413, "File too large")
    if not content:
        raise HTTPException(422, "Empty file")
    stored = f"{user.id}_{uuid.uuid4().hex}{ext}"
    dest_dir = config.MEDIA_DIR / str(user.id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / stored).write_bytes(content)
    m = Media(owner_id=user.id, stored_name=stored, original_name=file.filename or stored,
              content_type=ALLOWED_MEDIA[ext], size_bytes=len(content))
    db.add(m); db.commit(); db.refresh(m)
    return media_out(m)


@app.get("/api/media")
def list_media(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Media)
    if user.role == "user":
        q = q.filter(Media.owner_id == user.id)
    return [media_out(m) for m in q.order_by(Media.id.desc()).all()]


@app.get("/media/{media_id}")
def serve_media(media_id: int, db: Session = Depends(get_db)):
    m = db.get(Media, media_id)
    if not m:
        raise HTTPException(404, "Media not found")
    f = config.MEDIA_DIR / str(m.owner_id) / m.stored_name
    if not f.exists():
        raise HTTPException(404, "Media file missing")
    return FileResponse(f, media_type=m.content_type)


@app.delete("/api/media/{media_id}")
def delete_media(media_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    m = db.get(Media, media_id)
    if not m or (user.role == "user" and m.owner_id != user.id):
        raise HTTPException(404, "Media not found")
    f = config.MEDIA_DIR / str(m.owner_id) / m.stored_name
    if f.exists():
        f.unlink()
    # clear hero references so published pages don't break
    for s in db.query(Site).filter(Site.hero_image_id == m.id).all():
        s.hero_image_id = None
        if s.status == "published":
            write_published(s)
    db.delete(m); db.commit()
    return {"deleted": media_id}


# ---------- admin panel (Step 2) ----------
@app.get("/api/admin/dashboard")
def admin_dashboard(db: Session = Depends(get_db),
                    admin: User = Depends(require_role("admin", "super_admin"))):
    verified = db.query(PaymentOrder).filter(PaymentOrder.status == "verified").all()
    return {"users": db.query(User).count(),
            "employees": db.query(User).filter(User.role == "employee").count(),
            "sites": db.query(Site).count(),
            "published_sites": db.query(Site).filter(Site.status == "published").count(),
            "open_tickets": db.query(Ticket).filter(Ticket.status == "open").count(),
            "pending_payments": db.query(PaymentOrder).filter(PaymentOrder.status == "pending").count(),
            "verified_revenue_bdt": sum(o.amount_bdt for o in verified)}


@app.get("/api/admin/sites")
def admin_sites(db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    return [site_out(s) for s in db.query(Site).order_by(Site.id.desc()).all()]


@app.post("/api/admin/sites/{site_id}/suspend")
def suspend_site(site_id: int, db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    s = db.get(Site, site_id)
    if not s:
        raise HTTPException(404, "Site not found")
    s.status = "suspended"; db.commit(); db.refresh(s)
    return site_out(s)


@app.post("/api/admin/sites/{site_id}/unsuspend")
def unsuspend_site(site_id: int, db: Session = Depends(get_db),
                   admin: User = Depends(require_role("admin", "super_admin"))):
    s = db.get(Site, site_id)
    if not s:
        raise HTTPException(404, "Site not found")
    s.status = "draft"; db.commit(); db.refresh(s)
    return site_out(s)


@app.patch("/api/admin/users/{user_id}")
def update_user(user_id: int, body: UserUpdateIn, db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    data = body.model_dump(exclude_unset=True)
    if "role" in data:
        if admin.role != "super_admin":
            raise HTTPException(403, "Only super_admin can change roles")
        if data["role"] not in ROLES:
            raise HTTPException(422, "Unknown role")
        u.role = data["role"]
    if "status" in data:
        if data["status"] not in {"active", "suspended"}:
            raise HTTPException(422, "status must be active|suspended")
        u.status = data["status"]
    if "plan_id" in data and data["plan_id"] is not None:
        if not db.get(Plan, data["plan_id"]):
            raise HTTPException(404, "Plan not found")
        u.plan_id = data["plan_id"]
    db.commit(); db.refresh(u)
    return user_out(u)


@app.get("/api/admin/payments")
def admin_payments(db: Session = Depends(get_db),
                   admin: User = Depends(require_role("admin", "super_admin"))):
    out = []
    for o in db.query(PaymentOrder).order_by(PaymentOrder.id.desc()).all():
        u = db.get(User, o.user_id)
        p = db.get(Plan, o.plan_id)
        out.append({"id": o.id, "user_id": o.user_id, "user_email": u.email if u else None,
                    "plan": p.name if p else None, "amount_bdt": o.amount_bdt,
                    "method": o.method, "txn_id": o.txn_id, "status": o.status})
    return out


@app.post("/api/admin/employees")
def create_employee(body: EmployeeCreateIn, db: Session = Depends(get_db),
                    admin: User = Depends(require_role("admin", "super_admin"))):
    email = body.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "Email already registered")
    free = db.query(Plan).filter(Plan.name == "Free").first()
    u = User(name=body.name, email=email, hashed_password=hash_password(body.password),
             role="employee", plan_id=free.id if free else None)
    db.add(u); db.commit(); db.refresh(u)
    return user_out(u)


# ---------- ticket replies: employee ↔ user (Step 2) ----------
def reply_out(r: TicketReply):
    return {"id": r.id, "ticket_id": r.ticket_id, "author_id": r.author_id,
            "author_role": r.author_role, "message": r.message}


@app.get("/api/tickets/{ticket_id}/replies")
def list_replies(ticket_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    t = db.get(Ticket, ticket_id)
    if not t or (user.role == "user" and t.user_id != user.id):
        raise HTTPException(404, "Ticket not found")
    return [reply_out(r) for r in db.query(TicketReply).filter(
        TicketReply.ticket_id == ticket_id).order_by(TicketReply.id).all()]


@app.post("/api/tickets/{ticket_id}/replies")
def add_reply(ticket_id: int, body: ReplyIn, db: Session = Depends(get_db),
              staff: User = Depends(require_role("employee", "admin", "super_admin"))):
    t = db.get(Ticket, ticket_id)
    if not t:
        raise HTTPException(404, "Ticket not found")
    r = TicketReply(ticket_id=t.id, author_id=staff.id, author_role=staff.role, message=body.message)
    db.add(r); db.commit(); db.refresh(r)
    return reply_out(r)


@app.post("/api/tickets/{ticket_id}/close")
def close_ticket(ticket_id: int, db: Session = Depends(get_db),
                 staff: User = Depends(require_role("employee", "admin", "super_admin"))):
    t = db.get(Ticket, ticket_id)
    if not t:
        raise HTTPException(404, "Ticket not found")
    t.status = "closed"; db.commit(); db.refresh(t)
    return {"id": t.id, "status": t.status}


@app.get("/api/employee/users")
def employee_users(db: Session = Depends(get_db),
                   emp: User = Depends(require_role("employee", "admin", "super_admin"))):
    return [{"id": u.id, "name": u.name, "email": u.email, "role": u.role,
             "status": u.status, "plan_id": u.plan_id}
            for u in db.query(User).order_by(User.id).all()]


# ---------- public contact form (Phase 4) ----------
class ContactIn(BaseModel):
    name: str = ""
    email: str = ""
    subject: str = ""
    message: str = ""
    website: str = ""  # honeypot: real users never fill this


_contact_hits: dict = {}  # ip -> [timestamps], in-memory rate limit (acceptable here)
_CONTACT_LIMIT = 5
_CONTACT_WINDOW = 600  # seconds


def _contact_rate_ok(ip: str) -> bool:
    now = time.time()
    hits = [t for t in _contact_hits.get(ip, []) if now - t < _CONTACT_WINDOW]
    _contact_hits[ip] = hits
    if len(hits) >= _CONTACT_LIMIT:
        return False
    hits.append(now)
    return True


@app.post("/api/contact")
def public_contact(body: ContactIn, request: Request, db: Session = Depends(get_db)):
    if (body.website or "").strip():
        # Honeypot tripped: pretend success, store nothing.
        return {"ok": True, "detail": "Message received. Thank you — we will reply soon."}
    ip = request.client.host if request.client else ""
    if not _contact_rate_ok(ip):
        raise HTTPException(429, "Too many messages. Please try again later.")
    name = (body.name or "").strip()
    email = (body.email or "").strip()
    message = (body.message or "").strip()
    if len(name) < 2 or len(name) > 120:
        raise HTTPException(422, "Please enter your name (2-120 characters).")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""):
        raise HTTPException(422, "Please enter a valid email address.")
    if len(message) < 10 or len(message) > 5000:
        raise HTTPException(422, "Message must be between 10 and 5000 characters.")
    msg = ContactMessage(name=name, email=email, subject=(body.subject or "")[:300],
                         message=message, ip_address=ip[:64], status="new")
    db.add(msg); db.commit()
    notify_to = config.SUPPORT_EMAIL or config.SMTP_FROM
    try:
        send_email(notify_to, f"New contact message from {name}",
                   f"From: {name} <{email}>\n\n{message}")
    except Exception:
        pass
    return {"ok": True, "detail": "Message received. Thank you — we will reply soon."}


def contact_out(m: ContactMessage):
    return {"id": m.id, "name": m.name, "email": m.email, "subject": m.subject,
            "message": m.message, "status": m.status,
            "created_at": m.created_at.isoformat() if m.created_at else None}


@app.get("/api/admin/contact-messages")
def admin_contact_messages(db: Session = Depends(get_db),
                           admin: User = Depends(require_role("admin", "super_admin"))):
    return [contact_out(m) for m in db.query(ContactMessage).order_by(ContactMessage.id.desc()).all()]


@app.post("/api/admin/contact-messages/{message_id}/read")
def admin_contact_read(message_id: int, db: Session = Depends(get_db),
                       admin: User = Depends(require_role("admin", "super_admin"))):
    m = db.get(ContactMessage, message_id)
    if not m:
        raise HTTPException(404, "Message not found")
    m.status = "read"; db.commit(); db.refresh(m)
    return contact_out(m)


# ---------- frontend (static pages) ----------
def _resolve_frontend() -> Path:
    # Local dev: <project>/backend/app/main.py -> parents[2] == <project>
    local = Path(__file__).resolve().parents[2] / "frontend"
    if local.exists():
        return local
    # Docker: /app/app/main.py -> parents[1] == /app, frontend at /app/frontend
    docker = Path(__file__).resolve().parents[1] / "frontend"
    if docker.exists():
        return docker
    # Fallback: cwd-relative
    cwd = Path.cwd() / "frontend"
    return cwd


_frontend = _resolve_frontend()

_assets = _frontend / "assets"
if _assets.exists():
    app.mount("/assets", StaticFiles(directory=str(_assets)), name="assets")


def _html_page(request: Request, relpath: str, status_code: int = 200) -> HTMLResponse:
    """Serve an HTML file with server-side language negotiation + injection."""
    path = _frontend / relpath
    if not path.exists():
        return HTMLResponse("Not found", status_code=404)
    lang = pick_lang(request)
    text = path.read_text(encoding="utf-8")
    # Company identity from config (never invented): {{COMPANY_NAME}} etc.
    from datetime import date as _date

    text = (
        text.replace("{{COMPANY_NAME}}", _html.escape(config.COMPANY_NAME))
        .replace("{{COMPANY_ADDRESS}}", _html.escape(config.COMPANY_ADDRESS))
        .replace("{{SUPPORT_EMAIL}}", _html.escape(config.SUPPORT_EMAIL))
        .replace("{{SUPPORT_PHONE}}", _html.escape(config.SUPPORT_PHONE))
        .replace("{{YEAR}}", str(_date.today().year))
    )
    # Social icons render only when the env URL is set; never invented.
    for _token, _url in (
        ("SOCIAL_FACEBOOK", config.SOCIAL_FACEBOOK),
        ("SOCIAL_X", config.SOCIAL_X),
        ("SOCIAL_LINKEDIN", config.SOCIAL_LINKEDIN),
        ("SOCIAL_YOUTUBE", config.SOCIAL_YOUTUBE),
        ("SOCIAL_INSTAGRAM", config.SOCIAL_INSTAGRAM),
    ):
        _pat = r'<a[^>]*href="\{\{' + _token + r'\}\}"[^>]*>.*?</a>'
        if _url:
            text = text.replace("{{" + _token + "}}", _html.escape(_url, quote=True))
        else:
            text = re.sub(_pat, "", text, flags=re.DOTALL)
    # Hide company contact rows whose env value is not configured.
    for _field, _val in (("email", config.SUPPORT_EMAIL), ("phone", config.SUPPORT_PHONE),
                         ("address", config.COMPANY_ADDRESS)):
        if not (_val or "").strip():
            text = re.sub(
                r'<p[^>]*class="[^"]*company-field[^"]*"[^>]*data-field="' + _field + r'"[^>]*>.*?</p>',
                "", text, flags=re.DOTALL,
            )
    if not config.SHOW_LANG_SWITCH:
        text = re.sub(
            r'<(span|p)[^>]*class="[^"]*lang-switch[^"]*"[^>]*>.*?</\1>',
            "", text, flags=re.DOTALL,
        )
    text = inject_i18n(text, lang, load_dictionary(_frontend, lang))
    resp = HTMLResponse(text, status_code=status_code, headers=lang_headers())
    if wants_cookie(request, lang):
        resp.set_cookie(COOKIE_NAME, lang, max_age=365 * 24 * 3600, samesite="lax")
    return resp


@app.exception_handler(StarletteHTTPException)
async def _http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and not request.url.path.startswith("/api/") \
            and not request.url.path.startswith("/site/") \
            and not request.url.path.startswith("/media/"):
        return _html_page(request, "pages/404.html", status_code=404)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.get("/")
def landing_page(request: Request):
    landing = _frontend / "landing.html"
    if landing.exists():
        return _html_page(request, "landing.html")
    return _html_page(request, "index.html")


@app.get("/landing")
def landing_page_alias(request: Request):
    return landing_page(request)


@app.get("/app")
def app_page(request: Request):
    return _html_page(request, "index.html")


for _page in ("about", "contact", "terms", "privacy", "refund", "cookies"):
    def _make_page(name=_page):
        def _page_route(request: Request):
            return _html_page(request, f"pages/{name}.html")
        return _page_route

    app.get(f"/{_page}")(_make_page())
