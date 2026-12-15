"""FastAPI dependencies bound to the *running app* (app factory / isolation).

`get_db`/`get_current_user` read the engine factory + settings from
`request.app.state`, so two apps in one process never share state.
Falls back to the legacy module-level SessionLocal/config when state is
absent (tools that mount routers without create_app).
"""
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import config
from .database import SessionLocal
from .errors import ApiError
from .models import User

bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request):
    return getattr(request.app.state, "settings", None) or config.get_default_settings()


def get_db(request: Request):
    factory = getattr(request.app.state, "session_factory", None) or SessionLocal
    db = factory()
    try:
        yield db
    finally:
        db.close()


def _get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db=Depends(get_db),
) -> User:
    if creds is None:
        raise HTTPException(401, "Login required")
    settings = getattr(request.app.state, "settings", None)
    secret = settings.jwt_secret if settings else config.JWT_SECRET
    alg = settings.jwt_alg if settings else config.JWT_ALG
    try:
        data = jwt.decode(creds.credentials, secret, algorithms=[alg])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    # Wave 2: limited-scope (mfa enrol) tokens carry scope=mfa_enrol.
    request.state.token_payload = data
    request.state.token_scope = data.get("scope")
    user = db.get(User, int(data["sub"]))
    if not user or user.status != "active":
        raise HTTPException(401, "User not found or suspended")
    # Wave 2 hook (patched in Wave 2): forced password change / revoked
    # sessions are enforced here once those columns exist.
    checker = getattr(request.app.state, "authz_check", None)
    if checker is not None:
        checker(request, user, data)
    return user


get_current_user = _get_current_user
get_current_user_db = _get_current_user


def get_current_user_flex(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db=Depends(get_db),
) -> User:
    """Bearer session OR scoped X-API-Key (M8a, opt-in per endpoint).

    API-key callers get request.state.api_scopes set; Bearer callers have
    scopes=None (full access, existing behaviour)."""
    if creds is not None:
        return _get_current_user(request, creds, db)
    raw = request.headers.get("x-api-key")
    if not raw:
        raise HTTPException(401, "Login required")
    from .services.api_keys import verify_api_key

    result = verify_api_key(db, raw)
    if result is None:
        raise HTTPException(401, "Invalid or revoked API key")
    user, scopes, _rec = result
    if getattr(user, "must_change_password", False):
        raise ApiError(403, "Password change required", code="password_change_required")
    request.state.api_scopes = scopes
    return user


def require_api_scope(request: Request, scope: str) -> None:
    """write implies read; Bearer sessions (scopes None) pass always."""
    scopes = getattr(request.state, "api_scopes", None)
    if scopes is None:
        return
    if scope in scopes or "write" in scopes:
        return
    raise HTTPException(403, f"API key lacks the '{scope}' scope")


PASSWORD_CHANGE_ALLOWED = {
    "/api/auth/change-password", "/api/auth/logout", "/api/auth/logout-all",
    "/api/auth/me", "/api/auth/2fa/enroll", "/api/auth/2fa/verify",
}


def enforce_token_policy(request: Request, user: User, payload: dict) -> None:
    """Per-request authorization policy (Wave 2): limited-scope tokens and
    forced password change. Registered as app.state.authz_check."""
    path = request.url.path
    if payload.get("scope") == "mfa_enrol" and not path.startswith("/api/auth/2fa/"):
        raise ApiError(403, "Enrol 2FA first", code="mfa_enroll_only")
    if getattr(user, "must_change_password", False) and path not in PASSWORD_CHANGE_ALLOWED:
        raise ApiError(403, "Password change required", code="password_change_required")


def require_fresh_auth(request: Request, user: User = Depends(get_current_user)) -> User:
    """Recent authentication (password/TOTP within 10 minutes) for sensitive
    admin actions (Wave 2.8)."""
    last = getattr(user, "last_auth_at", None)
    if last is None:
        raise ApiError(403, "Recent authentication required", code="fresh_auth_required")
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - last > timedelta(minutes=10):
        raise ApiError(403, "Recent authentication required", code="fresh_auth_required")
    return user


def get_rate_limiter(request: Request):
    return getattr(request.app.state, "rate_limiter", None)


def require_role(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, f"Requires role: {', '.join(roles)}")
        return user

    return checker
