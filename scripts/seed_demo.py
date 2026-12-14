#!/usr/bin/env python
"""Seed clearly-marked demo data for local development.

Creates demo users/sites/a paid invoice/stats rows so dashboards render
populated charts. Refuses to run when APP_ENV=production. Demo markers:
emails contain "@demo.example.com", names start with "Demo", subdomain
is "demo-shop". Safe to re-run (idempotent per demo email/source).
"""
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))


def seed_demo_data(db, settings):
    import json
    from datetime import date

    from app.models import Invoice, Plan, Site, SiteStatDaily, Subscription, User, utcnow
    from app.security import hash_password
    from app.services.invoices import create_invoice

    counts = {"users": 0, "sites": 0, "invoices": 0, "stat_rows": 0}
    pro = db.query(Plan).filter(Plan.name == "Pro").first()
    free = db.query(Plan).filter(Plan.name == "Free").first()
    demo_users = []
    for i in (1, 2):
        email = f"demo{i}@demo.example.com"
        u = db.query(User).filter(User.email == email).first()
        if u is None:
            u = User(name=f"Demo User {i}", email=email,
                     hashed_password=hash_password("DemoPass123!"),
                     role="user", plan_id=pro.id if (i == 1 and pro) else (free.id if free else None),
                     email_verified_at=utcnow())
            db.add(u)
            db.flush()
            counts["users"] += 1
        demo_users.append(u)
    owner = demo_users[0]
    site = db.query(Site).filter(Site.subdomain == "demo-shop").first()
    if site is None:
        site = Site(owner_id=owner.id, name="Demo Shop", subdomain="demo-shop", template="shop",
                    title="Demo Shop", hero_text="Demo storefront for local evaluation",
                    color="#2563eb", source_lang="en", status="published", published_at=utcnow())
        db.add(site)
        db.flush()
        counts["sites"] += 1
    # Paid invoice + active subscription for owner (source-idempotent).
    exists = db.query(Invoice).filter(Invoice.source_type == "demo_seed",
                                      Invoice.source_id == owner.id).first()
    if exists is None and pro is not None:
        create_invoice(db, owner.id, pro.id, int(pro.price_bdt) * 100, "BDT",
                       method="demo_seed", gateway="manual", source_type="demo_seed",
                       source_id=owner.id, issued_at=utcnow())
        counts["invoices"] += 1
    sub = db.query(Subscription).filter(Subscription.user_id == owner.id).first()
    if sub is None and pro is not None:
        db.add(Subscription(user_id=owner.id, plan_id=pro.id, gateway="manual",
                            gateway_subscription_id=f"demo-sub-{owner.id}", status="active",
                            current_period_start=utcnow() - timedelta(days=3),
                            current_period_end=utcnow() + timedelta(days=27)))
    # Seven days of demo stats so charts have shape.
    for delta in range(6, -1, -1):
        day = date.today() - timedelta(days=delta)
        row = db.query(SiteStatDaily).filter(SiteStatDaily.site_id == site.id,
                                             SiteStatDaily.day == day).first()
        if row is None:
            views = 40 + (6 - delta) * 13
            db.add(SiteStatDaily(site_id=site.id, day=day, views=views,
                                 uniques=max(1, views // 3), bots=2,
                                 referrers=json.dumps({"google.com": views // 2, "direct": views // 2}),
                                 devices=json.dumps({"desktop": views // 2, "mobile": views - views // 2})))
            counts["stat_rows"] += 1
    db.commit()
    return counts


def main():
    from app.config import Settings
    from app.main import create_app, init_db_for

    settings = Settings.from_env()
    if settings.app_env == "production":
        print("seed_demo refuses to run in production (APP_ENV=production).")
        return 1
    application = create_app(settings)
    init_db_for(settings, application.state.engine, application.state.session_factory)
    db = application.state.session_factory()
    try:
        counts = seed_demo_data(db, settings)
    finally:
        db.close()
    print(f"demo seed done: {counts} (marker: @demo.example.com / demo-shop)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
