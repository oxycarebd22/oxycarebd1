from fastapi import APIRouter

router = APIRouter()

import re

from fastapi import Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session

from .. import config
from ..database import db_ok
from ..deps import get_db, require_role
from ..i18n import COOKIE_NAME, lang_headers, pick_lang, wants_cookie
from ..models import ContactMessage, Site
from ..render import source_lang_of
from ..schemas import ContactIn
from ..services.contact_rate import _contact_rate_ok
from ..services.email import send_email
from ..services.publish import os_writable


@router.get("/api/health")
def health(request: Request):
    engine = getattr(request.app.state, "engine", None)
    return {"status": "ok", "database": "ok" if db_ok(engine) else "FAIL"}


@router.get("/api/debug/connections")
def debug_connections(request: Request, admin=Depends(require_role("admin", "super_admin"))):
    """Admin-only connection checklist (Wave 2.11). Booleans only — never secrets."""
    engine = getattr(request.app.state, "engine", None)
    storage_ok = config.PUBLISH_DIR.exists() and os_writable(config.PUBLISH_DIR)
    return {
        "database": {"connected": db_ok(engine), "type": "sqlite-dev" if config.DATABASE_URL.startswith("sqlite") else "postgres"},
        "jwt_secret": {"configured": config.JWT_SECRET != "dev-only-change-me-in-production"},
        "publish_storage": {"connected": storage_ok, "path": str(config.PUBLISH_DIR)},
        "email_smtp": {"connected": bool(config.SMTP_HOST), "note": "blank = dev mode, no mails sent"},
        "payments": {"mode": config.PAYMENT_MODE, "note": "manual = Admin verifies txn-id in panel"},
        "base_domain": config.BASE_DOMAIN,
    }


@router.get("/site/{subdomain}/")
@router.get("/site/{subdomain}")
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


@router.post("/api/contact")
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
