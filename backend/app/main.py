"""App factory + wiring only (<150 lines; logic lives in routers/services)."""
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from . import config
from .config import Settings
from .database import Base, make_engine, make_session_factory
from .errors import envelope
from .models import Plan, User, utcnow  # noqa: F401  (utcnow re-exported for tests)
from .security import hash_password
from .services.billing import format_amount  # noqa: F401  (re-exported for tests)

logger = logging.getLogger("oxycarebd")


def _apply(settings) -> None:
    settings.apply_to_module(config)
    config._applied_settings_id = id(settings)


class _RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        settings = getattr(request.app.state, "settings", None)
        if settings is not None and getattr(config, "_applied_settings_id", None) != id(settings):
            # Sync legacy config globals only when the active app changes,
            # so test monkeypatching of config.* between requests survives.
            settings.apply_to_module(config)
            config._applied_settings_id = id(settings)
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = request_id
        start = time.time()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logger.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code,
                    (time.time() - start) * 1000)
        return response


def _seed(db, settings: Settings) -> None:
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
        ))
        db.commit()


def init_db_for(settings: Settings, engine, session_factory) -> None:
    """Migrate + seed one app's database (used by lifespan and legacy init_db)."""
    config.validate_config(settings)
    _apply(settings)
    settings.ensure_dirs()
    is_sqlite = settings.database_url.startswith("sqlite")
    if is_sqlite or settings.auto_migrate:
        from .migrate import run_migrations

        run_migrations(engine, database_url=settings.database_url)
    else:
        Base.metadata.create_all(bind=engine)
    db = session_factory()
    try:
        _seed(db, settings)
    finally:
        db.close()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db_for(settings, _app.state.engine, _app.state.session_factory)
        # Wave 3 scheduler hook (no-op until enabled; see services/jobs).
        starter = getattr(_app.state, "scheduler_starter", None)
        task = starter() if starter else None
        yield
        if task is not None:
            task.cancel()

    application = FastAPI(title="OxyCare BD Website Publisher API", version=settings.app_version, lifespan=lifespan)
    application.state.settings = settings
    application.state.engine = make_engine(settings.database_url)
    application.state.session_factory = make_session_factory(application.state.engine)
    _apply(settings)

    application.add_middleware(_RequestIdMiddleware)

    @application.exception_handler(StarletteHTTPException)
    async def _http_handler(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404 and not request.url.path.startswith("/api/") \
                and not request.url.path.startswith("/site/") \
                and not request.url.path.startswith("/media/"):
            from .routers.pages import _html_page

            return _html_page(request, "pages/404.html", status_code=404)
        body = envelope(exc.detail, exc.status_code,
                        request_id=getattr(request.state, "request_id", None),
                        code=getattr(exc, "code", None), params=getattr(exc, "params", None))
        return JSONResponse(body, status_code=exc.status_code)

    @application.exception_handler(RequestValidationError)
    async def _validation_handler(request: Request, exc: RequestValidationError):
        body = envelope(str(exc.errors()), 422, request_id=getattr(request.state, "request_id", None),
                        code="validation_error")
        return JSONResponse(body, status_code=422)

    @application.exception_handler(Exception)
    async def _unhandled_handler(request: Request, exc: Exception):
        logger.exception("unhandled error on %s", request.url.path)
        body = envelope("Internal server error", 500,
                        request_id=getattr(request.state, "request_id", None), code="internal_error")
        return JSONResponse(body, status_code=500)

    from .routers import admin, auth, billing, media, pages, public, sites, tickets

    for module in (public, auth, billing, sites, media, tickets, admin, pages):
        application.include_router(module.router)

    assets = pages.frontend_dir() / "assets"
    if assets.exists():
        application.mount("/assets", StaticFiles(directory=str(assets)), name="assets")
    return application


app = create_app()


def init_db(settings: Settings | None = None) -> None:
    """Legacy entry point used by existing tests/tools (default app)."""
    target = app
    if settings is not None:
        target = create_app(settings)
    init_db_for(target.state.settings, target.state.engine, target.state.session_factory)


__all__ = ["app", "create_app", "init_db", "init_db_for", "format_amount", "utcnow", "Settings"]
