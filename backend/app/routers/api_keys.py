"""M8a developer API: API key + webhook management (Bearer session only)."""
import json
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..deps import get_current_user, get_db
from ..models import ApiKey, User, WebhookDelivery, WebhookEndpoint, utcnow
from ..services.api_keys import api_key_out, create_api_key
from ..services.webhooks import (
    EVENT_TYPES,
    delivery_out,
    emit_test,
    endpoint_out,
    user_endpoints,
)

router = APIRouter()


class ApiKeyCreateIn(BaseModel):
    name: str = Field(default="", max_length=80)
    scopes: list[str] = Field(default_factory=lambda: ["read"])


class WebhookCreateIn(BaseModel):
    url: str = Field(min_length=8, max_length=500)
    events: list[str] = Field(default_factory=list)


class WebhookUpdateIn(BaseModel):
    url: str | None = Field(default=None, max_length=500)
    events: list[str] | None = None
    is_active: bool | None = None


def _clean_events(events: list[str] | None) -> list[str]:
    allowed = EVENT_TYPES | {"*"}
    return [e for e in (events or []) if e in allowed] or ["*"]


def _own_endpoint(ep_id: int, db: Session, user: User) -> WebhookEndpoint:
    ep = db.get(WebhookEndpoint, ep_id)
    if not ep or ep.user_id != user.id:
        raise HTTPException(404, "Webhook not found")
    return ep


@router.post("/api/api-keys")
def create_key(body: ApiKeyCreateIn, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    rec, raw = create_api_key(db, user, body.name, body.scopes)
    return {**api_key_out(rec), "api_key": raw}


@router.get("/api/api-keys")
def list_keys(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (db.query(ApiKey).filter(ApiKey.user_id == user.id)
            .order_by(ApiKey.id.desc()).all())
    return [api_key_out(r) for r in rows]


@router.delete("/api/api-keys/{key_id}")
def revoke_key(key_id: int, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    rec = db.get(ApiKey, key_id)
    if not rec or rec.user_id != user.id:
        raise HTTPException(404, "API key not found")
    rec.revoked_at = utcnow()
    db.commit()
    return api_key_out(rec)


@router.post("/api/webhooks")
def create_webhook(body: WebhookCreateIn, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    url = body.url.strip()
    if not (url.startswith("https://") or url.startswith("http://")):
        raise HTTPException(422, "Webhook url must start with http:// or https://")
    ep = WebhookEndpoint(user_id=user.id, url=url,
                         events=json.dumps(_clean_events(body.events)),
                         secret=secrets.token_urlsafe(32))
    db.add(ep); db.commit(); db.refresh(ep)
    return endpoint_out(ep, include_secret=True)


@router.get("/api/webhooks")
def list_webhooks(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [endpoint_out(ep) for ep in user_endpoints(db, user)]


@router.put("/api/webhooks/{ep_id}")
def update_webhook(ep_id: int, body: WebhookUpdateIn, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    ep = _own_endpoint(ep_id, db, user)
    data = body.model_dump(exclude_unset=True)
    if "url" in data and data["url"]:
        url = data["url"].strip()
        if not (url.startswith("https://") or url.startswith("http://")):
            raise HTTPException(422, "Webhook url must start with http:// or https://")
        ep.url = url
    if "events" in data and data["events"] is not None:
        ep.events = json.dumps(_clean_events(data["events"]))
    if "is_active" in data and data["is_active"] is not None:
        ep.is_active = bool(data["is_active"])
    db.commit(); db.refresh(ep)
    return endpoint_out(ep)


@router.delete("/api/webhooks/{ep_id}")
def delete_webhook(ep_id: int, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    ep = _own_endpoint(ep_id, db, user)
    db.query(WebhookDelivery).filter(WebhookDelivery.endpoint_id == ep.id).delete()
    db.delete(ep); db.commit()
    return {"deleted": True, "id": ep_id}


@router.post("/api/webhooks/{ep_id}/test")
def test_webhook(ep_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    ep = _own_endpoint(ep_id, db, user)
    return delivery_out(emit_test(db, ep))


@router.get("/api/webhooks/deliveries")
def list_deliveries(limit: int = 20, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    ep_ids = [ep.id for ep in user_endpoints(db, user)]
    if not ep_ids:
        return []
    rows = (db.query(WebhookDelivery).filter(WebhookDelivery.endpoint_id.in_(ep_ids))
            .order_by(WebhookDelivery.id.desc()).limit(max(1, min(limit, 100))).all())
    return [delivery_out(d) for d in rows]
