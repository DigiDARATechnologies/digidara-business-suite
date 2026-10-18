import json
from datetime import datetime
from decimal import Decimal, InvalidOperation

from flask import current_app
from sqlalchemy import func

from extensions import db
from models.billing import CrmUsageEvent


RATE_CONFIG = {
    "whatsapp": "CRM_USAGE_WHATSAPP_PAISE_PER_MESSAGE",
    "ai": "CRM_USAGE_AI_PAISE_PER_REQUEST",
    "voice_ai": "CRM_USAGE_VOICE_PAISE_PER_CALL",
}


def _rate(service):
    try:
        return max(Decimal("0"), Decimal(str(current_app.config.get(RATE_CONFIG[service], 0) or 0)))
    except (InvalidOperation, KeyError):
        return Decimal("0")


def record_usage(tenant_id, service, usage_type, units=1, external_id=None, metadata=None):
    """Stage a successful provider usage event in the caller's transaction."""
    if not tenant_id or service not in RATE_CONFIG:
        return None
    try:
        quantity = max(Decimal("0"), Decimal(str(units or 0)))
    except InvalidOperation:
        quantity = Decimal("0")
    if quantity <= 0:
        return None
    normalized_external_id = str(external_id or "").strip()[:190] or None
    if normalized_external_id:
        existing = CrmUsageEvent.query.filter_by(
            tenant_id=int(tenant_id), service=service, external_id=normalized_external_id,
        ).first()
        if existing:
            return existing
    charge = int((quantity * _rate(service)).quantize(Decimal("1")))
    event = CrmUsageEvent(
        tenant_id=int(tenant_id), service=service, usage_type=str(usage_type)[:50], units=quantity,
        customer_charge_paise=charge, external_id=normalized_external_id,
        metadata_json=json.dumps(metadata or {}, ensure_ascii=False, default=str)[:16000],
    )
    db.session.add(event)
    return event


def month_summary(tenant_id, now=None):
    now = now or datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    end = datetime(now.year + (now.month == 12), 1 if now.month == 12 else now.month + 1, 1)
    rows = db.session.query(
        CrmUsageEvent.service,
        func.coalesce(func.sum(CrmUsageEvent.units), 0),
        func.coalesce(func.sum(CrmUsageEvent.customer_charge_paise), 0),
    ).filter(
        CrmUsageEvent.tenant_id == tenant_id,
        CrmUsageEvent.occurred_at >= start,
        CrmUsageEvent.occurred_at < end,
    ).group_by(CrmUsageEvent.service).all()
    by_service = {
        service: {"units": float(units), "charge_paise": int(charge)}
        for service, units, charge in rows
    }
    for service in RATE_CONFIG:
        by_service.setdefault(service, {"units": 0, "charge_paise": 0})
    return {
        "period": start.strftime("%Y-%m"),
        "services": by_service,
        "total_charge_paise": sum(item["charge_paise"] for item in by_service.values()),
        "rates_configured": {service: bool(_rate(service)) for service in RATE_CONFIG},
    }
