from extensions import db
from models import MessageLog, WhatsAppTemplateTrigger
from services.whatsapp_service import send_whatsapp_template, whatsapp_recipient


def template_for_trigger(event_key, tenant_id):
    trigger = WhatsAppTemplateTrigger.query.filter_by(tenant_id=tenant_id, event_key=event_key, enabled=True).first()
    template = trigger.template if trigger else None
    return template if template and template.tenant_id == tenant_id and template.status == "APPROVED" else None


def rendered_body(template, values):
    body = str(template.body_text or "")
    for index, value in enumerate(values, 1):
        body = body.replace(f"{{{{{index}}}}}", str(value or ""))
    return body


def send_operational_template(event_key, tenant_id, phone, values, recipient_type, recipient_id, recipient_name, dedupe_key):
    template = template_for_trigger(event_key, tenant_id)
    if not template:
        return None
    recipient = whatsapp_recipient(phone)
    if not recipient:
        return {"ok": False, "skipped": True, "error": "Recipient phone number is required"}
    marker = f"trigger:{event_key}:{dedupe_key}:{template.name}"
    existing = MessageLog.query.filter_by(tenant_id=tenant_id, template_used=marker).first()
    if existing:
        return {"ok": True, "duplicate": True, "message_log_id": existing.id}
    result = send_whatsapp_template(phone, template.name, template.language, values, tenant_id=tenant_id)
    db.session.add(MessageLog(
        tenant_id=tenant_id, recipient_type=recipient_type, recipient_id=recipient_id,
        recipient_name=recipient_name, recipient_phone=recipient, channel="WhatsApp",
        message_body=rendered_body(template, values), template_used=marker,
        status="sent" if result.get("ok") else "skipped" if result.get("skipped") else "failed",
    ))
    return result
