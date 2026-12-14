from fastapi import APIRouter

router = APIRouter()

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db, require_role
from ..models import Ticket, TicketReply, User
from ..schemas import ReplyIn, TicketIn
from ..services.out import reply_out


@router.post("/api/tickets")
def create_ticket(body: TicketIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    t = Ticket(user_id=user.id, subject=body.subject, message=body.message)
    db.add(t); db.commit(); db.refresh(t)
    return {"id": t.id, "subject": t.subject, "status": t.status}


@router.get("/api/tickets")
def list_tickets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Ticket)
    if user.role == "user":
        q = q.filter(Ticket.user_id == user.id)
    return [{"id": t.id, "subject": t.subject, "status": t.status, "user_id": t.user_id} for t in q.all()]


@router.get("/api/tickets/{ticket_id}/replies")
def list_replies(ticket_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    t = db.get(Ticket, ticket_id)
    if not t or (user.role == "user" and t.user_id != user.id):
        raise HTTPException(404, "Ticket not found")
    return [reply_out(r) for r in db.query(TicketReply).filter(
        TicketReply.ticket_id == ticket_id).order_by(TicketReply.id).all()]


@router.post("/api/tickets/{ticket_id}/replies")
def add_reply(ticket_id: int, body: ReplyIn, db: Session = Depends(get_db),
              staff: User = Depends(require_role("employee", "admin", "super_admin"))):
    t = db.get(Ticket, ticket_id)
    if not t:
        raise HTTPException(404, "Ticket not found")
    r = TicketReply(ticket_id=t.id, author_id=staff.id, author_role=staff.role, message=body.message)
    db.add(r); db.commit(); db.refresh(r)
    return reply_out(r)


@router.post("/api/tickets/{ticket_id}/close")
def close_ticket(ticket_id: int, db: Session = Depends(get_db),
                 staff: User = Depends(require_role("employee", "admin", "super_admin"))):
    t = db.get(Ticket, ticket_id)
    if not t:
        raise HTTPException(404, "Ticket not found")
    t.status = "closed"; db.commit(); db.refresh(t)
    return {"id": t.id, "status": t.status}
