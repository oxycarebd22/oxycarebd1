"""FastAPI dependencies bound to the *running app* (app factory / isolation).

`get_db`/`get_current_user` read the engine factory + settings from
`request.app.state`, so two apps in one process never share state.
Falls back to the legacy module-level SessionLocal/config when state is
absent (tools that mount routers without create_app).
"""
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import config
from .database import SessionLocal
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


def require_role(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, f"Requires role: {', '.join(roles)}")
        return user

    return checker
