"""Plan-limit + email-verification enforcement (Wave 2.4 / 2.10).

Over-limit policy after downgrade (also docs/DECISIONS.md): existing sites
keep working; creating a site, or newly publishing a draft site, beyond
the limit is blocked with a structured error and the UI shows an
"over limit" notice (Wave 4)."""
from ..errors import ApiError
from ..models import Media, Plan, Site, Subscription


def effective_plan(db, user) -> Plan | None:
    if user is None:
        return None
    subscription = db.query(Subscription).filter(
        Subscription.user_id == user.id,
        Subscription.status == "active",
    ).first()
    if subscription and subscription.plan_id:
        plan = db.get(Plan, subscription.plan_id)
        if plan is not None:
            return plan
    if not getattr(user, "plan_id", None):
        return None
    return db.get(Plan, user.plan_id)


def require_verified(user) -> None:
    if getattr(user, "email_verified_at", None) is None:
        raise ApiError(403, "Email not verified", code="email_not_verified")


def sites_used(db, user_id: int) -> int:
    q = db.query(Site).filter(Site.owner_id == user_id)
    deleted_at = getattr(Site, "deleted_at", None)
    if deleted_at is not None:
        q = q.filter(deleted_at.is_(None))
    return q.count()


def published_used(db, user_id: int) -> int:
    q = db.query(Site).filter(Site.owner_id == user_id, Site.status == "published")
    deleted_at = getattr(Site, "deleted_at", None)
    if deleted_at is not None:
        q = q.filter(deleted_at.is_(None))
    return q.count()


def storage_used_bytes(db, user_id: int) -> int:
    return sum(m.size_bytes or 0 for m in db.query(Media).filter(Media.owner_id == user_id).all())


def check_site_limit(db, user) -> None:
    plan = effective_plan(db, user)
    if plan is None:
        return
    used = sites_used(db, user.id)
    if used >= (plan.max_sites or 0):
        raise ApiError(403, "Site limit reached for your plan", code="plan_limit_sites",
                       params={"limit": plan.max_sites, "used": used, "plan": plan.name})


def check_publish_limit(db, user, site) -> None:
    if site.status == "published":
        return
    plan = effective_plan(db, user)
    if plan is None:
        return
    used = published_used(db, user.id)
    if used >= (plan.max_sites or 0):
        raise ApiError(403, "Site limit reached for your plan", code="plan_limit_sites",
                       params={"limit": plan.max_sites, "used": used, "plan": plan.name})


def check_storage_limit(db, user, incoming_bytes: int) -> None:
    plan = effective_plan(db, user)
    if plan is None:
        return
    used_mb = storage_used_bytes(db, user.id) / (1024 * 1024)
    limit_mb = plan.storage_mb or 0
    if used_mb + (incoming_bytes / (1024 * 1024)) > limit_mb:
        raise ApiError(403, "Storage limit reached for your plan", code="plan_limit_storage",
                       params={"limit": limit_mb, "used": round(used_mb, 2), "plan": plan.name})
