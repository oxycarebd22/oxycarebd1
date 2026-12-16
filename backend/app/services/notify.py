"""Notifications + activity feed (Wave 3.4 / 3.10).

Notifications store keys+params only (never rendered text) so the language
can change later; the user's `email_notifications` preference controls
email copies (dev-log mode when SMTP is empty).
"""
import json
import logging

from ..models import ActivityEvent, Notification, User
from .email import send_email

logger = logging.getLogger("oxycarebd.notify")


def notify(db, user_id, ntype, params=None, dedupe_key=None, settings=None, outbox=None,
           email=True) -> Notification | None:
    if dedupe_key:
        exists = db.query(Notification).filter(Notification.dedupe_key == dedupe_key).first()
        if exists:
            return None  # already notified; callers counting new sends rely on this
    row = Notification(user_id=user_id, type=ntype,
                       params=json.dumps(params or {}, ensure_ascii=False),
                       dedupe_key=dedupe_key)
    db.add(row)
    db.flush()
    user = db.get(User, user_id) if user_id else None
    if email and user is not None and getattr(user, "email_notifications", True):
        try:
            body = ("OxyCare BD notification: " + ntype + "\n" +
                    json.dumps(params or {}, ensure_ascii=False))
            send_email(user.email, f"OxyCare BD — {ntype}", body, outbox=outbox)
        except Exception:
            logger.exception("notification email failed for user %s type %s",
                             user_id, ntype)
    return row


def notify_admins(db, ntype, params=None, dedupe_key=None, outbox=None):
    made = []
    for admin in db.query(User).filter(User.role.in_(["regional_manager", "admin", "super_admin"])).all():
        key = f"{dedupe_key}:{admin.id}" if dedupe_key else None
        made.append(notify(db, admin.id, ntype, params, dedupe_key=key, outbox=outbox))
    return made


def log_activity(db, user_id, atype, meta=None):
    if not user_id:
        return None
    row = ActivityEvent(user_id=user_id, type=atype,
                        meta=json.dumps(meta or {}, ensure_ascii=False))
    db.add(row)
    db.flush()
    return row


def notification_out(n: Notification) -> dict:
    try:
        params = json.loads(n.params or "{}")
    except Exception:
        params = {}
    return {"id": n.id, "user_id": n.user_id, "type": n.type, "params": params,
            "dedupe_key": n.dedupe_key,
            "read_at": n.read_at.isoformat() if n.read_at else None,
            "created_at": n.created_at.isoformat() if n.created_at else None,
            "unread": n.read_at is None}


def activity_out(a: ActivityEvent) -> dict:
    try:
        meta = json.loads(a.meta or "{}")
    except Exception:
        meta = {}
    return {"id": a.id, "user_id": a.user_id, "type": a.type, "meta": meta,
            "created_at": a.created_at.isoformat() if a.created_at else None}
