"""Password hashing + JWT helpers (no DB/auth-dependency code here).

New hashes: `pbkdf2_sha256$600000$<salt_hex>$<hash_hex>`.
Legacy hashes (`pbkdf2$<salt_hex>$<hash_hex>`, 200k iters) still verify;
callers rehash on successful login when `needs_rehash()` is true (Wave 1.6).
"""
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

from . import config

PBKDF2_ITERATIONS = 600_000
LEGACY_ITERATIONS = 200_000


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        parts = (stored or "").split("$")
        if parts[0] == "pbkdf2_sha256" and len(parts) == 4:
            iterations = int(parts[1])
            dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(parts[2]), iterations)
            return hmac.compare_digest(dk.hex(), parts[3])
        if parts[0] == "pbkdf2" and len(parts) == 3:
            dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(parts[1]), LEGACY_ITERATIONS)
            return hmac.compare_digest(dk.hex(), parts[2])
        return False
    except Exception:
        return False


def needs_rehash(stored: str) -> bool:
    try:
        parts = (stored or "").split("$")
        if parts[0] != "pbkdf2_sha256":
            return True
        return int(parts[1]) < PBKDF2_ITERATIONS
    except Exception:
        return True


def create_token(user, secret: str | None = None, expires_minutes: int | None = None,
                 scope: str | None = None, extra: dict | None = None) -> str:
    minutes = 7 * 24 * 60 if expires_minutes is None else expires_minutes
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes),
    }
    if scope:
        payload["scope"] = scope
    if extra:
        payload.update(extra)
    return jwt.encode(payload, secret or config.JWT_SECRET, algorithm=config.JWT_ALG)


def decode_token(token: str, secret: str | None = None) -> dict:
    return jwt.decode(token or "", secret or config.JWT_SECRET, algorithms=[config.JWT_ALG])
