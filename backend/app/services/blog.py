"""Blog/CMS-lite posts: slugs, validation, presenter."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import BlogPost, Media, Site, User, utcnow
from .members import get_accessible_site, require_site_role
from .products import product_slug

POST_STATUSES = {"draft", "published"}


def unique_post_slug(db: Session, site_id: int, wanted: str, exclude_id: int | None = None) -> str:
    base = product_slug(wanted)[:120].strip("-") or "post"
    slug, n = base, 2
    while True:
        q = db.query(BlogPost).filter(BlogPost.site_id == site_id, BlogPost.slug == slug)
        if exclude_id is not None:
            q = q.filter(BlogPost.id != exclude_id)
        if q.first() is None:
            return slug
        slug = f"{base[:110]}-{n}"
        n += 1


def validate_post_fields(db: Session, user: User, data: dict) -> None:
    status = data.get("status")
    if status is not None and status not in POST_STATUSES:
        raise HTTPException(422, "status must be draft or published")
    cover = data.get("cover_media_id")
    if cover:
        m = db.get(Media, cover)
        if not m or (user.role == "user" and m.owner_id != user.id):
            raise HTTPException(404, "Cover image not found")


def apply_status(post: BlogPost, new_status: str | None) -> None:
    if new_status is None:
        return
    if new_status == "published" and post.published_at is None:
        post.published_at = utcnow()
    post.status = new_status


def get_site(site_id: int, db: Session, user: User, minimum: str = "viewer") -> Site:
    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, minimum)
    return site


def get_post(site_id: int, post_id: int, db: Session, user: User, minimum: str = "viewer") -> BlogPost:
    get_site(site_id, db, user, minimum)
    p = db.get(BlogPost, post_id)
    if not p or p.site_id != site_id:
        raise HTTPException(404, "Post not found")
    return p


def published_posts(db: Session, site_id: int) -> list[BlogPost]:
    return (db.query(BlogPost)
            .filter(BlogPost.site_id == site_id, BlogPost.status == "published")
            .order_by(BlogPost.published_at.desc(), BlogPost.id.desc()).all())


def excerpt(body: str, cap: int = 160) -> str:
    text = " ".join((body or "").split())
    return text[:cap]


def post_out(p: BlogPost, db: Session | None = None) -> dict:
    cover_url = ""
    if db is not None and p.cover_media_id:
        m = db.get(Media, p.cover_media_id)
        if m is not None:
            cover_url = f"/media/{getattr(m, 'public_id', None) or m.id}"
    return {
        "id": p.id, "site_id": p.site_id, "slug": p.slug, "title": p.title,
        "body": p.body or "", "excerpt": excerpt(p.body or ""),
        "cover_media_id": p.cover_media_id, "cover_url": cover_url,
        "status": p.status,
        "url": f"post-{p.slug}.html" if p.status == "published" else None,
        "published_at": p.published_at.isoformat() if p.published_at else None,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }
