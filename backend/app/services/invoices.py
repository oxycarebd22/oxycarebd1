"""Unified invoices (Wave 3.1): sequential OXY-<year>-<6 digits> numbers,
company snapshot at issue time, backfill from paid sessions/orders."""
import json
import re
from datetime import datetime, timezone

from .. import config
from ..models import Invoice, PaymentOrder, PaymentSession, Plan, utcnow
from ..money import Money


def company_snapshot() -> dict:
    return {
        "name": config.COMPANY_NAME,
        "address": config.COMPANY_ADDRESS,
        "support_email": config.SUPPORT_EMAIL,
        "support_phone": config.SUPPORT_PHONE,
    }


def _next_number(db, year: int) -> str:
    rows = db.query(Invoice.number).filter(Invoice.number.like(f"OXY-{year}-%")).all()
    best = 0
    for (num,) in rows:
        m = re.search(r"-(\d+)$", num or "")
        if m:
            best = max(best, int(m.group(1)))
    return f"OXY-{year}-{best + 1:06d}"


def create_invoice(db, user_id, plan_id, amount_minor, currency, method="", gateway="",
                   status="paid", source_type="", source_id=None, issued_at=None,
                   period="monthly") -> Invoice | None:
    """Idempotent per (source_type, source_id) when a source is given."""
    if source_type and source_id is not None:
        existing = db.query(Invoice).filter(
            Invoice.source_type == source_type, Invoice.source_id == source_id).first()
        if existing:
            return existing
    issued = issued_at or utcnow()
    year = issued.year if hasattr(issued, "year") else datetime.now(timezone.utc).year
    inv = Invoice(
        number=_next_number(db, year), user_id=user_id, plan_id=plan_id,
        amount_minor=int(amount_minor), currency=(currency or "BDT").upper(),
        period=(period or "monthly").lower() if isinstance(period, str) else "monthly",
        method=method or gateway or "manual", gateway=gateway or "",
        status=status, issued_at=issued, source_type=source_type or "",
        source_id=source_id, company_snapshot=json.dumps(company_snapshot()),
    )
    db.add(inv)
    db.flush()
    return inv


def backfill_invoices(db) -> int:
    """Create invoices for paid sessions / verified orders (idempotent)."""
    created = 0
    for s in db.query(PaymentSession).filter(PaymentSession.status == "paid").order_by(PaymentSession.id).all():
        before = db.query(Invoice).filter(Invoice.source_type == "payment_session",
                                          Invoice.source_id == s.id).first()
        if before:
            continue
        cur = (s.currency or "BDT").upper()
        minor = int(s.amount) if cur == "USD" else int(s.amount) * 100
        create_invoice(db, s.user_id, s.plan_id, minor, cur, method=s.gateway, gateway=s.gateway,
                       source_type="payment_session", source_id=s.id,
                       issued_at=s.paid_at or s.created_at,
                       period=getattr(s, "period", "monthly") or "monthly")
        created += 1
    for o in db.query(PaymentOrder).filter(PaymentOrder.status == "verified").order_by(PaymentOrder.id).all():
        before = db.query(Invoice).filter(Invoice.source_type == "payment_order",
                                          Invoice.source_id == o.id).first()
        if before:
            continue
        create_invoice(db, o.user_id, o.plan_id, int(o.amount_bdt) * 100, "BDT",
                       method=o.method, gateway="manual", source_type="payment_order",
                       source_id=o.id, issued_at=getattr(o, "verified_at", None) or o.created_at,
                       period=getattr(o, "period", "monthly") or "monthly")
        created += 1
    if created:
        db.commit()
    return created


def invoice_out(db, inv: Invoice) -> dict:
    plan = db.get(Plan, inv.plan_id) if inv.plan_id else None
    money = Money(int(inv.amount_minor), inv.currency)
    gateway_amount = money.amount_minor // 100 if inv.currency == "BDT" else money.amount_minor
    try:
        snap = json.loads(inv.company_snapshot or "{}")
    except Exception:
        snap = {}
    return {
        "id": inv.id, "number": inv.number, "user_id": inv.user_id,
        "plan_id": inv.plan_id, "plan_name": plan.name if plan else None,
        "amount": gateway_amount, "amount_minor": inv.amount_minor,
        "currency": inv.currency, "amount_display": money.format(),
        "period": getattr(inv, "period", "monthly") or "monthly",
        "method": inv.method, "gateway": inv.gateway, "status": inv.status,
        "issued_at": inv.issued_at.isoformat() if inv.issued_at else None,
        "source_type": inv.source_type, "source_id": inv.source_id,
        "company": snap,
        # printable payload
        "printable": {
            "number": inv.number, "issued_at": inv.issued_at.isoformat() if inv.issued_at else None,
            "company": snap, "plan_name": plan.name if plan else None,
            "amount_display": money.format(), "currency": inv.currency,
            "amount_minor": inv.amount_minor, "status": inv.status,
            "period": getattr(inv, "period", "monthly") or "monthly",
        },
    }
