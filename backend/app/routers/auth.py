"""Auth: register/login with rotating refresh sessions (D4), lockout,
email verification/reset, TOTP 2FA, session management (Wave 2)."""
import json
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import config
from ..deps import get_current_user, get_db
from ..errors import ApiError
from ..models import Media, Plan, RefreshSession, Site, User, utcnow
from ..schemas import LoginIn, RegisterIn
from ..security import create_token, hash_password, needs_rehash, verify_password
from ..services.email import send_email
from ..services.out import user_out
from ..services.security_ops import (
    consume_auth_token,
    create_auth_token,
    create_refresh_session,
    decrypt_secret,
    encrypt_secret,
    find_refresh_session,
    hash_recovery_code,
    log_event,
    new_recovery_codes,
    otpauth_uri,
    password_policy_error,
    request_ip_prefix,
    revoke_all_refresh,
    revoke_family,
    sha256_hex,
    totp_secret,
    verify_totp,
)

router = APIRouter()
ACCESS_MINUTES = 15
LOCKOUT_LIMIT = 5
LOCKOUT_MINUTES = 15


class TokenIn(BaseModel):
    token: str


class PasswordResetIn(BaseModel):
    token: str
    password: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


class MfaIn(BaseModel):
    code: str | None = None
    recovery_code: str | None = None
    mfa_token: str | None = None


class ForgotIn(BaseModel):
    email: str


class TotpVerifyIn(BaseModel):
    code: str


class TotpDisableIn(BaseModel):
    password: str
    code: str


def _limiter(request: Request):
    return getattr(request.app.state, "rate_limiter", None)


def _rate(request: Request, key: str, limit: int, window: int) -> None:
    lim = _limiter(request)
    if lim is not None and not lim.hit(key, limit, window):
        raise ApiError(429, "Too many requests. Please try again later.", code="rate_limited")


def _settings(request: Request):
    return getattr(request.app.state, "settings", None) or config.get_default_settings()


def _set_refresh_cookie(response, request: Request, raw: str) -> None:
    settings = _settings(request)
    response.set_cookie(
        "oxy_rt", raw, httponly=True, samesite="strict",
        secure=(settings.public_scheme == "https"), path="/api/auth",
        max_age=30 * 24 * 3600,
    )


def _clear_refresh_cookie(response) -> None:
    response.delete_cookie("oxy_rt", path="/api/auth", samesite="strict")


def _issue_session(db: Session, user: User, request: Request) -> JSONResponse:
    """Access token (15 min, in-memory client-side) + rotating refresh cookie."""
    user.last_login_at = utcnow()
    user.last_auth_at = utcnow()
    _row, raw = create_refresh_session(db, user, request)
    log_event(db, user.id, "security.login_success", "user", user.id, request=request)
    db.commit()
    token = create_token(user, secret=_settings(request).jwt_secret, expires_minutes=ACCESS_MINUTES)
    resp = JSONResponse({"token": token, "user": _user_out_full(user)})
    _set_refresh_cookie(resp, request, raw)
    return resp


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and request.headers.get("host") and origin.split("://")[-1] != request.headers.get("host"):
        raise ApiError(403, "Invalid Origin", code="invalid_origin")


def _locked(user) -> bool:
    lu = getattr(user, "locked_until", None)
    if lu is None:
        return False
    if lu.tzinfo is None:
        lu = lu.replace(tzinfo=timezone.utc)
    return lu > datetime.now(timezone.utc)


def _requires_2fa(user, settings) -> bool:
    if getattr(user, "totp_enabled", False):
        return True
    return user.role in {"regional_manager", "content_editor", "admin", "super_admin"} and bool(getattr(settings, "require_admin_2fa", False))


def _send_token_email(request: Request, user: User, purpose: str, raw: str) -> None:
    settings = _settings(request)
    outbox = getattr(request.app.state, "dev_outbox", None)
    base = f"{settings.public_scheme}://{settings.base_domain}/app"
    if purpose == "verify_email":
        subject = "আপনার Email যাচাই করুন — OxyCare BD"
        body = (
            "<p>স্বাগতম!</p><p>আপনার OxyCare BD Account-এর Email যাচাই করতে নিচের লিংকে ক্লিক করুন। "
            "এই লিংকটি 24 ঘণ্টা চালু থাকবে। আপনি নিজে Account খুলে না থাকলে এই Email উপেক্ষা করুন।</p>"
            f'<p><a href="{base}#verify-email?token={raw}">Email যাচাই করুন</a></p>'
        )
    else:
        subject = "আপনার Password নতুন করে সেট করুন — OxyCare BD"
        body = (
            "<p>স্বাগতম!</p><p>আপনার Password নতুন করে সেট করতে নিচের লিংকে ক্লিক করুন। "
            "এই লিংকটি 1 ঘণ্টা চালু থাকবে। আপনি Password বদলাতে না চাইলে এই Email উপেক্ষা করুন।</p>"
            f'<p><a href="{base}#reset-password?token={raw}">Password সেট করুন</a></p>'
        )
    if getattr(user, "email_notifications", True):
        send_email(user.email, subject, body, outbox=outbox)


def _user_out_full(u: User) -> dict:
    out = user_out(u)
    out["must_change_password"] = bool(getattr(u, "must_change_password", False))
    out["email_verified"] = getattr(u, "email_verified_at", None) is not None
    out["totp_enabled"] = bool(getattr(u, "totp_enabled", False))
    out["last_login_at"] = u.last_login_at.isoformat() if getattr(u, "last_login_at", None) else None
    return out


# ---------- register / login / me ----------
@router.post("/api/auth/register")
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    _rate(request, f"register:{request_ip_prefix(request)}", 120, 60)
    err = password_policy_error(body.password, body.email)
    if err:
        raise ApiError(422, err, code="weak_password")
    email = body.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "Email already registered")
    free = db.query(Plan).filter(Plan.name == "Free").first()
    u = User(name=body.name, email=email, hashed_password=hash_password(body.password),
             role="user", plan_id=free.id if free else None)
    db.add(u)
    db.commit()
    db.refresh(u)
    _row, raw = create_auth_token(db, u, "verify_email")
    db.commit()
    _send_token_email(request, u, "verify_email", raw)
    return _issue_session(db, u, request)


@router.post("/api/auth/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.lower()
    _rate(request, f"login:{request_ip_prefix(request)}:{email}", 60, 60)
    u = db.query(User).filter(User.email == email).first()
    if u is not None and _locked(u):
        log_event(db, u.id, "security.login_locked", "user", u.id, request=request)
        db.commit()
        raise ApiError(401, "Invalid email or password", code="invalid_credentials")
    if not u or not verify_password(body.password, u.hashed_password):
        if u is not None:
            u.failed_login_count = (u.failed_login_count or 0) + 1
            log_event(db, u.id, "security.login_failure", "user", u.id, request=request,
                      meta={"count": u.failed_login_count})
            if u.failed_login_count >= LOCKOUT_LIMIT:
                u.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
                u.failed_login_count = 0
                log_event(db, u.id, "security.account_locked", "user", u.id, request=request)
            db.commit()
        raise ApiError(401, "Invalid email or password", code="invalid_credentials")
    if u.status != "active":
        raise ApiError(401, "Invalid email or password", code="invalid_credentials")
    if needs_rehash(u.hashed_password):
        u.hashed_password = hash_password(body.password)
    u.failed_login_count = 0
    u.locked_until = None
    settings = _settings(request)
    if _requires_2fa(u, settings):
        db.commit()
        if not getattr(u, "totp_enabled", False):
            limited = create_token(u, secret=settings.jwt_secret, expires_minutes=30, scope="mfa_enrol")
            return JSONResponse({"token": limited, "mfa_required": True, "mfa_enroll_required": True,
                                 "user": _user_out_full(u)})
        challenge = create_token(u, secret=settings.jwt_secret, expires_minutes=5, scope="mfa_challenge")
        return JSONResponse({"mfa_required": True, "mfa_token": challenge, "user": _user_out_full(u)})
    resp = _issue_session(db, u, request)
    # _issue_session rendered user_out; refresh to full shape:
    return resp


@router.post("/api/auth/mfa")
def mfa_verify(body: MfaIn, request: Request, db: Session = Depends(get_db)):
    _rate(request, f"mfa:{request_ip_prefix(request)}", 30, 60)
    auth = request.headers.get("authorization", "")
    token = (
        body.mfa_token
        or request.headers.get("x-mfa-token", "")
        or (auth[7:] if auth.lower().startswith("bearer ") else "")
    )
    settings = _settings(request)
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_alg])
    except jwt.PyJWTError:
        raise ApiError(401, "Invalid or expired MFA challenge", code="invalid_mfa_challenge")
    if payload.get("scope") != "mfa_challenge":
        raise ApiError(401, "Invalid or expired MFA challenge", code="invalid_mfa_challenge")
    u = db.get(User, int(payload["sub"]))
    if not u or u.status != "active":
        raise ApiError(401, "Invalid email or password", code="invalid_credentials")
    ok = False
    if body.recovery_code:
        try:
            hashes = json.loads(u.totp_recovery_hashes or "[]")
        except Exception:
            hashes = []
        target = hash_recovery_code(body.recovery_code)
        if target in hashes:
            hashes.remove(target)
            u.totp_recovery_hashes = json.dumps(hashes)
            ok = True
    elif body.code and u.totp_secret_enc:
        try:
            ok = verify_totp(decrypt_secret(u.totp_secret_enc, settings.jwt_secret), body.code)
        except Exception:
            ok = False
    if not ok:
        log_event(db, u.id, "security.mfa_failure", "user", u.id, request=request)
        db.commit()
        raise ApiError(401, "Invalid verification code", code="invalid_mfa_code")
    log_event(db, u.id, "security.mfa_success", "user", u.id, request=request)
    return _issue_session(db, u, request)


@router.get("/api/auth/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    out = _user_out_full(user)
    plan = db.get(Plan, user.plan_id) if user.plan_id else None
    out["plan_name"] = plan.name if plan else None
    out["max_sites"] = plan.max_sites if plan else None
    out["storage_mb"] = plan.storage_mb if plan else None
    out["sites_used"] = db.query(Site).filter(Site.owner_id == user.id).count()
    used = db.query(Media).filter(Media.owner_id == user.id).all()
    out["storage_used_mb"] = round(sum(m.size_bytes or 0 for m in used) / (1024 * 1024), 2)
    out["media_count"] = len(used)
    return out


@router.get("/api/me/usage")
def my_usage(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from ..models import Subscription

    plan = db.get(Plan, user.plan_id) if user.plan_id else None
    sub = db.query(Subscription).filter(Subscription.user_id == user.id).first()
    sites_used = db.query(Site).filter(Site.owner_id == user.id).count()
    storage_used = sum(m.size_bytes or 0 for m in db.query(Media).filter(Media.owner_id == user.id).all())
    return {
        "plan": plan.name if plan else None,
        "plan_id": plan.id if plan else None,
        "sites": {"used": sites_used, "limit": plan.max_sites if plan else 0},
        "storage_mb": {"used": round(storage_used / (1024 * 1024), 2), "limit": plan.storage_mb if plan else 0},
        "renews_at": sub.current_period_end.isoformat() if sub and sub.current_period_end else None,
        "over_limit": bool(plan and sites_used > (plan.max_sites or 0)),
    }


class PreferencesIn(BaseModel):
    email_notifications: bool | None = None


@router.put("/api/me/preferences")
def update_preferences(body: PreferencesIn, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    if body.email_notifications is not None:
        user.email_notifications = body.email_notifications
        db.commit()
    return {"email_notifications": bool(user.email_notifications)}


@router.get("/api/me/export")
def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Data export (Wave 3.7): profile, sites+drafts, invoices, tickets. No secrets."""
    from ..models import Invoice, Ticket
    from ..services.invoices import invoice_out
    from ..services.out import site_out

    profile = _user_out_full(user)
    profile.pop("hashed_password", None)
    tickets = []
    for t in db.query(Ticket).filter(Ticket.user_id == user.id).order_by(Ticket.id).all():
        from .tickets import ticket_out

        tickets.append(ticket_out(t))
    return {
        "profile": profile,
        "sites": [site_out(s) for s in db.query(Site).filter(Site.owner_id == user.id).all()],
        "invoices": [invoice_out(db, i) for i in db.query(Invoice).filter(Invoice.user_id == user.id).all()],
        "tickets": tickets,
        "exported_at": utcnow().isoformat(),
    }


@router.get("/api/dev/outbox")
def dev_outbox(request: Request):
    """Dev/e2e test hook (Wave 6.1): captured dev-mode emails incl. tokens.
    Disabled (404) unless APP_ENV is development. Never enable in production."""
    settings = _settings(request)
    if getattr(settings, "app_env", "development") == "production":
        raise HTTPException(404, "Not found")
    outbox = getattr(request.app.state, "dev_outbox", [])
    return {"emails": list(outbox)[-20:]}


# ---------- refresh / logout / sessions ----------
@router.post("/api/auth/refresh")
def refresh(request: Request, db: Session = Depends(get_db)):
    _check_origin(request)
    raw = request.cookies.get("oxy_rt", "")
    row = find_refresh_session(db, raw)
    if row is None:
        raise ApiError(401, "Invalid or expired token", code="invalid_token")
    now = datetime.now(timezone.utc)
    exp = row.expires_at
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if row.revoked_at is not None:
        # Reuse of a rotated/revoked token: revoke the whole family.
        revoke_family(db, row.family_id)
        log_event(db, row.user_id, "security.refresh_reuse_detected", "session", row.family_id,
                  request=request)
        db.commit()
        raise ApiError(401, "Invalid or expired token", code="invalid_token")
    if exp is not None and exp < now:
        raise ApiError(401, "Invalid or expired token", code="invalid_token")
    user = db.get(User, row.user_id)
    if not user or user.status != "active":
        raise ApiError(401, "Invalid or expired token", code="invalid_token")
    row.revoked_at = now
    row.last_used_at = now
    _new, new_raw = create_refresh_session(db, user, request, family_id=row.family_id)
    log_event(db, user.id, "security.refresh_rotated", "session", row.family_id, request=request)
    db.commit()
    token = create_token(user, secret=_settings(request).jwt_secret, expires_minutes=ACCESS_MINUTES)
    resp = JSONResponse({"token": token, "user": _user_out_full(user)})
    _set_refresh_cookie(resp, request, new_raw)
    return resp


@router.post("/api/auth/logout")
def logout(request: Request, db: Session = Depends(get_db)):
    _check_origin(request)
    row = find_refresh_session(db, request.cookies.get("oxy_rt", ""))
    if row is not None:
        row.revoked_at = datetime.now(timezone.utc)
        log_event(db, row.user_id, "security.logout", "session", row.id, request=request)
        db.commit()
    resp = JSONResponse({"ok": True})
    _clear_refresh_cookie(resp)
    return resp


@router.post("/api/auth/logout-all")
def logout_all(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    revoke_all_refresh(db, user.id)
    log_event(db, user.id, "security.logout_all", "user", user.id, request=request)
    db.commit()
    resp = JSONResponse({"ok": True})
    _clear_refresh_cookie(resp)
    return resp


@router.get("/api/auth/sessions")
def list_sessions(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    current_hash = sha256_hex(request.cookies.get("oxy_rt", ""))
    rows = db.query(RefreshSession).filter(
        RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None)).all()
    return [{
        "id": r.id, "created_at": r.created_at.isoformat() if r.created_at else None,
        "last_used_at": r.last_used_at.isoformat() if r.last_used_at else None,
        "ip_prefix": r.ip_prefix, "user_agent": r.user_agent,
        "current": r.token_hash == current_hash,
    } for r in rows]


@router.delete("/api/auth/sessions/{session_id}")
def delete_session(session_id: int, request: Request, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    row = db.get(RefreshSession, session_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Session not found")
    row.revoked_at = datetime.now(timezone.utc)
    log_event(db, user.id, "security.session_revoked", "session", row.id, request=request)
    db.commit()
    return {"deleted": session_id}


# ---------- email verification / password reset ----------
@router.post("/api/auth/verify-email")
def verify_email(body: TokenIn, request: Request, db: Session = Depends(get_db)):
    row = consume_auth_token(db, body.token, "verify_email")
    if row is None:
        raise ApiError(400, "Invalid or expired verification token", code="invalid_token")
    u = db.get(User, row.user_id)
    if u is None:
        raise ApiError(400, "Invalid or expired verification token", code="invalid_token")
    u.email_verified_at = utcnow()
    log_event(db, u.id, "security.email_verified", "user", u.id, request=request)
    db.commit()
    return {"ok": True, "email_verified": True}


@router.post("/api/auth/resend-verification")
def resend_verification(request: Request, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    _rate(request, f"resend:{user.id}", 5, 3600)
    if user.email_verified_at is not None:
        return {"ok": True, "email_verified": True}
    _row, raw = create_auth_token(db, user, "verify_email")
    db.commit()
    _send_token_email(request, user, "verify_email", raw)
    return {"ok": True}


@router.post("/api/auth/forgot-password")
def forgot_password(body: ForgotIn, request: Request, db: Session = Depends(get_db)):
    _rate(request, f"forgot:{request_ip_prefix(request)}:{body.email.lower()}", 10, 3600)
    u = db.query(User).filter(User.email == body.email.lower()).first()
    if u is not None:
        _row, raw = create_auth_token(db, u, "reset_password")
        db.commit()
        _send_token_email(request, u, "reset_password", raw)
    # Identical response whether or not the account exists (no enumeration).
    return {"ok": True, "detail": "If an account exists, a reset link has been sent."}


@router.post("/api/auth/reset-password")
def reset_password(body: PasswordResetIn, request: Request, db: Session = Depends(get_db)):
    from ..models import AuthToken

    peek = db.query(AuthToken).filter(
        AuthToken.token_hash == sha256_hex(body.token or ""), AuthToken.purpose == "reset_password").first()
    peek_user = db.get(User, peek.user_id) if peek else None
    err = password_policy_error(body.password, peek_user.email if peek_user else "")
    if err:
        raise ApiError(422, err, code="weak_password")
    row = consume_auth_token(db, body.token, "reset_password")
    if row is None:
        raise ApiError(400, "Invalid or expired reset token", code="invalid_token")
    u = db.get(User, row.user_id)
    if u is None:
        raise ApiError(400, "Invalid or expired reset token", code="invalid_token")
    u.hashed_password = hash_password(body.password)
    u.must_change_password = False
    revoke_all_refresh(db, u.id)
    log_event(db, u.id, "security.password_reset", "user", u.id, request=request)
    db.commit()
    return {"ok": True}


@router.post("/api/auth/change-password")
def change_password(body: ChangePasswordIn, request: Request, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.hashed_password):
        raise ApiError(401, "Invalid email or password", code="invalid_credentials")
    err = password_policy_error(body.new_password, user.email)
    if err:
        raise ApiError(422, err, code="weak_password")
    user.hashed_password = hash_password(body.new_password)
    user.must_change_password = False
    user.last_auth_at = utcnow()
    log_event(db, user.id, "security.password_changed", "user", user.id, request=request)
    db.commit()
    return {"ok": True}


# ---------- TOTP 2FA ----------
@router.post("/api/auth/2fa/enroll")
def totp_enroll(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    settings = _settings(request)
    secret = totp_secret()
    user.totp_secret_enc = encrypt_secret(secret, settings.jwt_secret)
    db.commit()
    uri = otpauth_uri(secret, user.email)
    qr_svg = None
    try:
        import segno

        qr_svg = segno.make(uri).svg_inline(scale=4)
    except Exception:
        qr_svg = None
    return {"secret": secret, "otpauth_uri": uri, "qr_svg": qr_svg}


@router.post("/api/auth/2fa/verify")
def totp_verify(body: TotpVerifyIn, request: Request, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    settings = _settings(request)
    if not user.totp_secret_enc:
        raise ApiError(400, "2FA enrolment not started", code="mfa_not_enrolled")
    try:
        secret = decrypt_secret(user.totp_secret_enc, settings.jwt_secret)
    except Exception:
        raise ApiError(400, "2FA enrolment not started", code="mfa_not_enrolled")
    if not verify_totp(secret, body.code):
        raise ApiError(401, "Invalid verification code", code="invalid_mfa_code")
    codes = new_recovery_codes(10)
    user.totp_recovery_hashes = json.dumps([hash_recovery_code(c) for c in codes])
    user.totp_enabled = True
    user.last_auth_at = utcnow()
    log_event(db, user.id, "security.mfa_enabled", "user", user.id, request=request)
    db.commit()
    resp = JSONResponse({"ok": True, "totp_enabled": True, "recovery_codes": codes})
    return resp


@router.post("/api/auth/2fa/disable")
def totp_disable(body: TotpDisableIn, request: Request, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    settings = _settings(request)
    if not verify_password(body.password, user.hashed_password):
        raise ApiError(401, "Invalid email or password", code="invalid_credentials")
    if not user.totp_secret_enc or not verify_totp(decrypt_secret(user.totp_secret_enc, settings.jwt_secret), body.code):
        raise ApiError(401, "Invalid verification code", code="invalid_mfa_code")
    user.totp_enabled = False
    user.totp_secret_enc = None
    user.totp_recovery_hashes = "[]"
    log_event(db, user.id, "security.mfa_disabled", "user", user.id, request=request)
    db.commit()
    return {"ok": True, "totp_enabled": False}
