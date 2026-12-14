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
from ..models import AuditLog, ContactMessage, PaymentOrder, Plan, Site, Ticket, User, utcnow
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
def admin_users(db: Session = Depends(get_db), admin: User = Depends(require_role("admin", "super_admin"))):
    return [user_out(u) for u in db.query(User).all()]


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
                    admin: User = Depends(require_role("admin", "super_admin"))):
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
    log_event(db, admin.id, "user.updated", "user", u.id, request=request, meta={"changes": list(data.keys())})
    db.commit(); db.refresh(u)
    return user_out(u)


@router.get("/api/admin/payments")
def admin_payments(db: Session = Depends(get_db), admin: User = Depends(require_role("admin", "super_admin"))):
    out = []
    for o in db.query(PaymentOrder).order_by(PaymentOrder.id.desc()).all():
        u = db.get(User, o.user_id)
        p = db.get(Plan, o.plan_id)
        out.append({"id": o.id, "user_id": o.user_id, "user_email": u.email if u else None,
                    "plan": p.name if p else None, "amount_bdt": o.amount_bdt,
                    "method": o.method, "txn_id": o.txn_id, "status": o.status})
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
                admin: User = Depends(require_role("admin", "super_admin"))):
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
                       admin: User = Depends(require_role("admin", "super_admin"))):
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
                         admin: User = Depends(require_role("admin", "super_admin"))):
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
                           admin: User = Depends(require_role("admin", "super_admin"))):
    return [contact_out(m) for m in db.query(ContactMessage).order_by(ContactMessage.id.desc()).all()]


@router.post("/api/admin/contact-messages/{message_id}/read")
def admin_contact_read(message_id: int, db: Session = Depends(get_db),
                       admin: User = Depends(require_role("admin", "super_admin"))):
    m = db.get(ContactMessage, message_id)
    if not m:
        raise HTTPException(404, "Message not found")
    m.status = "read"; db.commit(); db.refresh(m)
    return contact_out(m)
