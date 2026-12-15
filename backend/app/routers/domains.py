"""M3 custom domains API + Caddy on-demand TLS ask endpoint."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import CustomDomain, Site, User
from ..services.domains import (
    domain_out,
    new_domain,
    normalize_domain,
    require_custom_domain_plan,
    verify_domain,
)
from ..services.members import get_accessible_site, require_site_role

router = APIRouter()


class DomainIn(BaseModel):
    domain: str = Field(min_length=4, max_length=300)


def _owned(site_id: int, db: Session, user: User) -> Site:
    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, "owner")
    return site


@router.post("/api/sites/{site_id}/domains")
def add_domain(site_id: int, body: DomainIn, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    site = _owned(site_id, db, user)
    require_custom_domain_plan(db, user)
    cd = new_domain(db, site, normalize_domain(body.domain))
    return domain_out(cd)


@router.get("/api/sites/{site_id}/domains")
def list_domains(site_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    site = get_accessible_site(site_id, db, user)
    require_site_role(db, site, user, "editor")
    rows = (db.query(CustomDomain).filter(CustomDomain.site_id == site.id)
            .order_by(CustomDomain.id).all())
    return [domain_out(c) for c in rows]


@router.post("/api/sites/{site_id}/domains/{domain_id}/verify")
def verify_site_domain(site_id: int, domain_id: int, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    site = _owned(site_id, db, user)
    cd = db.get(CustomDomain, domain_id)
    if not cd or cd.site_id != site.id:
        raise HTTPException(404, "Domain not found")
    return domain_out(verify_domain(db, cd))


@router.delete("/api/sites/{site_id}/domains/{domain_id}")
def delete_domain(site_id: int, domain_id: int, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    site = _owned(site_id, db, user)
    cd = db.get(CustomDomain, domain_id)
    if not cd or cd.site_id != site.id:
        raise HTTPException(404, "Domain not found")
    db.delete(cd); db.commit()
    return {"deleted": True, "id": domain_id}


@router.get("/api/domains/check")
def check_domain(domain: str, db: Session = Depends(get_db)):
    """Caddy on-demand TLS ask endpoint: 200 only for active custom domains."""
    cd = db.query(CustomDomain).filter(
        CustomDomain.domain == (domain or "").strip().lower(),
        CustomDomain.status == "active").first()
    if cd:
        return {"ok": True, "domain": cd.domain}
    return JSONResponse({"ok": False}, status_code=404)
