"""Wave 2.2 middleware: CSP per surface, security headers, body limit."""
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from .errors import envelope

PANEL_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; "
    "frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)
GENERATED_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'none'"
API_CSP = "default-src 'none'; frame-ancestors 'none'"


class SubdomainMiddleware(BaseHTTPMiddleware):
    """Wave 6.4 (feature-flagged): serve {sub}.{BASE_DOMAIN} from the same
    publish store. Untested with real DNS/TLS here (see docs/RUNBOOK.md).

    M3: active custom domains (any other Host with a verified row) are
    rewritten to /site/<subdomain><path> regardless of the routing flag.
    """

    @staticmethod
    def _rewrite(request: Request, sub: str) -> None:
        path = request.url.path or "/"
        new_path = f"/site/{sub}" + (path if path.startswith("/") else "/" + path)
        request.scope["path"] = new_path
        request.scope["raw_path"] = new_path.encode()

    def _custom_domain_sub(self, request: Request, host: str) -> str | None:
        factory = getattr(request.app.state, "session_factory", None)
        if factory is None or not host:
            return None
        try:
            from .models import CustomDomain, Site

            db = factory()
            try:
                cd = (db.query(CustomDomain)
                      .filter(CustomDomain.domain == host, CustomDomain.status == "active").first())
                if not cd:
                    return None
                site = db.get(Site, cd.site_id)
                if site and getattr(site, "deleted_at", None) is None:
                    return site.subdomain
                return None
            finally:
                db.close()
        except Exception:
            return None

    async def dispatch(self, request: Request, call_next):
        settings = getattr(request.app.state, "settings", None)
        host = (request.headers.get("host") or "").split(":")[0]
        domain = ((getattr(settings, "base_domain", "") if settings else "") or "").split(":")[0]
        if settings is not None and getattr(settings, "site_routing", "path") == "subdomain":
            suffix = "." + domain
            if domain and host.endswith(suffix):
                sub = host[: -len(suffix)]
                if sub and "." not in sub:
                    self._rewrite(request, sub)
                    return await call_next(request)
        # M3 custom domains (any routing mode)
        if host and domain and host != domain and not (domain and host.endswith("." + domain)):
            sub = self._custom_domain_sub(request, host)
            if sub:
                self._rewrite(request, sub)
        return await call_next(request)


class SecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        settings = getattr(request.app.state, "settings", None)
        limit = (getattr(settings, "request_body_limit_mb", 6) or 6) * 1024 * 1024
        clen = request.headers.get("content-length")
        if clen:
            try:
                too_big = int(clen) > limit
            except ValueError:
                too_big = False
            if too_big:
                body = envelope("Request body too large", 413,
                                request_id=request.headers.get("X-Request-ID"), code="payload_too_large")
                return JSONResponse(body, status_code=413)
        response = await call_next(request)
        path = request.url.path
        if path.startswith("/templates/") or "/preview/" in path:
            csp = GENERATED_CSP
        elif path.startswith("/api/"):
            csp = API_CSP
        elif path.startswith("/site/"):
            csp = GENERATED_CSP
        else:
            csp = PANEL_CSP
        response.headers["Content-Security-Policy"] = csp
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if settings is not None and getattr(settings, "public_scheme", "") == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response
