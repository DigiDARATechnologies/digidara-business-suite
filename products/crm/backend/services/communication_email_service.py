from html import escape

from extensions import db
from models import MessageLog
from services.email_service import send_email


def message_status(result):
    if result.get("ok"):
        return "sent"
    if result.get("skipped"):
        return "skipped"
    return "failed"


def send_communication_email_copy(
    *,
    recipient_email,
    subject,
    body,
    tenant_id,
    recipient_type,
    recipient_id,
    recipient_name,
    template_used,
    followup_id=None,
    campaign_id=None,
):
    """Send and audit an email copy using the tenant Gmail integration."""
    # Scheduled WhatsApp retries must not deliver the same successful email
    # more than once for a campaign recipient or AI follow-up.
    if campaign_id is not None or followup_id is not None:
        existing = MessageLog.query.filter_by(
            tenant_id=tenant_id,
            campaign_id=campaign_id,
            followup_id=followup_id,
            recipient_type=recipient_type,
            recipient_id=recipient_id,
            channel="Email",
            status="sent",
        ).first()
        if existing:
            return {"ok": True, "deduplicated": True, "message_log_id": existing.id}
    safe_body = escape(str(body or "")).replace("\n", "<br>")
    result = send_email(
        recipient_email,
        str(subject or "Message from Digidara Technologies")[:190],
        f"<p>{safe_body}</p>",
        tenant_id=tenant_id,
    )
    db.session.add(MessageLog(
        tenant_id=tenant_id,
        campaign_id=campaign_id,
        followup_id=followup_id,
        recipient_type=recipient_type,
        recipient_id=recipient_id,
        recipient_name=recipient_name,
        channel="Email",
        message_body=body,
        template_used=template_used,
        status=message_status(result),
        provider_status="accepted" if result.get("ok") else message_status(result),
        error_message=str(result.get("error") or "")[:1000] or None,
    ))
    return result
