"""DB init: migrate + seed plans/bootstrap admin for one app (Wave 1/2)."""
from .. import config
from ..models import Plan, User, utcnow
from ..security import hash_password


def _apply(settings) -> None:
    settings.apply_to_module(config)
    config._applied_settings_id = id(settings)


def seed(db, settings) -> None:
    if db.query(Plan).count() == 0:
        db.add_all([
            Plan(name="Free", price_bdt=0, price_usd=0, max_sites=1, storage_mb=100, custom_domain="no"),
            Plan(name="Pro", price_bdt=499, price_usd=900, max_sites=5, storage_mb=5120, custom_domain="yes"),
            Plan(name="Business", price_bdt=1499, price_usd=2500, max_sites=25, storage_mb=25600, custom_domain="yes"),
        ])
        db.commit()
    if db.query(User).filter(User.email == settings.bootstrap_admin_email).first() is None:
        free = db.query(Plan).filter(Plan.name == "Free").first()
        db.add(User(
            name=settings.bootstrap_admin_name,
            email=settings.bootstrap_admin_email,
            hashed_password=hash_password(settings.bootstrap_admin_password),
            role="super_admin",
            plan_id=free.id if free else None,
            email_verified_at=utcnow(),
            must_change_password=(settings.bootstrap_admin_password == config.DEFAULT_ADMIN_PASSWORD),
        ))
        db.commit()


def init_db_for(settings, engine, session_factory) -> None:
    config.validate_config(settings)
    _apply(settings)
    settings.ensure_dirs()
    if settings.database_url.startswith("sqlite") or settings.auto_migrate:
        from ..migrate import run_migrations

        run_migrations(engine, database_url=settings.database_url)
    # AUTO_MIGRATE=false is an explicit operator-managed database mode:
    # application startup must not use create_all or silently alter a schema.
    db = session_factory()
    try:
        seed(db, settings)
        _backfill(db)
    finally:
        db.close()


def _backfill(db) -> None:
    """Wave 2/3 idempotent backfills: media public ids, unified invoices,
    republish published sites so pages reference public media URLs."""
    import secrets
    import string

    from ..models import Media, Site
    from .invoices import backfill_invoices
    from .publish import write_published

    alphabet = string.ascii_letters + string.digits
    changed = False
    for m in db.query(Media).all():
        if not getattr(m, "public_id", None):
            m.public_id = "".join(secrets.choice(alphabet) for _ in range(12))
            changed = True
    if changed:
        db.commit()
    backfill_invoices(db)
    for s in db.query(Site).filter(Site.status == "published").all():
        if getattr(s, "deleted_at", None) is None:
            try:
                write_published(s, db)
            except Exception:
                pass
