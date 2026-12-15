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
from ..schemas import ContactIn, LeadIn
from ..services.contact_rate import _contact_rate_ok
from ..services.email import send_email
from ..services.publish import os_writable


@router.get("/api/health")
def health(request: Request):
    engine = getattr(request.app.state, "engine", None)
    return {"status": "ok", "database": "ok" if db_ok(engine) else "FAIL"}


@router.get("/api/debug/connections")
def debug_connections(request: Request, admin=Depends(require_role("regional_manager", "admin", "super_admin"))):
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


@router.get("/api/templates")
def list_templates():
    """Variant preset catalog (id + category) for galleries; names via i18n."""
    from ..services.content import PRESETS

    return [{"id": pid, "category": info["category"]}
            for pid, info in sorted(PRESETS.items())]


@router.get("/templates/{template}/preview")
def template_preview(template: str):
    """Real rendered template preview for the homepage gallery (Wave 4.13)."""
    from fastapi.responses import HTMLResponse as _HR

    from ..models import Site as _Site
    from ..render import render_site as _render
    from ..services.content import PRESETS, default_content

    if template in PRESETS:
        _title, _hero = ("Your Business Name", "আপনার ব্যবসার সেরা সেবা — এখানে আপনার পরিচিতি লিখুন।")
        dummy = _Site(id=0, owner_id=0, name="Preview", subdomain="preview",
                      template=PRESETS[template]["category"], title=_title, hero_text=_hero,
                      color="#2563eb", source_lang="bn-mix", translations="{}", status="draft")
        import json as _json

        dummy.content = _json.dumps(default_content(dummy, "bn-mix", preset=template))
        return _HR(_render(dummy, lang="bn-mix"))

    if template not in ("business", "portfolio", "shop", "landing"):
        raise HTTPException(404, "Template not found")
    # Category-appropriate starter content so each preview thumbnail shows its
    # own identity (real renderer output, just distinct dummy copy).
    _dummy_copy = {
        "business": ("Your Business Name", "আপনার ব্যবসার সেরা সেবা — এখানে আপনার পরিচিতি লিখুন।"),
        "portfolio": ("Your Name", "আমি একজন সৃজনশীল পেশাদার — এখানে আপনার পরিচিতি লিখুন।"),
        "shop": ("Your Shop Name", "আপনার পণ্যের সেরা সংগ্রহ — এখানে আপনার দোকানের পরিচিতি লিখুন।"),
        "landing": ("Introducing Your Product", "আপনার Product-এর মূল সুবিধা — এখানে সংক্ষেপে লিখুন।"),
    }
    _title, _hero = _dummy_copy[template]
    dummy = _Site(id=0, owner_id=0, name="Preview", subdomain="preview", template=template,
                  title=_title, hero_text=_hero,
                  color="#2563eb", source_lang="bn-mix", translations="{}", status="draft")
    return _HR(_render(dummy, lang="bn-mix"))


@router.get("/site/{subdomain}/")
@router.get("/site/{subdomain}")
def serve_site(subdomain: str, request: Request, db: Session = Depends(get_db)):
    s = db.query(Site).filter(Site.subdomain == subdomain).first()
    base = config.PUBLISH_DIR / subdomain / "index.html"
    if not s or s.status != "published" or getattr(s, "deleted_at", None) is not None or not base.exists():
        return JSONResponse({"error": "Site not published"}, status_code=404)
    # Analytics: buffered off the request path (Wave 3.5, D7).
    buf = getattr(request.app.state, "analytics_buffer", None)
    if buf is not None:
        buf.record(s.id, request.client.host if request.client else "",
                   request.headers.get("user-agent", ""), request.headers.get("referer", ""))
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


def _serve_site_file(subdomain: str, filename: str, media_type: str, db: Session):
    s = db.query(Site).filter(Site.subdomain == subdomain).first()
    f = config.PUBLISH_DIR / subdomain / filename
    if not s or s.status != "published" or getattr(s, "deleted_at", None) is not None or not f.exists():
        return JSONResponse({"error": "Site not published"}, status_code=404)
    return FileResponse(f, media_type=media_type)


@router.get("/site/{subdomain}/sitemap.xml")
def serve_site_sitemap(subdomain: str, db: Session = Depends(get_db)):
    return _serve_site_file(subdomain, "sitemap.xml", "application/xml", db)


@router.get("/site/{subdomain}/robots.txt")
def serve_site_robots(subdomain: str, db: Session = Depends(get_db)):
    return _serve_site_file(subdomain, "robots.txt", "text/plain", db)


@router.get("/site/{subdomain}/{page}")
def serve_site_page(subdomain: str, page: str, request: Request, db: Session = Depends(get_db)):
    """M1 subpage (`<slug>.html` written at publish). Slug-regex only — no dots."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", page):
        return JSONResponse({"error": "Page not found"}, status_code=404)
    s = db.query(Site).filter(Site.subdomain == subdomain).first()
    base = config.PUBLISH_DIR / subdomain / f"{page}.html"
    if not s or s.status != "published" or getattr(s, "deleted_at", None) is not None or not base.exists():
        return JSONResponse({"error": "Site not published"}, status_code=404)
    buf = getattr(request.app.state, "analytics_buffer", None)
    if buf is not None:
        buf.record(s.id, request.client.host if request.client else "",
                   request.headers.get("user-agent", ""), request.headers.get("referer", ""))
    lang = pick_lang(request)
    f = base
    if lang != source_lang_of(s):
        alt = config.PUBLISH_DIR / subdomain / f"{page}.{lang}.html"
        if alt.exists():
            f = alt
    resp = FileResponse(f, media_type="text/html", headers=lang_headers())
    if wants_cookie(request, lang):
        resp.set_cookie(COOKIE_NAME, lang, max_age=365 * 24 * 3600, samesite="lax")
    return resp


def _site_has_visible_section(site, kind: str) -> bool:
    from ..services.content import parse_content

    content = parse_content(site)
    if not content:
        return False
    return any(
        s.get("type") == kind and s.get("visible", True)
        for pg in content.get("pages") or []
        for s in pg.get("sections") or []
    )


@router.post("/api/public/sites/{subdomain}/leads")
def public_site_lead(subdomain: str, body: LeadIn, request: Request, db: Session = Depends(get_db)):
    """Appointment / waitlist form on a published customer site (Phase 4.1/4.2).

    Only accepted when the published site actually has a visible section of
    that kind; stored in contact_messages with site_id/kind and the site
    owner is notified in-app. Waitlist signups dedupe per (site, email).
    """
    if (body.website or "").strip():
        return {"ok": True, "detail": "Thank you — we received your request."}
    ip = request.client.host if request.client else ""
    lim = getattr(request.app.state, "rate_limiter", None)
    rate_ok = lim.hit(f"sitelead:{ip}", 5, 600) if lim is not None else _contact_rate_ok(ip)
    if not rate_ok:
        raise HTTPException(429, "Too many requests. Please try again later.")
    kind = (body.kind or "").strip()
    if kind not in ("appointment", "waitlist"):
        raise HTTPException(422, "kind must be appointment or waitlist.")
    site = db.query(Site).filter(Site.subdomain == subdomain).first()
    if (not site or site.status != "published" or getattr(site, "deleted_at", None) is not None
            or not _site_has_visible_section(site, kind)):
        raise HTTPException(404, "This form is not available on this site.")
    name = (body.name or "").strip()
    email = (body.email or "").strip().lower()
    phone = (body.phone or "").strip()
    if kind == "appointment" and (len(name) < 2 or len(name) > 120):
        raise HTTPException(422, "Please enter your name (2-120 characters).")
    if len(name) > 120:
        raise HTTPException(422, "Name is too long.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""):
        raise HTTPException(422, "Please enter a valid email address.")
    if phone and not re.fullmatch(r"[0-9+\s()\-]{6,60}", phone):
        raise HTTPException(422, "Please enter a valid phone number.")
    message = (body.message or "").strip()
    if len(message) > 5000:
        raise HTTPException(422, "Message is too long.")
    if kind == "waitlist":
        existing = (db.query(ContactMessage)
                    .filter(ContactMessage.site_id == site.id,
                            ContactMessage.kind == "waitlist",
                            ContactMessage.email == email).first())
        if existing:
            return {"ok": True, "detail": "You are already on the list. Thank you!",
                    "already_subscribed": True}
    msg = ContactMessage(
        site_id=site.id, kind=kind, name=name, email=email, phone=phone[:60],
        preferred_at=(body.preferred_at or "").strip()[:120],
        subject="Appointment request" if kind == "appointment" else "Waitlist signup",
        message=message, ip_address=ip[:64], status="new")
    db.add(msg)
    db.flush()
    from ..services.notify import notify

    notify(db, site.owner_id, "site_lead",
           {"site_id": site.id, "kind": kind, "message_id": msg.id},
           dedupe_key=f"site_lead:{msg.id}",
           outbox=getattr(request.app.state, "dev_outbox", None))
    db.commit()
    return {"ok": True, "detail": "Thank you — we received your request."}


@router.post("/api/contact")
def public_contact(body: ContactIn, request: Request, db: Session = Depends(get_db)):
    if (body.website or "").strip():
        # Honeypot tripped: pretend success, store nothing.
        return {"ok": True, "detail": "Message received. Thank you — we will reply soon."}
    ip = request.client.host if request.client else ""
    lim = getattr(request.app.state, "rate_limiter", None)
    rate_ok = lim.hit(f"contact:{ip}", 5, 600) if lim is not None else _contact_rate_ok(ip)
    if not rate_ok:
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
    db.add(msg)
    db.flush()
    from ..services.notify import notify_admins

    notify_admins(db, "contact_message", {"message_id": msg.id, "subject": msg.subject},
                  dedupe_key=f"contact_message:{msg.id}", outbox=getattr(request.app.state, "dev_outbox", None))
    db.commit()
    notify_to = config.SUPPORT_EMAIL or config.SMTP_FROM
    try:
        send_email(notify_to, f"New contact message from {name}",
                   f"From: {name} <{email}>\n\n{message}")
    except Exception:
        pass
    return {"ok": True, "detail": "Message received. Thank you — we will reply soon."}
