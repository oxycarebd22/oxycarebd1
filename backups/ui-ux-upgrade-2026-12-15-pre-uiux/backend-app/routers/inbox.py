"""Notifications, activity feed, announcements (Wave 3.4 / 3.9 / 3.10)."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db, require_role
from ..models import ActivityEvent, Announcement, Notification, User, utcnow
from ..services.notify import activity_out, notification_out

router = APIRouter()


def _page(request, total):
    try:
        page = max(1, int(request.query_params.get("page", "1")))
        page_size = max(1, min(100, int(request.query_params.get("page_size", "20"))))
    except ValueError:
        page, page_size = 1, 20
    return page, page_size, total


@router.get("/api/notifications")
def list_notifications(request: Request, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    q = db.query(Notification).filter(Notification.user_id == user.id)
    if request.query_params.get("unread") == "true":
        q = q.filter(Notification.read_at.is_(None))
    total = q.count()
    page, page_size, _ = _page(request, total)
    rows = q.order_by(Notification.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [notification_out(n) for n in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/api/notifications/unread-count")
def unread_count(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    count = db.query(Notification).filter(Notification.user_id == user.id,
                                          Notification.read_at.is_(None)).count()
    return {"count": count, "unread_count": count}


@router.post("/api/notifications/read-all")
def read_all(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Notification).filter(Notification.user_id == user.id,
                                         Notification.read_at.is_(None)).all()
    for r in rows:
        r.read_at = utcnow()
    db.commit()
    return {"read": len(rows)}


@router.post("/api/notifications/{notification_id}/read")
def read_one(notification_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Notification not found")
    n.read_at = utcnow()
    db.commit(); db.refresh(n)
    return notification_out(n)


@router.get("/api/me/activity")
def my_activity(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(ActivityEvent).filter(ActivityEvent.user_id == user.id)
    total = q.count()
    page, page_size, _ = _page(request, total)
    rows = q.order_by(ActivityEvent.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [activity_out(a) for a in rows], "total": total, "page": page, "page_size": page_size}


def announcement_out(a: Announcement):
    return {"id": a.id, "text": a.text, "severity": a.severity,
            "start_at": a.start_at.isoformat() if a.start_at else None,
            "end_at": a.end_at.isoformat() if a.end_at else None,
            "is_active": bool(a.is_active),
            "created_at": a.created_at.isoformat() if a.created_at else None}


class AnnouncementIn(BaseModel):
    text: str
    severity: str = "info"
    start_at: str | None = None
    end_at: str | None = None
    is_active: bool = True


def _parse_dt(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@router.get("/api/announcements/active")
def active_announcements(db: Session = Depends(get_db)):
    now = utcnow()
    rows = db.query(Announcement).filter(Announcement.is_active.is_(True)).all()
    out = []
    for a in rows:
        if a.start_at is not None and a.start_at.replace(tzinfo=timezone.utc) > now:
            continue
        if a.end_at is not None and a.end_at.replace(tzinfo=timezone.utc) < now:
            continue
        out.append(announcement_out(a))
    return out


@router.get("/api/admin/announcements")
def list_announcements(db: Session = Depends(get_db),
                       admin: User = Depends(require_role("admin", "super_admin"))):
    return [announcement_out(a) for a in db.query(Announcement).order_by(Announcement.id.desc()).all()]


@router.post("/api/admin/announcements")
def create_announcement(body: AnnouncementIn, db: Session = Depends(get_db),
                        admin: User = Depends(require_role("admin", "super_admin"))):
    a = Announcement(text=body.text, severity=body.severity or "info",
                     start_at=_parse_dt(body.start_at), end_at=_parse_dt(body.end_at),
                     is_active=body.is_active, created_by=admin.id)
    db.add(a); db.commit(); db.refresh(a)
    return announcement_out(a)


@router.put("/api/admin/announcements/{announcement_id}")
def update_announcement(announcement_id: int, body: AnnouncementIn, db: Session = Depends(get_db),
                        admin: User = Depends(require_role("admin", "super_admin"))):
    a = db.get(Announcement, announcement_id)
    if not a:
        raise HTTPException(404, "Announcement not found")
    a.text = body.text
    a.severity = body.severity or "info"
    a.start_at = _parse_dt(body.start_at)
    a.end_at = _parse_dt(body.end_at)
    a.is_active = body.is_active
    db.commit(); db.refresh(a)
    return announcement_out(a)
