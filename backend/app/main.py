"""App factory + wiring only (<150 lines; logic lives in routers/services)."""
import asyncio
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
from .database import make_engine, make_session_factory
from .deps import enforce_token_policy
from .errors import envelope
from .models import Plan, User, utcnow  # noqa: F401  (utcnow re-exported for tests)
from .security_headers import SecurityMiddleware, SubdomainMiddleware
from .services.billing import format_amount  # noqa: F401  (re-exported for tests)
from .services.security_ops import RateLimiter

logger = logging.getLogger("oxycarebd")


def _setup_logging(app_env: str) -> None:
    """Configure structured logging for the oxycarebd logger."""
    level = logging.INFO if app_env == "production" else logging.DEBUG
    logger.setLevel(level)
    # Avoid duplicate handlers if create_app is called multiple times.
    if not any(isinstance(h, logging.StreamHandler) for h in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s [oxycarebd] %(name)s: %(message)s"
        ))
        logger.addHandler(handler)


def _apply(settings) -> None:
    settings.apply_to_module(config)
    config._applied_settings_id = id(settings)


class _RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        settings = getattr(request.app.state, "settings", None)
        if settings is not None and getattr(config, "_applied_settings_id", None) != id(settings):
            settings.apply_to_module(config)
            config._applied_settings_id = id(settings)
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = request_id
        start = time.time()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logger.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code, (time.time() - start) * 1000)
        return response


from .services.bootstrap import init_db_for  # noqa: E402,F401  (re-exported)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    _setup_logging(settings.app_env)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db_for(settings, _app.state.engine, _app.state.session_factory)
        starter = getattr(_app.state, "scheduler_starter", None)
        task = starter() if starter else None
        yield
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        buf = getattr(_app.state, "analytics_buffer", None)
        if buf is not None:
            try:
                buf.flush(_app.state.session_factory)
            except Exception:
                logger.exception("analytics flush on shutdown failed")

    _prod = getattr(settings, "app_env", "development") == "production"
    application = FastAPI(title="OxyCare BD Website Publisher API", version=settings.app_version, lifespan=lifespan,
                          docs_url=None if _prod else "/docs", redoc_url=None if _prod else "/redoc",
                          openapi_url=None if _prod else "/openapi.json")
    application.state.settings = settings
    application.state.engine = make_engine(settings.database_url)
    application.state.session_factory = make_session_factory(application.state.engine)
    application.state.rate_limiter = RateLimiter()
    application.state.dev_outbox = []
    application.state.authz_check = enforce_token_policy
    from .services.analytics import AnalyticsBuffer
    application.state.analytics_buffer = AnalyticsBuffer(settings)
    if getattr(settings, "scheduler_enabled", False):
        from .services.jobs import start_scheduler
        application.state.scheduler_starter = lambda: start_scheduler(application)
    _apply(settings)
    application.add_middleware(_RequestIdMiddleware)
    application.add_middleware(SecurityMiddleware)
    application.add_middleware(SubdomainMiddleware)

    @application.exception_handler(StarletteHTTPException)
    async def _http_handler(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404 and not request.url.path.startswith("/api/") and not request.url.path.startswith("/site/") and not request.url.path.startswith("/media/"):
            from .routers.pages import _html_page
            return _html_page(request, "pages/404.html", status_code=404)
        body = envelope(exc.detail, exc.status_code, request_id=getattr(request.state, "request_id", None),
                        code=getattr(exc, "code", None), params=getattr(exc, "params", None))
        return JSONResponse(body, status_code=exc.status_code)

    @application.exception_handler(RequestValidationError)
    async def _validation_handler(request: Request, exc: RequestValidationError):
        body = envelope(str(exc.errors()), 422, request_id=getattr(request.state, "request_id", None), code="validation_error")
        return JSONResponse(body, status_code=422)

    @application.exception_handler(Exception)
    async def _unhandled_handler(request: Request, exc: Exception):
        logger.exception("unhandled error on %s", request.url.path)
        body = envelope("Internal server error", 500, request_id=getattr(request.state, "request_id", None), code="internal_error")
        return JSONResponse(body, status_code=500)

    from .routers import (  # noqa: I001
        admin, ai_assist, api_keys, auth, billing, blog, discounts, domains, inbox,
        media, members, pages, products, public, shop_orders, site_leads, sites, tickets,
    )
    for module in (public, auth, billing, sites, media, tickets, inbox, admin, products, shop_orders, site_leads, members, api_keys, ai_assist, domains, blog, discounts, pages):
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
