"""Admin + employee endpoints (Wave 2 protections/audit; Wave 5 expands)."""
import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..deps import get_db, require_fresh_auth, require_role
from ..errors import ApiError
from ..models import AuditLog, ContactMessage, PaymentOrder, Plan, Site, Subscription, Ticket, User, utcnow
from ..schemas import ROLES, EmployeeCreateIn, UserUpdateIn
from ..security import hash_password
from ..services.out import contact_out, site_out, user_out
from ..services.publish import remove_published
from ..services.security_ops import log_event, password_policy_error

router = APIRouter()


def _active_super_admins(db) -> int:
    return db.query(User).filter(User.role == "super_admin", User.status == "active").count()


def csv_safe(value) -> str:
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


@router.get("/api/admin/users")
def admin_users(request: Request, db: Session = Depends(get_db),
                admin: User = Depends(require_role("regional_manager", "admin", "super_admin"))):
    from ..pagination import envelope_or_list

    q = db.query(User)
    search = request.query_params.get("q")
    if search:
        like = f"%{search}%"
        q = q.filter((User.email.like(like)) | (User.name.like(like)))
    role = request.query_params.get("role")
    if role:
        q = q.filter(User.role == role)
    status = request.query_params.get("status")
    if status:
        q = q.filter(User.status == status)
    plan_id = request.query_params.get("plan_id")
    if plan_id:
        q = q.filter(User.plan_id == int(plan_id))
    sort = request.query_params.get("sort", "id")
    order = request.query_params.get("order", "desc")
    col = {"id": User.id, "email": User.email, "name": User.name, "role": User.role,
           "status": User.status, "created_at": User.created_at}.get(sort, User.id)
    q = q.order_by(col.asc() if order == "asc" else col.desc())
    return envelope_or_list(request, [user_out(u) | {
        "created_at": u.created_at.isoformat() if getattr(u, "created_at", None) else None,
        "last_login_at": u.last_login_at.isoformat() if getattr(u, "last_login_at", None) else None,
    } for u in q.all()])


@router.get("/api/employee/dashboard")
def employee_dashboard(db: Session = Depends(get_db),
                       emp: User = Depends(require_role("employee", "admin", "super_admin"))):
    data = {"users": db.query(User).count(), "sites": db.query(Site).count(),
            "published_sites": db.query(Site).filter(Site.status == "published").count(),
            "open_tickets": db.query(Ticket).filter(Ticket.status == "open").count()}
    if emp.role != "employee":
        data["pending_payments"] = db.query(PaymentOrder).filter(PaymentOrder.status == "pending").count()
    return data


@router.get("/api/employee/users")
def employee_users(db: Session = Depends(get_db),
                   emp: User = Depends(require_role("employee", "admin", "super_admin"))):
    return [{"id": u.id, "name": u.name, "email": u.email, "role": u.role,
             "status": u.status, "plan_id": u.plan_id}
            for u in db.query(User).order_by(User.id).all()]


@router.get("/api/admin/dashboard")
def admin_dashboard(db: Session = Depends(get_db),
                    admin: User = Depends(require_role("regional_manager", "admin", "super_admin"))):
    verified = db.query(PaymentOrder).filter(PaymentOrder.status == "verified").all()
    return {"users": db.query(User).count(),
            "employees": db.query(User).filter(User.role == "employee").count(),
            "sites": db.query(Site).count(),
            "published_sites": db.query(Site).filter(Site.status == "published").count(),
            "open_tickets": db.query(Ticket).filter(Ticket.status == "open").count(),
            "pending_payments": db.query(PaymentOrder).filter(PaymentOrder.status == "pending").count(),
            "verified_revenue_bdt": sum(o.amount_bdt for o in verified)}


@router.get("/api/admin/sites")
def admin_sites(db: Session = Depends(get_db), admin: User = Depends(require_role("admin", "super_admin"))):
    return [site_out(s) for s in db.query(Site).order_by(Site.id.desc()).all()]


@router.post("/api/admin/sites/{site_id}/suspend")
def suspend_site(site_id: int, request: Request, db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    s = db.get(Site, site_id)
    if not s:
        raise HTTPException(404, "Site not found")
    s.status = "suspended"
    remove_published(s)
    log_event(db, admin.id, "site.suspended", "site", s.id, request=request)
    db.commit(); db.refresh(s)
    return site_out(s)


@router.post("/api/admin/sites/{site_id}/unsuspend")
def unsuspend_site(site_id: int, request: Request, db: Session = Depends(get_db),
                   admin: User = Depends(require_role("admin", "super_admin"))):
    s = db.get(Site, site_id)
    if not s:
        raise HTTPException(404, "Site not found")
    s.status = "draft"
    log_event(db, admin.id, "site.unsuspended", "site", s.id, request=request)
    db.commit(); db.refresh(s)
    return site_out(s)


@router.patch("/api/admin/users/{user_id}")
def update_user(user_id: int, body: UserUpdateIn, request: Request, db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    data = body.model_dump(exclude_unset=True)
    # Wave 2.8: self-protection + last-super-admin guard.
    if u.id == admin.id:
        if data.get("status") == "suspended":
            raise ApiError(403, "You cannot suspend yourself", code="cannot_suspend_self")
        if "role" in data and data["role"] != u.role:
            raise ApiError(403, "You cannot change your own role", code="cannot_demote_self")
    if u.role == "super_admin" and u.status == "active" and _active_super_admins(db) <= 1:
        if data.get("status") == "suspended" or ("role" in data and data["role"] != "super_admin"):
            raise ApiError(400, "The last active super admin cannot be removed", code="last_super_admin")
    if "role" in data:
        if admin.role != "super_admin":
            raise HTTPException(403, "Only super_admin can change roles")
        if data["role"] not in ROLES:
            raise HTTPException(422, "Unknown role")
        require_fresh_auth(request, admin)
        u.role = data["role"]
    if "status" in data:
        if data["status"] not in {"active", "suspended"}:
            raise HTTPException(422, "status must be active|suspended")
        u.status = data["status"]
    if "plan_id" in data and data["plan_id"] is not None:
        if not db.get(Plan, data["plan_id"]):
            raise HTTPException(404, "Plan not found")
        u.plan_id = data["plan_id"]
        sub = db.query(Subscription).filter(Subscription.user_id == u.id).first()
        if sub:
            sub.plan_id = data["plan_id"]
            sub.status = "active"
    log_event(db, admin.id, "user.updated", "user", u.id, request=request, meta={"changes": list(data.keys())})
    db.commit(); db.refresh(u)
    return user_out(u)


@router.get("/api/admin/payments")
def admin_payments(db: Session = Depends(get_db), admin: User = Depends(require_role("regional_manager", "admin", "super_admin"))):
    out = []
    for o in db.query(PaymentOrder).order_by(PaymentOrder.id.desc()).all():
        u = db.get(User, o.user_id)
        p = db.get(Plan, o.plan_id)
        out.append({"id": o.id, "user_id": o.user_id, "user_email": u.email if u else None,
                    "plan": p.name if p else None, "amount_bdt": o.amount_bdt,
                    "method": o.method, "txn_id": o.txn_id, "status": o.status,
                    "reject_reason": getattr(o, "reject_reason", "") or "",
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                    "verified_at": o.verified_at.isoformat() if getattr(o, "verified_at", None) else None})
    return out


@router.post("/api/admin/employees")
def create_employee(body: EmployeeCreateIn, request: Request, db: Session = Depends(get_db),
                    admin: User = Depends(require_role("admin", "super_admin"))):
    require_fresh_auth(request, admin)
    err = password_policy_error(body.password, body.email)
    if err:
        raise ApiError(422, err, code="weak_password")
    email = body.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "Email already registered")
    free = db.query(Plan).filter(Plan.name == "Free").first()
    u = User(name=body.name, email=email, hashed_password=hash_password(body.password),
             role="employee", plan_id=free.id if free else None, email_verified_at=utcnow())
    db.add(u)
    db.flush()
    log_event(db, admin.id, "employee.created", "user", u.id, request=request)
    db.commit(); db.refresh(u)
    return user_out(u)


# ---------- audit log (Wave 2.7; no update/delete endpoints) ----------
def _audit_out(r: AuditLog):
    try:
        meta = json.loads(r.meta or "{}")
    except Exception:
        meta = {}
    return {"id": r.id, "actor_id": r.actor_id, "action": r.action, "target_type": r.target_type,
            "target_id": r.target_id, "ip_prefix": r.ip_prefix, "meta": meta,
            "created_at": r.created_at.isoformat() if r.created_at else None}


@router.get("/api/admin/audit")
def admin_audit(request: Request, db: Session = Depends(get_db),
                admin: User = Depends(require_role("regional_manager", "admin", "super_admin"))):
    q = db.query(AuditLog)
    action = request.query_params.get("action")
    if action:
        q = q.filter(AuditLog.action == action)
    actor_id = request.query_params.get("actor_id")
    if actor_id:
        q = q.filter(AuditLog.actor_id == int(actor_id))
    target_type = request.query_params.get("target_type")
    if target_type:
        q = q.filter(AuditLog.target_type == target_type)
    total = q.count()
    try:
        page = max(1, int(request.query_params.get("page", "1")))
        page_size = max(1, min(100, int(request.query_params.get("page_size", "20"))))
    except ValueError:
        page, page_size = 1, 20
    rows = q.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [_audit_out(r) for r in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/api/admin/audit/export.csv")
def admin_audit_export(request: Request, db: Session = Depends(get_db),
                       admin: User = Depends(require_role("regional_manager", "admin", "super_admin"))):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "created_at", "actor_id", "action", "target_type", "target_id", "ip_prefix", "meta"])
    for r in db.query(AuditLog).order_by(AuditLog.id).all():
        w.writerow([r.id, r.created_at.isoformat() if r.created_at else "", r.actor_id or "",
                    csv_safe(r.action), csv_safe(r.target_type), csv_safe(r.target_id),
                    csv_safe(r.ip_prefix), csv_safe(r.meta)])
    log_event(db, admin.id, "audit.exported", "audit_logs", "", request=request)
    db.commit()
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")


class ContactStatusIn(BaseModel):
    status: str


@router.post("/api/admin/contact-messages/{message_id}/status")
def admin_contact_status(message_id: int, body: ContactStatusIn, request: Request,
                         db: Session = Depends(get_db),
                         admin: User = Depends(require_role("regional_manager", "content_editor", "admin", "super_admin"))):
    if body.status not in {"new", "read", "replied", "archived"}:
        raise ApiError(422, "Unknown contact status", code="invalid_status")
    m = db.get(ContactMessage, message_id)
    if not m:
        raise HTTPException(404, "Message not found")
    m.status = body.status
    log_event(db, admin.id, "contact.status_changed", "contact_message", m.id, request=request,
              meta={"status": body.status})
    db.commit(); db.refresh(m)
    return contact_out(m)


@router.get("/api/admin/contact-messages")
def admin_contact_messages(db: Session = Depends(get_db),
                           admin: User = Depends(require_role("regional_manager", "content_editor", "admin", "super_admin"))):
    return [contact_out(m) for m in db.query(ContactMessage).order_by(ContactMessage.id.desc()).all()]


@router.post("/api/admin/contact-messages/{message_id}/read")
def admin_contact_read(message_id: int, db: Session = Depends(get_db),
                       admin: User = Depends(require_role("regional_manager", "content_editor", "admin", "super_admin"))):
    m = db.get(ContactMessage, message_id)
    if not m:
        raise HTTPException(404, "Message not found")
    m.status = "read"; db.commit(); db.refresh(m)
    return contact_out(m)


# ---------- Wave 5: analytics, user detail, plans, reconciliation, system ----------
@router.get("/api/admin/analytics/overview")
def admin_analytics_overview(request: Request, db: Session = Depends(get_db),
                             admin: User = Depends(require_role("regional_manager", "admin", "super_admin"))):
    from ..services.dashboard import compute_overview

    return compute_overview(db, request.query_params.get("range", "30d"))


@router.get("/api/admin/users/{user_id}")
def admin_user_detail(user_id: int, db: Session = Depends(get_db),
                      admin: User = Depends(require_role("regional_manager", "admin", "super_admin"))):
    from ..models import Invoice, RefreshSession, Ticket
    from ..services.invoices import invoice_out
    from .tickets import ticket_out

    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    sessions = db.query(RefreshSession).filter(RefreshSession.user_id == u.id,
                                               RefreshSession.revoked_at.is_(None)).all()
    return {
        "profile": user_out(u) | {
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "last_login_at": u.last_login_at.isoformat() if getattr(u, "last_login_at", None) else None,
            "email_verified": getattr(u, "email_verified_at", None) is not None,
        },
        "sites": [site_out(s) for s in db.query(Site).filter(Site.owner_id == u.id).all()],
        "orders": [{"id": o.id, "plan_id": o.plan_id, "amount_bdt": o.amount_bdt, "method": o.method,
                    "txn_id": o.txn_id, "status": o.status,
                    "created_at": o.created_at.isoformat() if o.created_at else None}
                   for o in db.query(PaymentOrder).filter(PaymentOrder.user_id == u.id).order_by(PaymentOrder.id.desc()).all()],
        "invoices": [invoice_out(db, i) for i in db.query(Invoice).filter(Invoice.user_id == u.id).all()],
        "tickets": [ticket_out(t) for t in db.query(Ticket).filter(Ticket.user_id == u.id).all()],
        "sessions": [{"id": s.id, "created_at": s.created_at.isoformat() if s.created_at else None,
                      "ip_prefix": s.ip_prefix, "user_agent": s.user_agent} for s in sessions],
    }


@router.post("/api/admin/users/{user_id}/force-password-reset")
def force_password_reset(user_id: int, request: Request, db: Session = Depends(get_db),
                         admin: User = Depends(require_role("admin", "super_admin"))):
    from ..services.security_ops import create_auth_token

    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    _row, raw = create_auth_token(db, u, "reset_password")
    u.must_change_password = True
    log_event(db, admin.id, "user.force_password_reset", "user", u.id, request=request)
    db.commit()
    from .auth import _send_token_email

    _send_token_email(request, u, "reset_password", raw)
    return {"ok": True}


@router.get("/api/admin/users/{user_id}/sessions")
def admin_user_sessions(user_id: int, db: Session = Depends(get_db),
                        admin: User = Depends(require_role("admin", "super_admin"))):
    from ..models import RefreshSession

    rows = db.query(RefreshSession).filter(RefreshSession.user_id == user_id).order_by(RefreshSession.id.desc()).all()
    return [{"id": s.id, "created_at": s.created_at.isoformat() if s.created_at else None,
             "last_used_at": s.last_used_at.isoformat() if s.last_used_at else None,
             "ip_prefix": s.ip_prefix, "user_agent": s.user_agent,
             "revoked": s.revoked_at is not None} for s in rows]


@router.delete("/api/admin/users/{user_id}/sessions/{session_id}")
def admin_revoke_session(user_id: int, session_id: int, request: Request, db: Session = Depends(get_db),
                         admin: User = Depends(require_role("admin", "super_admin"))):
    from ..models import RefreshSession

    row = db.get(RefreshSession, session_id)
    if not row or row.user_id != user_id:
        raise HTTPException(404, "Session not found")
    row.revoked_at = utcnow()
    log_event(db, admin.id, "security.session_revoked_admin", "session", row.id, request=request,
              meta={"user_id": user_id})
    db.commit()
    return {"revoked": session_id}


class PlanUpdateIn(BaseModel):
    name: str | None = None
    price_bdt: int | None = None
    price_usd: int | None = None
    max_sites: int | None = None
    storage_mb: int | None = None
    custom_domain: str | None = None
    is_active: bool | None = None


@router.put("/api/admin/plans/{plan_id}")
def update_plan(plan_id: int, body: PlanUpdateIn, request: Request, db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    p = db.get(Plan, plan_id)
    if not p:
        raise HTTPException(404, "Plan not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    log_event(db, admin.id, "plan.updated", "plan", p.id, request=request,
              meta={"warning": "existing subscriptions keep their old price"})
    db.commit(); db.refresh(p)
    subs = db.query(User).filter(User.plan_id == p.id).count()
    return {"id": p.id, "name": p.name, "price_bdt": p.price_bdt, "price_usd": p.price_usd,
            "max_sites": p.max_sites, "storage_mb": p.storage_mb, "is_active": bool(p.is_active),
            "subscribers": subs}


@router.post("/api/admin/plans/{plan_id}/archive")
def archive_plan(plan_id: int, request: Request, db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    p = db.get(Plan, plan_id)
    if not p:
        raise HTTPException(404, "Plan not found")
    p.is_active = False
    log_event(db, admin.id, "plan.archived", "plan", p.id, request=request)
    db.commit()
    return {"id": p.id, "is_active": False}


@router.get("/api/admin/reconciliation")
def reconciliation(db: Session = Depends(get_db),
                   admin: User = Depends(require_role("regional_manager", "admin", "super_admin"))):
    from datetime import timedelta

    from ..models import Invoice, PaymentSession, Subscription, WebhookEvent
    from ..models import utcnow as _now

    cutoff = _now() - timedelta(hours=24)
    stale = [{"id": s.id, "user_id": s.user_id, "plan_id": s.plan_id, "gateway": s.gateway,
              "created_at": s.created_at.isoformat() if s.created_at else None}
             for s in db.query(PaymentSession).filter(PaymentSession.status == "initiated").all()
             if s.created_at is not None and s.created_at.replace(tzinfo=None) < cutoff.replace(tzinfo=None)]
    paid_no_sub = []
    for s in db.query(PaymentSession).filter(PaymentSession.status == "paid").all():
        has = db.query(Subscription).filter(Subscription.user_id == s.user_id,
                                            Subscription.plan_id == s.plan_id,
                                            Subscription.status == "active").first()
        if not has:
            paid_no_sub.append({"session_id": s.id, "user_id": s.user_id, "plan_id": s.plan_id})
    sub_no_inv = []
    for sub in db.query(Subscription).filter(Subscription.status == "active").all():
        has = db.query(Invoice).filter(Invoice.user_id == sub.user_id, Invoice.plan_id == sub.plan_id).first()
        if not has:
            sub_no_inv.append({"subscription_id": sub.id, "user_id": sub.user_id, "plan_id": sub.plan_id})
    webhooks = [{"id": e.id, "gateway": e.gateway, "event_id": e.event_id, "error": e.error}
                for e in db.query(WebhookEvent).filter((WebhookEvent.processed.is_(False)) | (WebhookEvent.error != "")).order_by(WebhookEvent.id.desc()).limit(50).all()]
    return {"stale_initiated_sessions": stale, "paid_without_subscription": paid_no_sub,
            "subscriptions_without_invoice": sub_no_inv, "webhook_problems": webhooks}


class NoteIn(BaseModel):
    note: str
    ref: str = ""


@router.post("/api/admin/reconciliation/note")
def reconciliation_note(body: NoteIn, request: Request, db: Session = Depends(get_db),
                        admin: User = Depends(require_role("admin", "super_admin"))):
    log_event(db, admin.id, "reconciliation.note", "reconciliation", body.ref, request=request,
              meta={"note": body.note[:1000]})
    db.commit()
    return {"ok": True}


def _git_commit() -> str:
    from pathlib import Path

    head = Path(__file__).resolve().parents[3] / ".git" / "HEAD"
    try:
        text = head.read_text(encoding="utf-8").strip()
        if text.startswith("ref:"):
            ref = head.parent / text[4:].strip()
            return ref.read_text(encoding="utf-8").strip()[:12] if ref.exists() else ""
        return text[:12]
    except Exception:
        return ""


@router.get("/api/admin/system")
def admin_system(request: Request, db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    import shutil
    import time as _time

    from .. import config
    from ..models import JobRun

    settings = getattr(request.app.state, "settings", None)
    t0 = _time.time()
    try:
        from sqlalchemy import text as _text

        db.execute(_text("SELECT 1"))
        db.commit()
        latency_ms = round((_time.time() - t0) * 1000, 1)
        db_ok_ = True
    except Exception:
        latency_ms = None
        db_ok_ = False
    publish_dir = config.PUBLISH_DIR
    try:
        usage = shutil.disk_usage(str(publish_dir)) if publish_dir.exists() else shutil.disk_usage(".")
        disk = {"free_bytes": usage.free, "used_bytes": usage.used, "total_bytes": usage.total}
    except Exception:
        disk = {}
    published_size = 0
    sites = db.query(Site).filter(Site.status == "published").all()
    for s in sites:
        d = publish_dir / s.subdomain
        if d.exists():
            published_size += sum(f.stat().st_size for f in d.iterdir() if f.is_file())
    last_runs = {}
    for name in ("expire_subscriptions", "expiry_warnings", "expire_payment_sessions",
                 "mark_webhook_processed", "purge_visitor_hashes", "purge_trash", "flush_analytics"):
        row = db.query(JobRun).filter(JobRun.job_name == name).order_by(JobRun.id.desc()).first()
        if row:
            last_runs[name] = {"status": row.status, "finished_at": row.finished_at.isoformat() if row.finished_at else None,
                               "error": row.error or ""}
    defaults_in_use = (config.JWT_SECRET == config.DEFAULT_JWT_SECRET
                       or config.BOOTSTRAP_ADMIN_PASSWORD == config.DEFAULT_ADMIN_PASSWORD)
    return {
        "database": {"connected": db_ok_, "latency_ms": latency_ms},
        "disk": disk,
        "published_sites": {"count": len(sites), "size_bytes": published_size},
        "scheduler": {"enabled": bool(getattr(settings, "scheduler_enabled", False)), "last_runs": last_runs},
        "smtp_configured": bool(config.SMTP_HOST),
        "gateways_configured": {
            "sslcommerz": bool(config.SSLCOMMERZ_STORE_ID and config.SSLCOMMERZ_STORE_PASSWORD),
            "stripe": bool(config.STRIPE_SECRET_KEY),
            "paddle": bool(config.PADDLE_VENDOR_ID and config.PADDLE_API_KEY),
        },
        "translation": {"provider": config.TRANSLATE_PROVIDER,
                        "configured": bool(config.TRANSLATE_API_URL and config.TRANSLATE_API_KEY)},
        "app_version": getattr(settings, "app_version", "2.0.0"),
        "git_commit": _git_commit(),
        "app_env": getattr(settings, "app_env", config.APP_ENV),
        "production_guard": {"defaults_in_use": defaults_in_use,
                             "would_refuse": bool(getattr(settings, "app_env", "") == "production" and defaults_in_use)},
    }


@router.post("/api/admin/system/test-email")
def admin_test_email(request: Request, db: Session = Depends(get_db),
                     admin: User = Depends(require_role("admin", "super_admin"))):
    from ..services.email import send_email

    lim = getattr(request.app.state, "rate_limiter", None)
    if lim is not None and not lim.hit(f"test-email:{admin.id}", 3, 3600):
        raise ApiError(429, "Too many test emails. Please try again later.", code="rate_limited")
    send_email(admin.email, "OxyCare BD test email", "Your SMTP configuration test succeeded.",
               outbox=getattr(request.app.state, "dev_outbox", None))
    log_event(db, admin.id, "system.test_email_sent", "user", admin.id, request=request)
    db.commit()
    return {"ok": True, "sent_to": admin.email}


@router.get("/api/admin/exports/users.csv")
def export_users_csv(request: Request, db: Session = Depends(get_db),
                     admin: User = Depends(require_role("admin", "super_admin"))):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "name", "email", "role", "status", "plan_id", "created_at"])
    for u in db.query(User).order_by(User.id).all():
        w.writerow([u.id, csv_safe(u.name), csv_safe(u.email), csv_safe(u.role), csv_safe(u.status),
                    u.plan_id or "", u.created_at.isoformat() if u.created_at else ""])
    log_event(db, admin.id, "export.users_csv", "export", "", request=request)
    db.commit()
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")


@router.get("/api/admin/exports/invoices.csv")
def export_invoices_csv(request: Request, db: Session = Depends(get_db),
                        admin: User = Depends(require_role("admin", "super_admin"))):
    from ..models import Invoice

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["number", "user_id", "plan_id", "amount_minor", "currency", "method", "gateway", "status", "issued_at"])
    for inv in db.query(Invoice).order_by(Invoice.id).all():
        w.writerow([csv_safe(inv.number), inv.user_id, inv.plan_id, inv.amount_minor, csv_safe(inv.currency),
                    csv_safe(inv.method), csv_safe(inv.gateway), csv_safe(inv.status),
                    inv.issued_at.isoformat() if inv.issued_at else ""])
    log_event(db, admin.id, "export.invoices_csv", "export", "", request=request)
    db.commit()
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")
