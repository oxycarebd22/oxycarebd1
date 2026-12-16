"""M8a outbound webhooks: HMAC-signed JSON POSTs with delivery records.

Delivery is synchronous (3s timeout) and recorded; no retry queue in v1 —
failed deliveries stay in webhook_deliveries for inspection/replay later.
"""
import hashlib
import hmac
import json
import logging

from sqlalchemy.orm import Session

from ..models import User, WebhookDelivery, WebhookEndpoint

logger = logging.getLogger("oxycarebd.webhooks")

EVENT_TYPES = {
    "site.published", "order.created", "order.status_changed",
    "product.created", "product.updated", "product.archived", "webhook.test",
}


def _post(url: str, body: bytes, event_type: str, signature: str) -> tuple[str, int | None, str]:
    """One delivery attempt. Returns (status, response_code, error)."""
    import httpx

    try:
        resp = httpx.post(url, content=body, timeout=3.0, headers={
            "Content-Type": "application/json",
            "X-OxyCare-Event": event_type,
            "X-OxyCare-Signature": "sha256=" + signature,
        })
        if 200 <= resp.status_code < 300:
            return "sent", resp.status_code, ""
        return "failed", resp.status_code, f"HTTP {resp.status_code}"
    except Exception as e:  # network errors must never break the caller
        return "failed", None, str(e)[:200]


def _deliver(db: Session, ep: WebhookEndpoint, event_type: str, payload: dict) -> WebhookDelivery:
    body = json.dumps(payload, ensure_ascii=False, default=str).encode()
    sig = hmac.new((ep.secret or "").encode(), body, hashlib.sha256).hexdigest()
    status, code, err = _post(ep.url, body, event_type, sig)
    row = WebhookDelivery(endpoint_id=ep.id, event_type=event_type,
                          payload=body.decode(errors="replace")[:4000],
                          status=status, response_code=code, error=err)
    db.add(row)
    return row


def emit(db: Session, user_id: int, event_type: str, payload: dict) -> list[WebhookDelivery]:
    """Deliver to all active endpoints of the user subscribed to event_type."""
    eps = (db.query(WebhookEndpoint)
           .filter(WebhookEndpoint.user_id == user_id, WebhookEndpoint.is_active.is_(True)).all())
    made = []
    for ep in eps:
        try:
            events = json.loads(ep.events or "[]")
        except Exception:
            events = []
        if event_type not in events and "*" not in events:
            continue
        try:
            made.append(_deliver(db, ep, event_type, payload))
        except Exception:
            logger.exception("webhook delivery failed for endpoint %s event %s",
                             ep.id, event_type)
    if made:
        db.commit()
    return made


def emit_test(db: Session, ep: WebhookEndpoint) -> WebhookDelivery:
    row = _deliver(db, ep, "webhook.test", {"event": "webhook.test", "endpoint_id": ep.id})
    db.commit()
    db.refresh(row)
    return row


def endpoint_out(ep: WebhookEndpoint, include_secret: bool = False) -> dict:
    try:
        events = json.loads(ep.events or "[]")
    except Exception:
        events = []
    out = {
        "id": ep.id, "url": ep.url, "events": events, "is_active": bool(ep.is_active),
        "created_at": ep.created_at.isoformat() if ep.created_at else None,
    }
    if include_secret:
        out["secret"] = ep.secret
    return out


def delivery_out(d: WebhookDelivery) -> dict:
    return {
        "id": d.id, "endpoint_id": d.endpoint_id, "event_type": d.event_type,
        "status": d.status, "response_code": d.response_code, "error": d.error or "",
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


def user_endpoints(db: Session, user: User) -> list[WebhookEndpoint]:
    return (db.query(WebhookEndpoint).filter(WebhookEndpoint.user_id == user.id)
            .order_by(WebhookEndpoint.id).all())
