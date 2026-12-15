"""Admin analytics overview with the exact definitions of Wave 5.3.

Every number is computed server-side from real tables; aggregates are
cached in memory for 60 seconds. Currencies are never added together.
Ranges: 7d | 30d | 90d, with previous-period values for deltas.
"""
import time
from datetime import datetime, timedelta, timezone

_cache: dict = {}
CACHE_TTL = 60


def _aware(dt):
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _delta(value, previous):
    if previous in (None, 0):
        return None
    return round((value - previous) / abs(previous) * 100, 1)


def compute_overview(db, range_name: str = "30d") -> dict:
    cached = _cache.get(range_name)
    if cached and time.time() - cached[0] < CACHE_TTL:
        return cached[1]
    from ..models import ContactMessage, Invoice, PaymentOrder, Plan, Site, Subscription, Ticket, User

    days = {"7d": 7, "30d": 30, "90d": 90}.get(range_name, 30)
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)
    prev_start = start - timedelta(days=days)

    plans = {p.id: p for p in db.query(Plan).all()}
    subs = db.query(Subscription).all()
    invoices = [i for i in db.query(Invoice).all() if i.status == "paid"]
    users = db.query(User).all()
    sites = db.query(Site).all()

    def mrr(as_of):
        bdt = usd = 0
        for s in subs:
            end = _aware(s.current_period_end)
            born = _aware(s.current_period_start) or _aware(s.created_at)
            if s.status == "active" and end is not None and end > as_of and (born is None or born <= as_of):
                plan = plans.get(s.plan_id)
                if plan:
                    bdt += plan.price_bdt or 0
                    usd += plan.price_usd or 0
        return {"BDT": bdt, "USD": usd}

    mrr_now = mrr(now)
    mrr_prev = mrr(start)

    def revenue(lo, hi):
        out = {"BDT": 0, "USD": 0}
        series = {}
        day = lo.date()
        while day <= hi.date():
            series[day] = {"BDT": 0, "USD": 0}
            day += timedelta(days=1)
        for inv in invoices:
            issued = _aware(inv.issued_at) or _aware(inv.created_at)
            if issued is None or not (lo <= issued <= hi):
                continue
            out[inv.currency] = out.get(inv.currency, 0) + (inv.amount_minor or 0)
            if issued.date() in series:
                series[issued.date()][inv.currency] += inv.amount_minor or 0
        return out, [{"day": d.isoformat(), "BDT": v["BDT"], "USD": v["USD"]}
                      for d, v in sorted(series.items())]

    rev_now, rev_series = revenue(start, now)
    rev_prev, _ = revenue(prev_start, start)

    new_users = sum(1 for u in users if _aware(u.created_at) and start <= _aware(u.created_at) <= now)
    new_users_prev = sum(1 for u in users if _aware(u.created_at) and prev_start <= _aware(u.created_at) < start)
    live_sites = [s for s in sites if getattr(s, "deleted_at", None) is None]
    active_sites = sum(1 for s in live_sites if s.status == "published")
    active_sites_prev = sum(1 for s in live_sites if s.status == "published"
                            and _aware(s.published_at) and _aware(s.published_at) <= start)

    paid_user_ids = {i.user_id for i in invoices}
    conv_count = len(paid_user_ids)
    expired_in_range = [s for s in subs if s.status == "expired"
                        and _aware(s.current_period_end) and start <= _aware(s.current_period_end) <= now]
    active_at_start = sum(1 for s in subs
                          if (_aware(s.current_period_start) or _aware(s.created_at)) is not None
                          and (_aware(s.current_period_start) or _aware(s.created_at)) < start
                          and _aware(s.current_period_end) and _aware(s.current_period_end) >= start)
    churn = round(len(expired_in_range) / active_at_start * 100, 1) if active_at_start else 0.0

    site_owner_ids = {s.owner_id for s in live_sites}
    published_owner_ids = {s.owner_id for s in live_sites if _aware(s.published_at) is not None}
    funnel = {
        "registered": len(users),
        "created_site": len(site_owner_ids),
        "published": len(published_owner_ids),
        "paid": conv_count,
    }
    result = {
        "range": range_name,
        "mrr": {cur: {"value": mrr_now[cur], "previous": mrr_prev[cur], "delta_pct": _delta(mrr_now[cur], mrr_prev[cur])}
                for cur in ("BDT", "USD")},
        "revenue": {cur: {"value_minor": rev_now.get(cur, 0), "previous_minor": rev_prev.get(cur, 0),
                          "delta_pct": _delta(rev_now.get(cur, 0), rev_prev.get(cur, 0))}
                    for cur in ("BDT", "USD")},
        "revenue_series": rev_series,
        "new_users": {"value": new_users, "previous": new_users_prev, "delta_pct": _delta(new_users, new_users_prev)},
        "active_sites": {"value": active_sites, "previous": active_sites_prev,
                         "delta_pct": _delta(active_sites, active_sites_prev)},
        "conversion": {"paid_users": conv_count, "total_users": len(users),
                       "value": round(conv_count / len(users) * 100, 1) if users else 0.0},
        "churn": {"expired": len(expired_in_range), "active_at_start": active_at_start, "value": churn},
        "funnel": funnel,
        "open_tickets": db.query(Ticket).filter(Ticket.status == "open").count(),
        "pending_manual_payments": db.query(PaymentOrder).filter(PaymentOrder.status == "pending").count(),
        "new_contact_messages": db.query(ContactMessage).filter(ContactMessage.status == "new").count(),
        "definitions": {
            "mrr": "Sum of monthly plan price for subscriptions active with current_period_end in the future (per currency).",
            "revenue": "Sum of paid invoices per day (per currency, amount_minor).",
            "conversion": "Users with at least one paid invoice / all users.",
            "churn": "Subscriptions expired in range / subscriptions active at range start.",
            "funnel": "Registered -> created a site -> published a site -> paid.",
        },
    }
    _cache[range_name] = (time.time(), result)
    return result
