"""M3 custom domains: normalization, plan gate, DNS-TXT verification."""
import re
import secrets

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import config
from ..models import CustomDomain, Site, User, utcnow
from .plans import effective_plan

_HOST_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$")


def normalize_domain(raw: str) -> str:
    d = (raw or "").strip().lower()
    for prefix in ("https://", "http://"):
        if d.startswith(prefix):
            d = d[len(prefix):]
            break
    d = d.split("/")[0].split(":")[0].rstrip(".")
    if not _HOST_RE.match(d):
        raise HTTPException(422, "Enter a valid domain like example.com")
    base = (config.BASE_DOMAIN or "").split(":")[0].lower()
    if base and (d == base or d.endswith("." + base)):
        raise HTTPException(422, "Subdomains of the platform domain are managed automatically — use your own domain")
    return d


def require_custom_domain_plan(db: Session, user: User) -> None:
    plan = effective_plan(db, user)
    if plan is not None and (plan.custom_domain or "") != "yes":
        raise HTTPException(403, "Custom domains need the Pro or Business plan")


def dns_txt_values(hostname: str) -> list[str]:
    """TXT records for hostname via dnspython; fail-closed ([] on any error)."""
    try:
        import dns.resolver

        answers = dns.resolver.resolve(hostname, "TXT", lifetime=5)
        values = []
        for ans in answers:
            for part in ans.strings:
                values.append(part.decode() if isinstance(part, bytes) else str(part))
        return values
    except Exception:
        return []


def verify_domain(db: Session, cd: CustomDomain) -> CustomDomain:
    values = dns_txt_values(f"_oxy-verify.{cd.domain}")
    if cd.token and cd.token in values:
        cd.status = "active"
        cd.verified_at = utcnow()
    else:
        cd.status = "failed"
    db.commit()
    db.refresh(cd)
    return cd


def new_domain(db: Session, site: Site, domain: str) -> CustomDomain:
    dup = db.query(CustomDomain).filter(CustomDomain.domain == domain).first()
    if dup:
        raise HTTPException(409, "This domain is already connected to a site")
    cd = CustomDomain(site_id=site.id, domain=domain, status="pending",
                      token=secrets.token_urlsafe(24))
    db.add(cd)
    db.commit()
    db.refresh(cd)
    return cd


def domain_out(cd: CustomDomain) -> dict:
    return {
        "id": cd.id, "site_id": cd.site_id, "domain": cd.domain, "status": cd.status,
        "token": cd.token, "verify_host": f"_oxy-verify.{cd.domain}",
        "verified_at": cd.verified_at.isoformat() if cd.verified_at else None,
        "created_at": cd.created_at.isoformat() if cd.created_at else None,
    }
