import re

from fastapi import APIRouter

router = APIRouter()

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import Media, Site, User, utcnow
from ..schemas import ROLES, TEMPLATES, SiteIn, SiteUpdateIn  # noqa: F401
from ..services.out import site_out
from ..services.plans import check_publish_limit, check_site_limit, require_verified
from ..services.publish import get_owned_site, remove_published, write_published
from ..services.site_logic import _apply_manual_translations, _autofill_translations, _check_source_lang, slugify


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
    db.refresh(s)
    return site_out(s)


@router.get("/api/sites")
def my_sites(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Site)
    if user.role == "user":
        q = q.filter(Site.owner_id == user.id)
    return [site_out(s) for s in q.all()]


@router.post("/api/sites/{site_id}/publish")
def publish_site(site_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.get(Site, site_id)
    if not s or (user.role == "user" and s.owner_id != user.id):
        raise HTTPException(404, "Site not found")
    if s.status == "suspended":
        raise HTTPException(403, "Site suspended by admin")
    require_verified(user)
    check_publish_limit(db, user, s)
    _autofill_translations(db, s)
    try:
        write_published(s, db)
        s.status = "published"
        s.published_at = utcnow()
        db.commit()
    except Exception:
        db.rollback()
        remove_published(s)  # compensating cleanup (Wave 2.12)
        raise
    db.refresh(s)
    return site_out(s)


@router.post("/api/sites/{site_id}/unpublish")
def unpublish_site(site_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = db.get(Site, site_id)
    if not s or (user.role == "user" and s.owner_id != user.id):
        raise HTTPException(404, "Site not found")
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
    db.refresh(s)
    republished = False
    if s.status == "published":  # editor saves go live immediately (legacy PUT)
        write_published(s, db)
        republished = True
    out = site_out(s)
    out["republished"] = republished
    return out
