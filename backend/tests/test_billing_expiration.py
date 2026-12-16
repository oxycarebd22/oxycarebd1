"""Regression tests for D1: expired subscription entitlement bypass.

Covered scenarios:
1. Active Pro subscription with future expiry → paid access works.
2. Expired Pro subscription (period ended) → Free limits enforced.
3. Free user creating a second site → blocked by plan limit.
4. Valid Pro user exceeding Free limits → allowed.
5. Canceled subscription with remaining paid period → access retained.
6. Missing or invalid period-end values → treated as expired.
7. Timezone boundary cases → UTC comparison.
8. Billing and entitlement consistency → queries agree.
"""
import os
import re
import sys
import uuid
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from app.models import Plan, Subscription, User, utcnow
from app.services.plans import effective_plan, get_active_subscription


def _register_and_verify(client, application, email, password="Password123!"):
    r = client.post("/api/auth/register", json={"name": "Test User", "email": email,
                                                "password": password})
    assert r.status_code == 200, r.text
    for entry in reversed(application.state.dev_outbox):
        if entry["to"] == email:
            m = re.search(r"token=([A-Za-z0-9_\-]+)", entry["body"])
            if m:
                client.post("/api/auth/verify-email", json={"token": m.group(1)})
                break
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _make_sub(db, user, plan, status="active", days_ahead=30, gateway="stripe",
              period="monthly", end=None):
    if end is None:
        end = utcnow() + timedelta(days=days_ahead)
    sub = Subscription(
        user_id=user.id, plan_id=plan.id, gateway=gateway,
        status=status, period=period,
        current_period_start=utcnow() - timedelta(days=1),
        current_period_end=end,
    )
    db.add(sub)
    db.commit()
    return sub


def _set_plan(db, db_user, plan):
    db_user.plan_id = plan.id
    db.commit()


def test_active_pro_future_expiry_grants_paid_access(make_client):
    """Active Pro with future expiry → can create up to 5 sites."""
    client, application = make_client()
    h = _register_and_verify(client, application,
                             f"active-{uuid.uuid4().hex[:8]}@example.com")
    user = client.get("/api/auth/me", headers=h).json()
    db = application.state.session_factory()
    try:
        db_user = db.get(User, user["id"])
        pro = db.query(Plan).filter(Plan.name == "Pro").first()
        _set_plan(db, db_user, pro)
        _make_sub(db, db_user, pro, status="active", days_ahead=30)
    finally:
        db.close()

    # effective_plan should return Pro
    db = application.state.session_factory()
    try:
        db_user = db.get(User, user["id"])
        plan = effective_plan(db, db_user)
        assert plan is not None
        assert plan.name == "Pro"
    finally:
        db.close()

    # Can create multiple sites (up to Pro limit of 5)
    for i in range(4):
        r = client.post("/api/sites", headers=h, json={
            "name": f"Site {i}",
            "subdomain": f"active-pro-{i}-{uuid.uuid4().hex[:6]}",
            "title": f"Site {i}", "hero_text": "x"})
        assert r.status_code == 200, f"site {i}: {r.text}"


def test_expired_pro_cannot_bypass_free_limits(make_client):
    """Expired Pro subscription → Free limits enforced (max 1 site)."""
    client, application = make_client()
    h = _register_and_verify(client, application,
                             f"expired-{uuid.uuid4().hex[:8]}@example.com")
    user = client.get("/api/auth/me", headers=h).json()
    db = application.state.session_factory()
    try:
        db_user = db.get(User, user["id"])
        pro = db.query(Plan).filter(Plan.name == "Pro").first()
        _set_plan(db, db_user, pro)
        # Expired subscription: period ended 10 days ago
        _make_sub(db, db_user, pro, status="active", days_ahead=-10)
        plan = effective_plan(db, db_user)
        assert plan is not None and plan.name == "Free", \
            "expired Pro must fall back to Free entitlements"
    finally:
        db.close()

    # First site OK (Free limit = 1)
    r = client.post("/api/sites", headers=h, json={
        "name": "Site One",
        "subdomain": f"expired-one-{uuid.uuid4().hex[:6]}",
        "title": "One", "hero_text": "x"})
    assert r.status_code == 200, r.text

    # Second site should be blocked (Free limit)
    r = client.post("/api/sites", headers=h, json={
        "name": "Site Two",
        "subdomain": f"expired-two-{uuid.uuid4().hex[:6]}",
        "title": "Two", "hero_text": "x"})
    assert r.status_code == 403, f"expected 403, got {r.status_code}: {r.text}"
    assert r.json()["code"] == "plan_limit_sites"


def test_free_user_second_site_blocked(make_client):
    """Free user creating a second site → blocked by plan limit."""
    client, application = make_client()
    h = _register_and_verify(client, application,
                             f"free2-{uuid.uuid4().hex[:8]}@example.com")
    # First site OK
    r = client.post("/api/sites", headers=h, json={
        "name": "Free One",
        "subdomain": f"free-one-{uuid.uuid4().hex[:6]}",
        "title": "One", "hero_text": "x"})
    assert r.status_code == 200, r.text
    # Second site blocked
    r = client.post("/api/sites", headers=h, json={
        "name": "Free Two",
        "subdomain": f"free-two-{uuid.uuid4().hex[:6]}",
        "title": "Two", "hero_text": "x"})
    assert r.status_code == 403
    assert r.json()["code"] == "plan_limit_sites"


def test_valid_pro_exceeds_free_limits(make_client):
    """Valid Pro user can exceed Free limits (create 2nd+ site)."""
    client, application = make_client()
    h = _register_and_verify(client, application,
                             f"validpro-{uuid.uuid4().hex[:8]}@example.com")
    user = client.get("/api/auth/me", headers=h).json()
    db = application.state.session_factory()
    try:
        db_user = db.get(User, user["id"])
        pro = db.query(Plan).filter(Plan.name == "Pro").first()
        _set_plan(db, db_user, pro)
        _make_sub(db, db_user, pro, status="active", days_ahead=30)
    finally:
        db.close()

    # Create 2 sites (Free limit is 1, Pro allows 5)
    for i in range(2):
        r = client.post("/api/sites", headers=h, json={
            "name": f"Pro Site {i}",
            "subdomain": f"validpro-{i}-{uuid.uuid4().hex[:6]}",
            "title": f"Pro {i}", "hero_text": "x"})
        assert r.status_code == 200, f"site {i}: {r.text}"


def test_canceled_subscription_retains_access_during_paid_period(make_client):
    """Canceled subscription with remaining paid period → access retained."""
    client, application = make_client()
    h = _register_and_verify(client, application,
                             f"canceled-{uuid.uuid4().hex[:8]}@example.com")
    user = client.get("/api/auth/me", headers=h).json()
    db = application.state.session_factory()
    try:
        db_user = db.get(User, user["id"])
        pro = db.query(Plan).filter(Plan.name == "Pro").first()
        _set_plan(db, db_user, pro)
        # Canceled but period still in the future (20 days)
        _make_sub(db, db_user, pro, status="canceled", days_ahead=20)
        plan = effective_plan(db, db_user)
        assert plan is not None, "canceled subscription with remaining period must grant access"
        assert plan.name == "Pro"
    finally:
        db.close()

    # Can create a second site
    r = client.post("/api/sites", headers=h, json={
        "name": "Canceled Site 2",
        "subdomain": f"canceled-2-{uuid.uuid4().hex[:6]}",
        "title": "Two", "hero_text": "x"})
    assert r.status_code == 200, r.text


def test_canceled_subscription_ended_period_expired(make_client):
    """Canceled subscription with ended period → Free limits enforced."""
    client, application = make_client()
    h = _register_and_verify(client, application,
                             f"canceledend-{uuid.uuid4().hex[:8]}@example.com")
    user = client.get("/api/auth/me", headers=h).json()
    db = application.state.session_factory()
    try:
        db_user = db.get(User, user["id"])
        pro = db.query(Plan).filter(Plan.name == "Pro").first()
        _set_plan(db, db_user, pro)
        # Canceled and period ended 5 days ago
        _make_sub(db, db_user, pro, status="canceled", days_ahead=-5)
        plan = effective_plan(db, db_user)
        assert plan is not None and plan.name == "Free", \
            "ended canceled subscription must fall back to Free"
    finally:
        db.close()

    # First site OK
    r = client.post("/api/sites", headers=h, json={
        "name": "One",
        "subdomain": f"canceledend-one-{uuid.uuid4().hex[:6]}",
        "title": "One", "hero_text": "x"})
    assert r.status_code == 200, r.text
    # Second site blocked
    r = client.post("/api/sites", headers=h, json={
        "name": "Two",
        "subdomain": f"canceledend-two-{uuid.uuid4().hex[:6]}",
        "title": "Two", "hero_text": "x"})
    assert r.status_code == 403
    assert r.json()["code"] == "plan_limit_sites"


def test_missing_period_end_treated_as_expired(make_client):
    """Period-end in the distant past → treated as expired (defensive).

    The `current_period_end` column is NOT NULL, so a genuinely missing value
    cannot be inserted. A far-past end date exercises the same defensive path.
    """
    client, application = make_client()
    h = _register_and_verify(client, application,
                             f"missingend-{uuid.uuid4().hex[:8]}@example.com")
    user = client.get("/api/auth/me", headers=h).json()
    db = application.state.session_factory()
    try:
        db_user = db.get(User, user["id"])
        pro = db.query(Plan).filter(Plan.name == "Pro").first()
        _set_plan(db, db_user, pro)
        # Period ended long ago → expired
        _make_sub(db, db_user, pro, status="active",
                  end=utcnow() - timedelta(days=365))
        plan = effective_plan(db, db_user)
        assert plan is None or (plan.price_bdt or 0) <= 0, \
            "expired subscription must fall back to Free"
    finally:
        db.close()


def test_timezone_boundary_utc_comparison(make_client):
    """Period end exactly at now → expired (strict > comparison)."""
    client, application = make_client()
    h = _register_and_verify(client, application,
                             f"boundary-{uuid.uuid4().hex[:8]}@example.com")
    user = client.get("/api/auth/me", headers=h).json()
    db = application.state.session_factory()
    try:
        db_user = db.get(User, user["id"])
        pro = db.query(Plan).filter(Plan.name == "Pro").first()
        _set_plan(db, db_user, pro)
        # Period ends exactly now (boundary) → should be expired (end > now is False)
        sub = Subscription(
            user_id=db_user.id, plan_id=pro.id, gateway="stripe",
            status="active", period="monthly",
            current_period_start=utcnow() - timedelta(days=30),
            current_period_end=utcnow(),
        )
        db.add(sub)
        db.commit()
        plan = effective_plan(db, db_user)
        assert plan is not None and plan.name == "Free", \
            "period end exactly now must fall back to Free"
    finally:
        db.close()


def test_billing_and_entitlement_consistency(make_client):
    """Subscription and billing queries agree on plan status."""
    client, application = make_client()
    h = _register_and_verify(client, application,
                             f"consistent-{uuid.uuid4().hex[:8]}@example.com")
    user = client.get("/api/auth/me", headers=h).json()
    db = application.state.session_factory()
    try:
        db_user = db.get(User, user["id"])
        pro = db.query(Plan).filter(Plan.name == "Pro").first()
        _set_plan(db, db_user, pro)
        _make_sub(db, db_user, pro, status="active", days_ahead=30)

        # effective_plan should return Pro
        plan = effective_plan(db, db_user)
        assert plan is not None
        assert plan.name == "Pro"

        # me/usage should show Pro
        usage = client.get("/api/me/usage", headers=h).json()
        assert usage["plan"] == "Pro"
        assert usage["sites"]["limit"] == 5
    finally:
        db.close()
