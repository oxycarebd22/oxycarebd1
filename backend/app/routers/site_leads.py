"""Site-owner inbox for appointment/waitlist lead submissions.

Public submissions arrive via POST /api/public/sites/{subdomain}/leads
(routers/public.py) into contact_messages with site_id/kind set. This router
is the owner/member side: list, status update, CSV export (editor+ roles,
M7 membership-aware). Platform contact messages (site_id NULL) never appear
here.
"""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import ContactMessage, User
from ..services.members import get_accessible_site, require_site_role
from ..services.notify import log_activity

router = APIRouter()

LEAD_KINDS = ("appointment", "waitlist")
LEAD_STATUSES = ("new", "read", "done")


def lead_out(m: ContactMessage) -> dict:
    return {
        "id": m.id, "site_id": m.site_id, "kind": m.kind,
        "name": m.name, "email": m.email, "phone": m.phone,
        "preferred_at": m.preferred_at, "message": m.message,
        "status": m.status,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


def _owned_site(db: Session, site_id: int, user: User):
    """404 for non-members, 403 below editor (M7 semantics)."""
    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, "editor")
    return site


class LeadStatusIn(BaseModel):
    status: str = ""


@router.get("/api/sites/{site_id}/messages")
def list_site_messages(request: Request, site_id: int, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    _owned_site(db, site_id, user)
    q = db.query(ContactMessage).filter(ContactMessage.site_id == site_id)
    kind = (request.query_params.get("kind") or "").strip()
    if kind in LEAD_KINDS:
        q = q.filter(ContactMessage.kind == kind)
    status = (request.query_params.get("status") or "").strip()
    if status in LEAD_STATUSES:
        q = q.filter(ContactMessage.status == status)
    rows = q.order_by(ContactMessage.id.desc()).limit(200).all()
    return [lead_out(m) for m in rows]


@router.patch("/api/sites/{site_id}/messages/{message_id}")
def update_site_message(message_id: int, body: LeadStatusIn, site_id: int,
                        db: Session = Depends(get_db),
                        user: User = Depends(get_current_user)):
    _owned_site(db, site_id, user)
    if (body.status or "").strip() not in LEAD_STATUSES:
        raise HTTPException(422, f"status must be one of {list(LEAD_STATUSES)}")
    m = db.get(ContactMessage, message_id)
    if not m or m.site_id != site_id:
        raise HTTPException(404, "Message not found")
    m.status = body.status.strip()
    db.commit()
    db.refresh(m)
    return lead_out(m)


@router.get("/api/sites/{site_id}/messages/export.csv")
def export_site_messages(request: Request, site_id: int, db: Session = Depends(get_db),
                         user: User = Depends(get_current_user)):
    _owned_site(db, site_id, user)
    from .admin import csv_safe

    q = db.query(ContactMessage).filter(ContactMessage.site_id == site_id)
    kind = (request.query_params.get("kind") or "").strip()
    if kind in LEAD_KINDS:
        q = q.filter(ContactMessage.kind == kind)
    rows = q.order_by(ContactMessage.id.asc()).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "kind", "name", "email", "phone", "preferred_at",
                "message", "status", "created_at"])
    for m in rows:
        created = m.created_at.isoformat() if m.created_at else ""
        w.writerow([csv_safe(v) for v in (
            m.id, m.kind, m.name, m.email, m.phone, m.preferred_at,
            m.message, m.status, created)])
    log_activity(db, user.id, "export.leads_csv", {"site_id": site_id, "kind": kind or "all"})
    db.commit()
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")
