"""Blog posts API (owner team) + public published-posts API."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import BlogPost, Site, User, utcnow
from ..schemas import PostIn, PostUpdateIn
from ..services.blog import (
    apply_status,
    get_post,
    get_site,
    post_out,
    published_posts,
    unique_post_slug,
    validate_post_fields,
)

router = APIRouter()


@router.post("/api/sites/{site_id}/posts")
def create_post(site_id: int, body: PostIn, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    site = get_site(site_id, db, user, "content")
    data = body.model_dump()
    validate_post_fields(db, user, data)
    slug = unique_post_slug(db, site.id, body.slug or body.title)
    p = BlogPost(site_id=site.id, slug=slug, body=data["body"][:20000],
                 title=data["title"][:200], cover_media_id=data["cover_media_id"], status="draft")
    apply_status(p, data.get("status"))
    db.add(p); db.commit(); db.refresh(p)
    return post_out(p, db)


@router.get("/api/sites/{site_id}/posts")
def list_posts(site_id: int, status: str | None = None, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    site = get_site(site_id, db, user, "viewer")
    q = db.query(BlogPost).filter(BlogPost.site_id == site.id)
    if status:
        q = q.filter(BlogPost.status == status)
    rows = q.order_by(BlogPost.updated_at.desc(), BlogPost.id.desc()).all()
    return [post_out(p, db) for p in rows]


@router.get("/api/sites/{site_id}/posts/{post_id}")
def get_one_post(site_id: int, post_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    return post_out(get_post(site_id, post_id, db, user, "viewer"), db)


@router.put("/api/sites/{site_id}/posts/{post_id}")
def update_post(site_id: int, post_id: int, body: PostUpdateIn, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    p = get_post(site_id, post_id, db, user, "content")
    data = body.model_dump(exclude_unset=True)
    validate_post_fields(db, user, data)
    if data.get("slug"):
        data["slug"] = unique_post_slug(db, site_id, data["slug"], exclude_id=p.id)
    if "body" in data and data["body"] is not None:
        data["body"] = data["body"][:20000]
    if "title" in data and data["title"] is not None:
        data["title"] = data["title"][:200]
    new_status = data.pop("status", None)
    for k, v in data.items():
        setattr(p, k, v)
    apply_status(p, new_status)
    p.updated_at = utcnow()
    db.commit(); db.refresh(p)
    return post_out(p, db)


@router.delete("/api/sites/{site_id}/posts/{post_id}")
def delete_post(site_id: int, post_id: int, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    p = get_post(site_id, post_id, db, user, "editor")
    db.delete(p); db.commit()
    return {"deleted": True, "id": post_id}


def _published_site(subdomain: str, db: Session) -> Site:
    site = db.query(Site).filter(Site.subdomain == subdomain).first()
    if not site or site.status != "published" or getattr(site, "deleted_at", None) is not None:
        raise HTTPException(404, "Site not found")
    return site


@router.get("/api/public/sites/{subdomain}/posts")
def public_posts(subdomain: str, db: Session = Depends(get_db)):
    site = _published_site(subdomain, db)
    return [post_out(p, db) for p in published_posts(db, site.id)]


@router.get("/api/public/sites/{subdomain}/posts/{slug}")
def public_post(subdomain: str, slug: str, db: Session = Depends(get_db)):
    site = _published_site(subdomain, db)
    p = (db.query(BlogPost)
         .filter(BlogPost.site_id == site.id, BlogPost.slug == slug,
                 BlogPost.status == "published").first())
    if not p:
        raise HTTPException(404, "Post not found")
    return post_out(p, db)
