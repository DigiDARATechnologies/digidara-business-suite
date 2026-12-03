import hashlib
import hmac
from flask import current_app, request, jsonify
from extensions import db
from models import CampaignRecipient, MessageLog
from services.integration_service import integration_config
from services.whatsapp_service import whatsapp_credentials
from services.campaign_service import process_webhook_payload


def process_signed_statuses():
    secret = current_app.config.get("CRM_META_APP_SECRET") or ""
    raw = request.get_data()
    expected = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not secret or not hmac.compare_digest(request.headers.get("X-Hub-Signature-256", ""), expected):
        return jsonify({"message": "Invalid Meta signature"}), 403
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("entry"), list):
        return jsonify({"message": "Invalid webhook payload"}), 400
    processed = 0
    for entry in payload["entry"]:
        if not isinstance(entry, dict): continue
        for change in entry.get("changes", []):
            if not isinstance(change, dict) or change.get("field") != "messages": continue
            value = change.get("value")
            if not isinstance(value, dict): continue
            metadata = value.get("metadata") or {}
            if not isinstance(metadata, dict): continue
            phone = str(metadata.get("phone_number_id") or "")
            for event in value.get("statuses", []):
                if not isinstance(event, dict) or not isinstance(event.get("id"), str): continue
                recipient = CampaignRecipient.query.filter_by(provider_message_id=event["id"]).first()
                message_log = MessageLog.query.filter_by(provider_message_id=event["id"]).first()
                if not recipient and not message_log: continue
                tid = recipient.tenant_id if recipient else message_log.tenant_id
                config = integration_config("whatsapp", tenant_id=tid)
                waba = str(config.get("waba_id") or config.get("business_account_id") or "")
                _, configured_phone, _ = whatsapp_credentials(tid)
                if not waba or not phone or waba != str(entry.get("id") or "") or phone != str(configured_phone): continue
                # Strip incoming messages and all other tenants' events. Original
                # bytes have already passed signature validation above.
                scoped = {"entry": [{"id": waba, "changes": [{"field": "messages", "value": {
                    "metadata": {"phone_number_id": phone}, "statuses": [event]}}]}]}
                processed += process_webhook_payload(scoped, tenant_id=tid)["processed"]
    db.session.commit()
    return jsonify({"processed": processed})
