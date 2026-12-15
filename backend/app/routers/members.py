"""M7 members API: invite / accept / list / update / remove (owner-managed)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import config
from ..deps import get_current_user, get_db
from ..models import Site, SiteMember, User
from ..services.email import send_email
from ..services.members import (
    accept_invite,
    create_invite,
    get_accessible_site,
    member_out,
    require_site_role,
    site_role_for,
)

router = APIRouter()


class InviteIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    role: str = "content"  # editor|content|viewer


class RoleIn(BaseModel):
    role: str


class AcceptIn(BaseModel):
    token: str = Field(min_length=8, max_length=200)


def _get_member(site_id: int, member_id: int, db: Session) -> SiteMember:
    m = db.get(SiteMember, member_id)
    if not m or m.site_id != site_id:
        raise HTTPException(404, "Member not found")
    return m


@router.get("/api/sites/{site_id}/members")
def list_members(site_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, "editor")
    rows = (db.query(SiteMember).filter(SiteMember.site_id == site.id)
            .order_by(SiteMember.id).all())
    return [member_out(m) for m in rows]


@router.post("/api/sites/{site_id}/members")
def invite_member(site_id: int, body: InviteIn, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, "owner")
    m, raw = create_invite(db, site, user, body.email, body.role)
    link = (f"{config.PUBLIC_SCHEME}://{config.BASE_DOMAIN}/app"
            f"?invite={raw}&site={site.id}")
    try:
        send_email(m.email, f"You are invited to {site.name} on OxyCare BD",
                   f"Hi,\n\n{user.name} invited you to collaborate on '{site.name}' "
                   f"as {m.role} on OxyCare BD.\n\nAccept your invite:\n{link}\n\n"
                   f"If you did not expect this, ignore this email.",
                   outbox=getattr(request.app.state, "dev_outbox", None))
    except Exception:
        pass  # token is also returned to the inviter for manual sharing
    return {**member_out(m), "invite_token": raw, "invite_link": link}


@router.post("/api/sites/{site_id}/members/accept")
def accept_member_invite(site_id: int, body: AcceptIn, db: Session = Depends(get_db),
                         user: User = Depends(get_current_user)):
    site = db.get(Site, site_id)
    if not site or getattr(site, "deleted_at", None) is not None:
        raise HTTPException(404, "Site not found")
    m = accept_invite(db, site_id, body.token, user)
    return {**member_out(m), "my_role": site_role_for(db, site, user)}


@router.put("/api/sites/{site_id}/members/{member_id}")
def update_member(site_id: int, member_id: int, body: RoleIn, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, "owner")
    if body.role not in ("editor", "content", "viewer"):
        raise HTTPException(422, "role must be editor, content or viewer")
    m = _get_member(site_id, member_id, db)
    m.role = body.role
    db.commit(); db.refresh(m)
    return member_out(m)


@router.delete("/api/sites/{site_id}/members/{member_id}")
def remove_member(site_id: int, member_id: int, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, "owner")
    m = _get_member(site_id, member_id, db)
    db.delete(m); db.commit()
    return {"deleted": True, "id": member_id}
