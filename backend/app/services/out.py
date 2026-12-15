from .. import config
from ..models import ContactMessage, Media, Site, TicketReply, User  # noqa: F401


def _public_url(path: str) -> str:
    return f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}{path}"


def user_out(u: User):
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role,
            "status": u.status, "plan_id": u.plan_id}


def site_out(s: Site, db=None, user=None):
    # Wave 6.4: subdomain routing is feature-flagged (SITE_ROUTING=subdomain).
    if getattr(config, "SITE_ROUTING", "path") == "subdomain":
        url = f"{config.PUBLIC_SCHEME}://{s.subdomain}.{config.BASE_DOMAIN}/"
    else:
        url = f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/site/{s.subdomain}/"
    if db is not None:  # M3: active custom domain wins as the site URL
        try:
            from ..models import CustomDomain

            _cd = (db.query(CustomDomain)
                   .filter(CustomDomain.site_id == s.id, CustomDomain.status == "active").first())
            if _cd:
                url = f"{config.PUBLIC_SCHEME}://{_cd.domain}/"
        except Exception:
            pass
    import json as _json

    try:
        _draft = _json.loads(getattr(s, "draft", None) or "{}")
    except Exception:
        _draft = {}
    try:
        _content = _json.loads(getattr(s, "content", None) or "{}")
    except Exception:
        _content = {}
    content_out = _content if isinstance(_content, dict) and _content.get("pages") else None
    my_role = None
    if db is not None and user is not None:
        from .members import site_role_for

        my_role = site_role_for(db, s, user)
    from .ai_assist import enabled as _ai_enabled

    ai_enabled = _ai_enabled()
    return {"id": s.id, "name": s.name, "subdomain": s.subdomain, "template": s.template,
            "title": s.title, "hero_text": s.hero_text, "color": s.color,
            "hero_image_id": s.hero_image_id,
            "logo_image_id": getattr(s, "logo_image_id", None),
            "source_lang": getattr(s, "source_lang", None) or "en",
            "translations": getattr(s, "translations", None) or "{}",
            "content": content_out,
            "auto_translate": (config.TRANSLATE_PROVIDER or "none").strip().lower() != "none",
            "status": s.status, "owner_id": s.owner_id, "url": url, "my_role": my_role,
            "ai_enabled": ai_enabled,
            "draft": _draft, "has_unpublished_changes": bool(getattr(s, "has_unpublished_changes", False)),
            "deleted_at": s.deleted_at.isoformat() if getattr(s, "deleted_at", None) else None,
            "created_at": s.created_at.isoformat() if getattr(s, "created_at", None) else None,
            "published_at": s.published_at.isoformat() if getattr(s, "published_at", None) else None}


def media_out(m: Media):
    pub = getattr(m, "public_id", None) or str(m.id)
    return {"id": m.id, "public_id": getattr(m, "public_id", None),
            "original_name": m.original_name, "content_type": m.content_type,
            "size_bytes": m.size_bytes, "url": f"/media/{pub}",
            "thumb_url": f"/media/{pub}?variant=thumb",
            "alt_text": getattr(m, "alt_text", "") or "", "owner_id": m.owner_id}


def reply_out(r: TicketReply):
    return {"id": r.id, "ticket_id": r.ticket_id, "author_id": r.author_id,
            "author_role": r.author_role, "message": r.message,
            "is_internal": bool(getattr(r, "is_internal", False)),
            "created_at": r.created_at.isoformat() if getattr(r, "created_at", None) else None}


def contact_out(m: ContactMessage):
    return {"id": m.id, "name": m.name, "email": m.email, "subject": m.subject,
            "message": m.message, "status": m.status,
            "created_at": m.created_at.isoformat() if m.created_at else None}
