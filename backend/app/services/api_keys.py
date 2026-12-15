"""M8a API keys: create/verify (hash-only storage, scoped access)."""
import hashlib
import json
import secrets

from sqlalchemy.orm import Session

from ..models import ApiKey, User, utcnow

SCOPES = {"read", "write"}
KEY_PREFIX = "oxk_"


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def create_api_key(db: Session, user: User, name: str, scopes: list[str]) -> tuple[ApiKey, str]:
    clean = [s for s in (scopes or []) if s in SCOPES] or ["read"]
    raw = KEY_PREFIX + secrets.token_urlsafe(24)
    rec = ApiKey(user_id=user.id, name=(name or "")[:80], key_prefix=raw[:12],
                 key_hash=_hash(raw), scopes=json.dumps(clean))
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec, raw


def verify_api_key(db: Session, raw: str) -> tuple[User, list[str], ApiKey] | None:
    if not raw or not raw.startswith(KEY_PREFIX):
        return None
    rec = db.query(ApiKey).filter(ApiKey.key_hash == _hash(raw)).first()
    if not rec or rec.revoked_at is not None:
        return None
    user = db.get(User, rec.user_id)
    if not user or user.status != "active":
        return None
    try:
        scopes = json.loads(rec.scopes or "[]")
    except Exception:
        scopes = []
    rec.last_used_at = utcnow()
    db.commit()
    return user, scopes, rec


def api_key_out(rec: ApiKey) -> dict:
    try:
        scopes = json.loads(rec.scopes or "[]")
    except Exception:
        scopes = []
    return {
        "id": rec.id, "name": rec.name, "key_prefix": rec.key_prefix, "scopes": scopes,
        "last_used_at": rec.last_used_at.isoformat() if rec.last_used_at else None,
        "revoked": rec.revoked_at is not None,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
    }
