"""Sites: CRUD, drafts/preview/versions (D8), soft delete/restore, stats.
Legacy `PUT /api/sites/{id}` behaviour is unchanged (Wave 3.6)."""
import copy
import json
import re
import shutil
from datetime import timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import config
from ..deps import get_current_user, get_db
from ..errors import ApiError
from ..models import Media, Site, SiteVersion, User, utcnow
from ..render import render_site, source_lang_of
from ..schemas import ROLES, TEMPLATES, SiteIn, SiteUpdateIn  # noqa: F401
from ..services.notify import log_activity
from ..services.out import site_out
from ..services.plans import check_publish_limit, check_site_limit, require_verified
from ..services.publish import get_owned_site, remove_published, write_published
from ..services.site_logic import _apply_manual_translations, _autofill_translations, _check_source_lang, slugify

router = APIRouter()

DIRECT_FIELDS = ("template", "title", "hero_text", "color", "hero_image_id", "source_lang")


def _live_dict(s: Site) -> dict:
    return {
        "template": s.template, "title": s.title, "hero_text": s.hero_text,
        "color": s.color, "hero_image_id": s.hero_image_id,
        "source_lang": getattr(s, "source_lang", "en") or "en",
        "translations": getattr(s, "translations", None) or "{}",
    }


def _draft_dict(s: Site) -> dict:
    try:
        d = json.loads(getattr(s, "draft", None) or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _sync_draft_to_live(s: Site) -> None:
    s.draft = json.dumps(_live_dict(s))
    s.has_unpublished_changes = False


def _apply_values(s: Site, values: dict, db, user) -> None:
    """Apply editor values (direct fields + manual translation keys)."""
    if values.get("template") and values["template"] not in TEMPLATES:
        raise HTTPException(422, f"Unknown template. Use one of {sorted(TEMPLATES)}")
    if values.get("color") and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(values["color"])):
        raise HTTPException(422, "color must be like #2563eb")
    if values.get("hero_image_id"):
        m = db.get(Media, values["hero_image_id"])
        if not m or (user.role == "user" and m.owner_id != user.id):
            raise HTTPException(404, "Hero image not found")
    data = dict(values)
    if "source_lang" in data and data["source_lang"] is not None:
        sl = _check_source_lang(data["source_lang"])
        if sl:
            s.source_lang = sl
        data.pop("source_lang", None)
    _apply_manual_translations(s, data)
    for k in DIRECT_FIELDS:
        if k in data and k != "source_lang":
            setattr(s, k, data[k])


def _save_version(db, s: Site, user_id) -> SiteVersion:
    last = db.query(SiteVersion).filter(SiteVersion.site_id == s.id).order_by(SiteVersion.version.desc()).first()
    v = SiteVersion(site_id=s.id, version=(last.version + 1 if last else 1),
                    snapshot=json.dumps(_live_dict(s)), created_by=user_id)
    db.add(v)
    db.flush()
    versions = db.query(SiteVersion).filter(SiteVersion.site_id == s.id).order_by(SiteVersion.version.desc()).all()
    for old in versions[10:]:
        db.delete(old)
    return v


def _get_live_site(site_id, db, user) -> Site:
    return get_owned_site(site_id, db, user)


@router.post("/api/sites")
def create_site(body: SiteIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    check_site_limit(db, user)
    if body.template not in TEMPLATES:
        raise HTTPException(422, f"Unknown template. Use one of {sorted(TEMPLATES)}")
    if body.hero_image_id:
        m = db.get(Media, body.hero_image_id)
        if not m or (user.role == "user" and m.owner_id != user.id):
            raise HTTPException(404, "Hero image not found")
    sub = slugify(body.subdomain)
    if db.query(Site).filter(Site.subdomain == sub).first():
        raise HTTPException(409, "Subdomain already taken")
    src_lang = _check_source_lang(body.source_lang) or "en"
    s = Site(owner_id=user.id, name=body.name, subdomain=sub, template=body.template,
             title=body.title or body.name, hero_text=body.hero_text, color=body.color,
             hero_image_id=body.hero_image_id, source_lang=src_lang)
    data = body.model_dump(exclude_unset=True)
    _apply_manual_translations(s, data)
    db.add(s); db.commit(); db.refresh(s)
    _autofill_translations(db, s)
    _sync_draft_to_live(s)
    db.commit(); db.refresh(s)
    log_activity(db, user.id, "site_created", {"site_id": s.id, "subdomain": s.subdomain})
    db.commit()
    return site_out(s)


@router.get("/api/sites")
def my_sites(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Site).filter(Site.deleted_at.is_(None))
    if user.role == "user":
        q = q.filter(Site.owner_id == user.id)
    return [site_out(s) for s in q.all()]


@router.put("/api/sites/{site_id}/draft")
def put_draft(site_id: int, values: dict = Body(...), db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    """Autosave to draft; never touches the live page (D8)."""
    s = _get_live_site(site_id, db, user)
    # Validate without applying.
    probe = _draft_dict(s)
    probe.update(values)
    _apply_values(copy.copy(s), probe, db, user)  # validation only (may raise)
    merged = dict(_draft_dict(s))
    merged.update(values)
    s.draft = json.dumps(merged)
    # has_unpublished = draft differs from live on any shared field.
    live = _live_dict(s)
    s.has_unpublished_changes = any(merged.get(k, live.get(k)) != live.get(k) for k in live)
    db.commit(); db.refresh(s)
    out = site_out(s)
    out["draft_saved"] = True
    return out


@router.post("/api/sites/{site_id}/preview")
def preview_site(site_id: int, values: dict = Body(...), request: Request = None, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    """Render unsaved values without persistence."""
    s = _get_live_site(site_id, db, user)
    transient = copy.copy(s)
    merged = dict(_draft_dict(s))
    merged.update(values or {})
    _apply_values(transient, merged, db, user)
    if getattr(transient, "hero_image_id", None):
        m = db.get(Media, transient.hero_image_id)
        if m is not None:
            transient.hero_public_id = getattr(m, "public_id", None) or str(m.id)
    html = render_site(transient, lang=source_lang_of(transient))
    import secrets as _secrets

    store = getattr(request.app.state, "preview_store", None)
    if store is None:
        store = {}
        request.app.state.preview_store = store
    token = _secrets.token_urlsafe(16)
    store[token] = (s.id, html)
    while len(store) > 20:
        store.pop(next(iter(store)))
    return {"html": html, "preview_url": f"/api/sites/{site_id}/preview/{token}"}


@router.get("/api/sites/{site_id}/preview/{token}")
def preview_frame(site_id: int, token: str, request: Request, user: User = Depends(get_current_user)):
    from fastapi.responses import HTMLResponse

    store = getattr(request.app.state, "preview_store", {}) or {}
    entry = store.get(token)
    if not entry or entry[0] != site_id:
        raise HTTPException(404, "Preview not found")
    return HTMLResponse(entry[1])


@router.post("/api/sites/{site_id}/publish")
def publish_site(site_id: int, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    s = _get_live_site(site_id, db, user)
    if s.status == "suspended":
        raise HTTPException(403, "Site suspended by admin")
    require_verified(user)
    check_publish_limit(db, user, s)
    draft = _draft_dict(s)
    try:
        if draft:
            _apply_values(s, draft, db, user)
        _autofill_translations(db, s)
        write_published(s, db)
        s.status = "published"
        s.published_at = utcnow()
        _sync_draft_to_live(s)
        _save_version(db, s, user.id)
        log_activity(db, user.id, "site_published", {"site_id": s.id, "subdomain": s.subdomain})
        db.commit()
    except Exception:
        db.rollback()
        remove_published(s)  # compensating cleanup (Wave 2.12)
        raise
    db.refresh(s)
    return site_out(s)


@router.post("/api/sites/{site_id}/unpublish")
def unpublish_site(site_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = _get_live_site(site_id, db, user)
    s.status = "draft"
    remove_published(s)
    db.commit(); db.refresh(s)
    return site_out(s)


@router.put("/api/sites/{site_id}")
def update_site(site_id: int, body: SiteUpdateIn, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    s = get_owned_site(site_id, db, user)
    data = body.model_dump(exclude_unset=True)
    if "template" in data and data["template"] not in TEMPLATES:
        raise HTTPException(422, f"Unknown template. Use one of {sorted(TEMPLATES)}")
    if "color" in data and data["color"] and not re.fullmatch(r"#[0-9a-fA-F]{6}", data["color"]):
        raise HTTPException(422, "color must be like #2563eb")
    if data.get("hero_image_id"):
        m = db.get(Media, data["hero_image_id"])
        if not m or (user.role == "user" and m.owner_id != user.id):
            raise HTTPException(404, "Hero image not found")
    if "source_lang" in data:
        sl = _check_source_lang(data["source_lang"])
        if sl:
            s.source_lang = sl
        data.pop("source_lang", None)
    _apply_manual_translations(s, data)
    for k, v in data.items():
        setattr(s, k, v)
    db.commit(); db.refresh(s)
    _autofill_translations(db, s)
    _sync_draft_to_live(s)
    db.commit(); db.refresh(s)
    republished = False
    if s.status == "published":  # legacy PUT: editor saves go live immediately
        write_published(s, db)
        republished = True
    out = site_out(s)
    out["republished"] = republished
    return out


@router.get("/api/sites/{site_id}/versions")
def list_versions(site_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = _get_live_site(site_id, db, user)
    rows = db.query(SiteVersion).filter(SiteVersion.site_id == s.id).order_by(SiteVersion.version.desc()).all()
    return [{"id": r.id, "version": r.version, "created_by": r.created_by,
             "created_at": r.created_at.isoformat() if r.created_at else None,
             "snapshot": json.loads(r.snapshot or "{}")} for r in rows]


@router.post("/api/sites/{site_id}/rollback/{version}")
def rollback_site(site_id: int, version: int, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    s = _get_live_site(site_id, db, user)
    if s.status == "suspended":
        raise HTTPException(403, "Site suspended by admin")
    require_verified(user)
    row = db.query(SiteVersion).filter(SiteVersion.site_id == s.id, SiteVersion.version == version).first()
    if not row:
        raise HTTPException(404, "Version not found")
    snap = json.loads(row.snapshot or "{}")
    _apply_values(s, snap, db, user)
    _sync_draft_to_live(s)
    write_published(s, db)
    s.status = "published"
    s.published_at = utcnow()
    _save_version(db, s, user.id)
    log_activity(db, user.id, "site_rolled_back", {"site_id": s.id, "to_version": version})
    db.commit(); db.refresh(s)
    return site_out(s)


@router.delete("/api/sites/{site_id}")
def delete_site(site_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Soft delete: files to _trash, subdomain reserved 30 days, restorable."""
    s = _get_live_site(site_id, db, user)
    out_dir = Path(config.PUBLISH_DIR) / s.subdomain
    if out_dir.exists():
        trash = Path(config.PUBLISH_DIR) / "_trash"
        trash.mkdir(parents=True, exist_ok=True)
        target = trash / f"{s.subdomain}-{utcnow().strftime('%Y%m%d%H%M%S')}"
        shutil.move(str(out_dir), str(target))
    s.deleted_at = utcnow()
    log_activity(db, user.id, "site_deleted", {"site_id": s.id, "subdomain": s.subdomain})
    db.commit(); db.refresh(s)
    return site_out(s)


@router.post("/api/sites/{site_id}/restore")
def restore_site(site_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.get(Site, site_id)
    if not s or (user.role == "user" and s.owner_id != user.id):
        raise HTTPException(404, "Site not found")
    if s.deleted_at is None:
        raise ApiError(400, "Site is not deleted", code="not_deleted")
    deleted = s.deleted_at.replace(tzinfo=timezone.utc) if s.deleted_at.tzinfo is None else s.deleted_at
    if utcnow() - deleted > timedelta(days=30):
        raise ApiError(410, "Restore window has expired", code="restore_expired")
    trash = Path(config.PUBLISH_DIR) / "_trash"
    candidates = sorted(trash.glob(f"{s.subdomain}-*")) if trash.exists() else []
    if candidates:
        dest = Path(config.PUBLISH_DIR) / s.subdomain
        dest.mkdir(parents=True, exist_ok=True)
        src = candidates[-1]
        for f in src.glob("*"):
            shutil.move(str(f), str(dest / f.name))
        shutil.rmtree(src, ignore_errors=True)
    s.deleted_at = None
    log_activity(db, user.id, "site_restored", {"site_id": s.id})
    db.commit(); db.refresh(s)
    return site_out(s)


@router.get("/api/sites/{site_id}/stats")
def site_stats(site_id: int, request: Request, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    from ..models import SiteStatDaily

    s = _get_live_site(site_id, db, user)
    rng = request.query_params.get("range", "30d")
    days = {"7d": 7, "30d": 30, "90d": 90}.get(rng, 30)
    from datetime import date as _date

    today = _date.today()
    rows = db.query(SiteStatDaily).filter(
        SiteStatDaily.site_id == s.id, SiteStatDaily.day > today - timedelta(days=days)).order_by(SiteStatDaily.day).all()
    series = [{"day": r.day.isoformat(), "views": r.views, "uniques": r.uniques, "bots": r.bots} for r in rows]
    referrers: dict = {}
    devices: dict = {}
    for r in rows:
        for src, dst in ((r.referrers, referrers), (r.devices, devices)):
            try:
                parsed = json.loads(src or "{}")
            except Exception:
                parsed = {}
            for k, v in parsed.items():
                dst[k] = dst.get(k, 0) + v
    return {
        "site_id": s.id, "range": rng, "series": series,
        "totals": {"views": sum(r.views or 0 for r in rows), "uniques": sum(r.uniques or 0 for r in rows),
                   "bots": sum(r.bots or 0 for r in rows)},
        "referrers": referrers, "devices": devices,
    }
