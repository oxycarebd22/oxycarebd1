"""Wave-2 security primitives: rate limiting, audit, sessions, auth
tokens, TOTP, password policy, secret encryption. Single-process rate
limiter limitation is documented on RateLimiter (lockout counters live
in the DB, so they work across workers)."""
import base64
import hashlib
import hmac
import ipaddress
import os
import secrets
import struct
import time
from collections import deque
from datetime import datetime, timedelta, timezone

TOKEN_TTL = {"verify_email": timedelta(hours=24), "reset_password": timedelta(hours=1)}


def sha256_hex(value: str) -> str:
    return hashlib.sha256((value or "").encode()).hexdigest()


def ip_prefix(ip: str | None) -> str:
    """Privacy-preserving prefix: IPv4 /24, IPv6 /48. Never store raw IPs here."""
    if not ip:
        return ""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ""
    if isinstance(addr, ipaddress.IPv4Address):
        parts = str(addr).split(".")
        return ".".join(parts[:3]) + ".0/24"
    groups = addr.exploded.split(":")[:3]
    return ":".join(groups) + "::/48"


def request_ip_prefix(request) -> str:
    if request is None:
        return ""
    client = getattr(request, "client", None)
    return ip_prefix(client.host if client else "")


def request_ua(request) -> str:
    if request is None:
        return ""
    return (request.headers.get("user-agent") or "")[:200]


class RateLimiter:
    """In-memory sliding-window limiter.

    LIMITATION (documented): state is per-process memory. With multiple
    workers/processes each enforces its own window, so effective limits
    multiply by worker count. Account lockout (the security-critical
    counter) lives in the DB instead. Swap this class for a Redis-backed
    implementation behind the same `hit()` interface to scale out.
    """

    def __init__(self):
        self._hits: dict[str, deque] = {}

    def hit(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.time()
        q = self._hits.setdefault(key, deque())
        while q and now - q[0] >= window_seconds:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)


# ---------------- audit / security events ----------------

def log_event(db, actor_id, action, target_type=None, target_id=None, request=None, meta=None):
    """Append an audit_logs row; security.* actions also write security_events.
    Caller commits."""
    import json as _json

    from ..models import AuditLog, SecurityEvent

    row = AuditLog(
        actor_id=actor_id,
        action=action,
        target_type=target_type or "",
        target_id=str(target_id) if target_id is not None else "",
        ip_prefix=request_ip_prefix(request),
        meta=_json.dumps(meta or {}, ensure_ascii=False),
    )
    db.add(row)
    if action.startswith("security."):
        db.add(SecurityEvent(
            user_id=actor_id, event_type=action,
            ip_prefix=request_ip_prefix(request),
            meta=_json.dumps(meta or {}, ensure_ascii=False),
        ))
    return row


# ---------------- refresh sessions ----------------

def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def create_refresh_session(db, user, request, family_id: str | None = None):
    from ..models import RefreshSession

    raw = new_refresh_token()
    row = RefreshSession(
        user_id=user.id,
        family_id=family_id or secrets.token_urlsafe(12),
        token_hash=sha256_hex(raw),
        expires_at=datetime.now(timezone.utc) + timedelta(days=30),
        ip_prefix=request_ip_prefix(request),
        user_agent=request_ua(request),
    )
    db.add(row)
    db.flush()
    return row, raw


def find_refresh_session(db, raw: str):
    from ..models import RefreshSession

    if not raw:
        return None
    return db.query(RefreshSession).filter(RefreshSession.token_hash == sha256_hex(raw)).first()


def revoke_family(db, family_id: str) -> int:
    from ..models import RefreshSession

    rows = db.query(RefreshSession).filter(RefreshSession.family_id == family_id).all()
    now = datetime.now(timezone.utc)
    count = 0
    for r in rows:
        if r.revoked_at is None:
            r.revoked_at = now
            count += 1
    return count


def revoke_all_refresh(db, user_id: int) -> int:
    from ..models import RefreshSession

    rows = db.query(RefreshSession).filter(
        RefreshSession.user_id == user_id, RefreshSession.revoked_at.is_(None)).all()
    now = datetime.now(timezone.utc)
    for r in rows:
        r.revoked_at = now
    return len(rows)


# ---------------- single-use auth tokens ----------------

def create_auth_token(db, user, purpose: str):
    from ..models import AuthToken

    raw = secrets.token_urlsafe(32)
    row = AuthToken(
        user_id=user.id, purpose=purpose, token_hash=sha256_hex(raw),
        expires_at=datetime.now(timezone.utc) + TOKEN_TTL[purpose],
    )
    db.add(row)
    db.flush()
    return row, raw


def consume_auth_token(db, raw: str, purpose: str):
    from ..models import AuthToken

    row = db.query(AuthToken).filter(
        AuthToken.token_hash == sha256_hex(raw or ""), AuthToken.purpose == purpose).first()
    if row is None or row.used_at is not None:
        return None
    now = datetime.now(timezone.utc)
    exp = row.expires_at
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp is not None and exp < now:
        return None
    row.used_at = now
    return row


# ---------------- secret encryption (stdlib, for TOTP secrets) ----------------

def _key(secret: str) -> bytes:
    return hashlib.sha256(("oxy-totp:" + (secret or "")).encode()).digest()


def encrypt_secret(plaintext: str, secret: str) -> str:
    key = _key(secret)
    nonce = os.urandom(12)
    data = plaintext.encode()
    stream = b""
    counter = 0
    while len(stream) < len(data):
        stream += hashlib.sha256(key + nonce + struct.pack(">I", counter)).digest()
        counter += 1
    cipher = bytes(a ^ b for a, b in zip(data, stream))
    tag = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + cipher).decode()


def decrypt_secret(blob: str, secret: str) -> str:
    raw = base64.urlsafe_b64decode(blob.encode())
    nonce, tag, cipher = raw[:12], raw[12:44], raw[44:]
    key = _key(secret)
    expected = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError("bad secret tag")
    stream = b""
    counter = 0
    while len(stream) < len(cipher):
        stream += hashlib.sha256(key + nonce + struct.pack(">I", counter)).digest()
        counter += 1
    return bytes(a ^ b for a, b in zip(cipher, stream)).decode()


# ---------------- TOTP (RFC 6238, HMAC-SHA1) ----------------

def totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode().rstrip("=")


def totp_code(secret_b32: str, at: datetime | None = None) -> str:
    padded = secret_b32.upper() + "=" * (-len(secret_b32) % 8)
    key = base64.b32decode(padded)
    ts = int((at or datetime.now(timezone.utc)).timestamp()) // 30
    msg = struct.pack(">Q", ts)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{binary % 1_000_000:06d}"


def verify_totp(secret_b32: str, code: str) -> bool:
    code = (code or "").strip().replace(" ", "")
    if len(code) != 6 or not code.isdigit():
        return False
    now = datetime.now(timezone.utc)
    for delta in (-30, 0, 30):
        if hmac.compare_digest(totp_code(secret_b32, now + timedelta(seconds=delta)), code):
            return True
    return False


def otpauth_uri(secret_b32: str, email: str) -> str:
    issuer = "OxyCare%20BD"
    return f"otpauth://totp/{issuer}:{email}?secret={secret_b32}&issuer={issuer}&digits=6&period=30"


def new_recovery_codes(n: int = 10) -> list[str]:
    codes = []
    for _ in range(n):
        part = secrets.token_hex(5).upper()
        codes.append(f"{part[:5]}-{part[5:]}")
    return codes


def hash_recovery_code(code: str) -> str:
    return sha256_hex("recovery:" + (code or "").strip().upper().replace(" ", ""))


# ---------------- password policy ----------------

def _common_passwords() -> set[str]:
    from pathlib import Path

    path = Path(__file__).resolve().parent.parent / "data" / "common_passwords.txt"
    try:
        return {ln.strip().lower() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()}
    except OSError:
        return set()


COMMON_PASSWORDS = _common_passwords()


def password_policy_error(pw: str, email: str = "") -> str | None:
    if len(pw or "") < 8:
        return "Password must be at least 8 characters"
    if (pw or "").lower() in COMMON_PASSWORDS:
        return "Password is too common; choose a different password"
    local = (email or "").split("@")[0].lower()
    if len(local) >= 3 and local in (pw or "").lower():
        return "Password must not contain your email name"
    return None
