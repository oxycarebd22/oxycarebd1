"""Tickets v2 (Wave 3.8): statuses, user replies, internal notes, assignee,
SLA first-response, canned replies, reopen window, notifications."""
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db, require_role
from ..errors import ApiError
from ..models import CannedReply, Ticket, TicketReply, User, utcnow
from ..pagination import envelope_or_list
from ..schemas import ReplyIn, TicketIn
from ..services.notify import notify
from ..services.out import reply_out

router = APIRouter()
STAFF = ("employee", "regional_manager", "content_editor", "admin", "super_admin")
CATEGORIES = {"billing", "technical", "other"}
PRIORITIES = {"low", "normal", "high", "urgent"}


def _outbox(request):
    return getattr(request.app.state, "dev_outbox", None) if request else None


def ticket_out(t: Ticket) -> dict:
    return {"id": t.id, "user_id": t.user_id, "subject": t.subject, "message": t.message,
            "status": t.status, "category": getattr(t, "category", "other") or "other",
            "priority": getattr(t, "priority", "normal") or "normal",
            "assignee_id": getattr(t, "assignee_id", None),
            "first_response_at": t.first_response_at.isoformat() if getattr(t, "first_response_at", None) else None,
            "resolved_at": t.resolved_at.isoformat() if getattr(t, "resolved_at", None) else None,
            "created_at": t.created_at.isoformat() if t.created_at else None}


def _get_visible(ticket_id, db, user) -> Ticket:
    t = db.get(Ticket, ticket_id)
    if not t or (user.role == "user" and t.user_id != user.id):
        raise HTTPException(404, "Ticket not found")
    return t


@router.post("/api/tickets")
def create_ticket(body: TicketIn, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    cat = (body.category or "other").lower()
    pri = (body.priority or "normal").lower()
    if cat not in CATEGORIES:
        raise ApiError(422, "Unknown category", code="unknown_category")
    if pri not in PRIORITIES:
        raise ApiError(422, "Unknown priority", code="unknown_priority")
    t = Ticket(user_id=user.id, subject=body.subject, message=body.message, status="open",
               category=cat, priority=pri)
    db.add(t)
    db.flush()

    staff_targets = db.query(User).filter(User.role.in_(STAFF)).all()
    for staff in staff_targets:
        notify(db, staff.id, "ticket_created", {"ticket_id": t.id, "subject": t.subject},
               dedupe_key=f"ticket_created:{t.id}:{staff.id}", outbox=_outbox(request), email=False)
    db.commit(); db.refresh(t)
    return ticket_out(t)


@router.get("/api/tickets")
def list_tickets(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Ticket)
    if user.role == "user":
        q = q.filter(Ticket.user_id == user.id)
    status = request.query_params.get("status")
    if status:
        q = q.filter(Ticket.status == status)
    category = request.query_params.get("category")
    if category:
        q = q.filter(Ticket.category == category)
    priority = request.query_params.get("priority")
    if priority:
        q = q.filter(Ticket.priority == priority)
    assignee = request.query_params.get("assignee_id")
    if assignee:
        q = q.filter(Ticket.assignee_id == int(assignee))
    if assignee == "me":
        q = q.filter(Ticket.assignee_id == user.id)
    qq = request.query_params.get("q")
    if qq:
        q = q.filter(Ticket.subject.like(f"%{qq}%"))
    rows = q.order_by(Ticket.id.desc()).all()
    return envelope_or_list(request, [ticket_out(t) for t in rows])


@router.get("/api/tickets/{ticket_id}/replies")
def list_replies(ticket_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    t = _get_visible(ticket_id, db, user)
    q = db.query(TicketReply).filter(TicketReply.ticket_id == t.id)
    if user.role == "user":
        q = q.filter(TicketReply.is_internal.is_(False))
    return [reply_out(r) for r in q.order_by(TicketReply.id).all()]


@router.post("/api/tickets/{ticket_id}/replies")
def add_reply(ticket_id: int, body: ReplyIn, request: Request, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    t = _get_visible(ticket_id, db, user)
    is_staff = user.role in STAFF
    internal = bool(body.is_internal and is_staff)
    if t.status in ("resolved", "closed") and not is_staff:
        raise ApiError(409, "Ticket is closed", code="ticket_closed")
    r = TicketReply(ticket_id=t.id, author_id=user.id, author_role=user.role,
                    message=body.message, is_internal=internal)
    db.add(r)
    if not internal:
        if t.first_response_at is None and is_staff:
            t.first_response_at = utcnow()
        if is_staff:
            if t.status == "open":
                t.status = "pending"  # waiting on user
            notify(db, t.user_id, "ticket_replied", {"ticket_id": t.id, "status": t.status},
                   dedupe_key=f"ticket_replied:{r.id}", outbox=_outbox(request))
        else:
            # user reply flips a pending ticket back to open
            if t.status == "pending":
                t.status = "open"
            targets = [a for a in ([t.assignee_id] if t.assignee_id else [])] or \
                      [u.id for u in db.query(User).filter(User.role.in_(STAFF)).all()]
            for uid in targets:
                notify(db, uid, "ticket_replied", {"ticket_id": t.id, "status": t.status},
                       dedupe_key=f"ticket_replied:{r.id}:{uid}", outbox=_outbox(request), email=False)
    db.commit(); db.refresh(r)
    return reply_out(r)


@router.post("/api/tickets/{ticket_id}/close")
def close_ticket(ticket_id: int, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    t = _get_visible(ticket_id, db, user)
    if user.role == "user" and t.user_id != user.id:
        raise HTTPException(404, "Ticket not found")
    t.status = "closed"
    t.resolved_at = t.resolved_at or utcnow()
    notify(db, t.user_id, "ticket_status_changed", {"ticket_id": t.id, "status": "closed"},
           dedupe_key=f"ticket_status:{t.id}:closed:{utcnow().isoformat()}", outbox=_outbox(request))
    db.commit(); db.refresh(t)
    return ticket_out(t)


@router.post("/api/tickets/{ticket_id}/resolve")
def resolve_ticket(ticket_id: int, request: Request, db: Session = Depends(get_db),
                   staff: User = Depends(require_role(*STAFF))):
    t = db.get(Ticket, ticket_id)
    if not t:
        raise HTTPException(404, "Ticket not found")
    t.status = "resolved"
    t.resolved_at = utcnow()
    notify(db, t.user_id, "ticket_status_changed", {"ticket_id": t.id, "status": "resolved"},
           dedupe_key=f"ticket_status:{t.id}:resolved:{t.resolved_at.isoformat()}", outbox=_outbox(request))
    db.commit(); db.refresh(t)
    return ticket_out(t)


@router.post("/api/tickets/{ticket_id}/reopen")
def reopen_ticket(ticket_id: int, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    t = _get_visible(ticket_id, db, user)
    if t.status not in ("resolved", "closed"):
        raise ApiError(409, "Ticket is not resolved", code="ticket_not_resolved")
    resolved = t.resolved_at
    if resolved is not None:
        if resolved.tzinfo is None:
            resolved = resolved.replace(tzinfo=timezone.utc)
        if utcnow() - resolved > timedelta(days=14):
            raise ApiError(403, "Reopen window has expired", code="reopen_expired")
    t.status = "open"
    t.resolved_at = None
    db.commit(); db.refresh(t)
    return ticket_out(t)


class AssignIn(BaseModel):
    assignee_id: int


@router.post("/api/tickets/{ticket_id}/assign")
def assign_ticket(ticket_id: int, body: AssignIn, db: Session = Depends(get_db),
                  staff: User = Depends(require_role(*STAFF))):
    t = db.get(Ticket, ticket_id)
    if not t:
        raise HTTPException(404, "Ticket not found")
    target = db.get(User, body.assignee_id)
    if not target or target.role not in STAFF:
        raise ApiError(422, "Assignee must be a staff member", code="invalid_assignee")
    t.assignee_id = body.assignee_id
    db.commit(); db.refresh(t)
    return ticket_out(t)


class CannedIn(BaseModel):
    title: str
    body: str
    is_active: bool = True


@router.get("/api/canned-replies")
def list_canned(db: Session = Depends(get_db), user: User = Depends(require_role(*STAFF))):
    return [{"id": c.id, "title": c.title, "body": c.body, "is_active": bool(c.is_active)}
            for c in db.query(CannedReply).filter(CannedReply.is_active.is_(True)).order_by(CannedReply.id).all()]


@router.post("/api/admin/canned-replies")
def create_canned(body: CannedIn, db: Session = Depends(get_db),
                  admin: User = Depends(require_role("admin", "super_admin"))):
    c = CannedReply(title=body.title[:160], body=body.body, is_active=body.is_active)
    db.add(c); db.commit(); db.refresh(c)
    return {"id": c.id, "title": c.title, "body": c.body, "is_active": bool(c.is_active)}


@router.put("/api/admin/canned-replies/{canned_id}")
def update_canned(canned_id: int, body: CannedIn, db: Session = Depends(get_db),
                  admin: User = Depends(require_role("admin", "super_admin"))):
    c = db.get(CannedReply, canned_id)
    if not c:
        raise HTTPException(404, "Canned reply not found")
    c.title = body.title[:160]
    c.body = body.body
    c.is_active = body.is_active
    c.updated_at = utcnow()
    db.commit(); db.refresh(c)
    return {"id": c.id, "title": c.title, "body": c.body, "is_active": bool(c.is_active)}


@router.delete("/api/admin/canned-replies/{canned_id}")
def delete_canned(canned_id: int, db: Session = Depends(get_db),
                  admin: User = Depends(require_role("admin", "super_admin"))):
    c = db.get(CannedReply, canned_id)
    if not c:
        raise HTTPException(404, "Canned reply not found")
    db.delete(c); db.commit()
    return {"deleted": canned_id}
