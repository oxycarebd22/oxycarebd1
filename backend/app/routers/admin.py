from fastapi import APIRouter

router = APIRouter()

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from ..deps import get_db, require_role
from ..models import ContactMessage, PaymentOrder, Plan, Site, Ticket, User
from ..schemas import ROLES, EmployeeCreateIn, UserUpdateIn
from ..security import hash_password
from ..services.out import contact_out, site_out, user_out


@router.get("/api/admin/users")
def admin_users(db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    return [user_out(u) for u in db.query(User).all()]


@router.get("/api/employee/dashboard")
def employee_dashboard(db: Session = Depends(get_db),
                       emp: User = Depends(require_role("employee", "admin", "super_admin"))):
    return {"users": db.query(User).count(), "sites": db.query(Site).count(),
            "published_sites": db.query(Site).filter(Site.status == "published").count(),
            "open_tickets": db.query(Ticket).filter(Ticket.status == "open").count(),
            "pending_payments": db.query(PaymentOrder).filter(PaymentOrder.status == "pending").count()}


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
def admin_sites(db: Session = Depends(get_db),
                admin: User = Depends(require_role("admin", "super_admin"))):
    return [site_out(s) for s in db.query(Site).order_by(Site.id.desc()).all()]


@router.post("/api/admin/sites/{site_id}/suspend")
def suspend_site(site_id: int, db: Session = Depends(get_db),
                 admin: User = Depends(require_role("admin", "super_admin"))):
    s = db.get(Site, site_id)
    if not s:
        raise HTTPException(404, "Site not found")
    s.status = "suspended"; db.commit(); db.refresh(s)
    return site_out(s)


@router.post("/api/admin/sites/{site_id}/unsuspend")
def unsuspend_site(site_id: int, db: Session = Depends(get_db),
                   admin: User = Depends(require_role("admin", "super_admin"))):
    s = db.get(Site, site_id)
    if not s:
        raise HTTPException(404, "Site not found")
    s.status = "draft"; db.commit(); db.refresh(s)
    return site_out(s)


@router.patch("/api/admin/users/{user_id}")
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


@router.get("/api/admin/payments")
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


@router.post("/api/admin/employees")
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
