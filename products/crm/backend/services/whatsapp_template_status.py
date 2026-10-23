from datetime import datetime

from extensions import db
from models import WhatsAppTemplate, WhatsAppTemplateAudit


def process_template_status_webhook(payload, tenant_id=None):
    """Apply Meta template-status events by WABA + template identity."""
    processed = 0
    for entry in payload.get("entry", []):
        waba_id = str(entry.get("id") or "")
        if not waba_id:
            continue
        for change in entry.get("changes", []):
            if change.get("field") not in {"message_template_status_update", "message_template_quality_update"}:
                continue
            value = change.get("value") or {}
            meta_id = str(value.get("message_template_id") or value.get("id") or "")
            name = str(value.get("message_template_name") or value.get("name") or "")
            language = str(value.get("message_template_language") or value.get("language") or "")
            query = WhatsAppTemplate.query.filter_by(waba_id=waba_id)
            if tenant_id is not None: query = query.filter_by(tenant_id=tenant_id)
            row = query.filter_by(meta_template_id=meta_id).first() if meta_id else None
            if not row and name:
                query = query.filter_by(name=name)
                if language: query = query.filter_by(language=language)
                row = query.first()
            if not row:
                continue
            old = row.status
            row.status = str(value.get("event") or value.get("status") or old).upper()
            row.category = str(value.get("category") or row.category or "").upper()
            row.rejection_reason = str(value.get("reason") or value.get("rejection_reason") or "") or None
            row.last_synced_at = datetime.utcnow()
            db.session.add(WhatsAppTemplateAudit(
                tenant_id=row.tenant_id, template_id=row.id, event_type="webhook_status",
                from_status=old, to_status=row.status,
                detail={"waba_id": waba_id, "reason": row.rejection_reason},
            ))
            processed += 1
    if processed: db.session.commit()
    return processed
