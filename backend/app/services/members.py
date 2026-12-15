"""M7 site membership: roles (owner > editor > content > viewer), invites.

Staff semantics stay consistent with get_owned_site: admin/super_admin act as
owner, employee as editor. Regular users must own the site or hold an active
member row; non-members get 404 (existence is not leaked).
"""
import hashlib
import secrets
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import Site, SiteMember, User, utcnow

SITE_ROLES = {"editor", "content", "viewer"}
ROLE_RANK = {"viewer": 1, "content": 2, "editor": 3, "owner": 4}
INVITE_DAYS = 7


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def site_role_for(db: Session, site: Site, user: User) -> str | None:
    if site.owner_id == user.id:
        return "owner"
    if user.role == "super_admin":
        return "owner"
    if user.role in {"admin", "regional_manager"}:
        return "owner"
    if user.role in {"employee", "content_editor"}:
        return "editor"
    row = (db.query(SiteMember)
           .filter(SiteMember.site_id == site.id, SiteMember.user_id == user.id,
                   SiteMember.status == "active").first())
    return row.role if row else None


def require_site_role(db: Session, site: Site, user: User, minimum: str) -> str:
    role = site_role_for(db, site, user)
    if role is None:
        raise HTTPException(404, "Site not found")
    if ROLE_RANK.get(role, 0) < ROLE_RANK[minimum]:
        raise HTTPException(403, f"This action requires the {minimum} role on this site")
    return role


def get_accessible_site(site_id: int, db: Session, user: User) -> Site:
    s = db.get(Site, site_id)
    if not s or getattr(s, "deleted_at", None) is not None:
        raise HTTPException(404, "Site not found")
    if site_role_for(db, s, user) is None:
        raise HTTPException(404, "Site not found")
    return s


def member_out(m: SiteMember) -> dict:
    return {
        "id": m.id, "site_id": m.site_id, "user_id": m.user_id, "email": m.email,
        "role": m.role, "status": m.status,
        "expires_at": m.expires_at.isoformat() if m.expires_at else None,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


def create_invite(db: Session, site: Site, inviter: User, email: str, role: str) -> tuple[SiteMember, str]:
    if role not in SITE_ROLES:
        raise HTTPException(422, f"role must be one of {sorted(SITE_ROLES)}")
    email = (email or "").strip().lower()
    import re as _re

    if not _re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "Invalid email address")
    owner = db.get(User, site.owner_id)
    if owner and owner.email.lower() == email:
        raise HTTPException(422, "The site owner is already on this site")
    dup = db.query(SiteMember).filter(SiteMember.site_id == site.id, SiteMember.email == email).first()
    if dup:
        raise HTTPException(409, "This email already has a pending invite or membership")
    raw = secrets.token_urlsafe(32)
    m = SiteMember(site_id=site.id, email=email, role=role, status="pending",
                   token_hash=hash_token(raw), invited_by=inviter.id,
                   expires_at=utcnow() + timedelta(days=INVITE_DAYS))
    db.add(m)
    db.commit()
    db.refresh(m)
    return m, raw


def accept_invite(db: Session, site_id: int, raw_token: str, user: User) -> SiteMember:
    m = (db.query(SiteMember)
         .filter(SiteMember.site_id == site_id, SiteMember.status == "pending",
                 SiteMember.token_hash == hash_token(raw_token or "")).first())
    if not m:
        raise HTTPException(404, "Invite not found")
    if m.email.lower() != user.email.lower():
        raise HTTPException(403, "This invite was sent to a different email address")
    if m.expires_at is not None:
        exp = m.expires_at if m.expires_at.tzinfo else m.expires_at.replace(tzinfo=None)
        now = utcnow().replace(tzinfo=None)
        if now > exp:
            raise HTTPException(410, "Invite has expired")
    m.user_id = user.id
    m.status = "active"
    m.token_hash = None
    m.expires_at = None
    m.updated_at = utcnow()
    db.commit()
    db.refresh(m)
    return m
