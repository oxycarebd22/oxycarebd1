from .. import config
from ..models import ContactMessage, Media, Site, TicketReply, User  # noqa: F401


def _public_url(path: str) -> str:
    return f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}{path}"


def user_out(u: User):
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role,
            "status": u.status, "plan_id": u.plan_id}


def site_out(s: Site):
    # The URL the server actually serves (no unimplemented subdomain routing).
    url = f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/site/{s.subdomain}/"
    return {"id": s.id, "name": s.name, "subdomain": s.subdomain, "template": s.template,
            "title": s.title, "hero_text": s.hero_text, "color": s.color,
            "hero_image_id": s.hero_image_id, "source_lang": getattr(s, "source_lang", None) or "en",
            "translations": getattr(s, "translations", None) or "{}",
            "auto_translate": (config.TRANSLATE_PROVIDER or "none").strip().lower() != "none",
            "status": s.status, "owner_id": s.owner_id, "url": url}


def media_out(m: Media):
    return {"id": m.id, "original_name": m.original_name, "content_type": m.content_type,
            "size_bytes": m.size_bytes, "url": f"/media/{m.id}", "owner_id": m.owner_id}


def reply_out(r: TicketReply):
    return {"id": r.id, "ticket_id": r.ticket_id, "author_id": r.author_id,
            "author_role": r.author_role, "message": r.message}


def contact_out(m: ContactMessage):
    return {"id": m.id, "name": m.name, "email": m.email, "subject": m.subject,
            "message": m.message, "status": m.status,
            "created_at": m.created_at.isoformat() if m.created_at else None}
