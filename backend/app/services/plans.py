"""Plan-limit + email-verification enforcement (Wave 2.4 / 2.10).

Over-limit policy after downgrade (also docs/DECISIONS.md): existing sites
keep working; creating a site, or newly publishing a draft site, beyond
the limit is blocked with a structured error and the UI shows an
"over limit" notice (Wave 4).

Subscription expiration is validated in `effective_plan()` so that the
scheduler is never the only mechanism preventing expired paid access.
All paid entitlement checks flow through this function.
"""
from datetime import timezone

from sqlalchemy import func

from ..errors import ApiError
from ..models import Media, Plan, Site, Subscription, utcnow


def _aware(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def get_active_subscription(db, user) -> Subscription | None:
    """Return the user's subscription only if it currently grants paid access.

    A subscription grants paid access when:
      - status is "active" and current_period_end is in the future, or
      - status is "canceled" but current_period_end is in the future
        (paid period remains after cancellation), or
      - status is "past_due" and current_period_end is in the future
        (grace period while payment is retried).

    Returns None for: no subscription, expired status, or a period that has
    ended. Missing current_period_end is treated as expired.
    """
    if user is None:
        return None
    sub = db.query(Subscription).filter(Subscription.user_id == user.id).first()
    if sub is None:
        return None
    end = _aware(getattr(sub, "current_period_end", None))
    now = utcnow()
    if end is None:
        return None
    if sub.status in {"active", "past_due", "canceled"} and end > now:
        return sub
    return None


def effective_plan(db, user) -> Plan | None:
    """Return the plan the user is currently entitled to.

    Free plan always applies. Paid plans (Pro/Business) require an active,
    non-expired subscription; when the subscription has expired or is missing,
    the user falls back to Free entitlements so the scheduler is never the only
    mechanism preventing expired paid access.
    """
    if user is None or not getattr(user, "plan_id", None):
        return None
    plan = db.get(Plan, user.plan_id)
    if plan is None:
        return None
    # Free plan always applies (price_bdt == 0 and price_usd == 0).
    if (plan.price_bdt or 0) <= 0 and (plan.price_usd or 0) <= 0:
        return plan
    # Paid plans require an active, non-expired subscription.
    sub = get_active_subscription(db, user)
    if sub is None:
        # Paid subscription expired/missing → fall back to Free entitlements.
        free = db.query(Plan).filter(Plan.name == "Free").first()
        return free
    return plan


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
    total = db.query(func.coalesce(func.sum(Media.size_bytes), 0)).filter(Media.owner_id == user_id).scalar()
    return int(total or 0)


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
