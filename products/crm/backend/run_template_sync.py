"""Reconcile every configured tenant's WhatsApp templates with Meta.

Run from the backend directory (for example from cron):
    python run_template_sync.py
"""
from datetime import datetime

from app import create_app
from extensions import db
from models import Integration, WhatsAppTemplate, WhatsAppTemplateAudit
from services.whatsapp_service import fetch_whatsapp_templates


def parts(item):
    components = item.get("components") or []
    header = next((part for part in components if part.get("type") == "HEADER"), {})
    body = next((part for part in components if part.get("type") == "BODY"), {})
    footer = next((part for part in components if part.get("type") == "FOOTER"), {})
    buttons = next((part.get("buttons") for part in components if part.get("type") == "BUTTONS"), []) or []
    return str(header.get("format") or "TEXT").upper(), body.get("text") or "", footer.get("text") or "", buttons


def reconcile_tenant(tenant_id):
    result = fetch_whatsapp_templates(limit=100, tenant_id=tenant_id)
    if not result.get("ok"):
        return {"tenant_id": tenant_id, "ok": False, "error": result.get("error")}
    count = 0
    for item in result.get("templates", []):
        meta_id = str(item.get("id") or f"{item.get('name')}:{item.get('language')}")
        row = WhatsAppTemplate.query.filter_by(tenant_id=tenant_id, meta_template_id=meta_id).first()
        if not row and item.get("name"):
            row = WhatsAppTemplate.query.filter_by(tenant_id=tenant_id, name=str(item.get("name")), language=str(item.get("language") or "en")).first()
        if not row:
            row = WhatsAppTemplate(tenant_id=tenant_id, meta_template_id=meta_id, source="meta", components=[])
            db.session.add(row)
        old = row.status
        row.meta_template_id = meta_id
        header, body, footer, buttons = parts(item)
        row.name = str(item.get("name") or "")
        row.language = str(item.get("language") or "en")
        row.category = str(item.get("category") or "").upper()
        row.status = str(item.get("status") or "PENDING").upper()
        row.components = item.get("components") or []
        row.header_type, row.body_text, row.footer_text, row.buttons = header, body, footer, buttons
        row.waba_id = str(result.get("waba_id") or "")
        row.rejection_reason = str(item.get("rejected_reason") or item.get("rejection_reason") or "") or None
        row.is_campaign_eligible = row.category != "AUTHENTICATION"
        row.last_synced_at = datetime.utcnow()
        db.session.flush()
        if old and old != row.status:
            db.session.add(WhatsAppTemplateAudit(tenant_id=tenant_id, template_id=row.id, event_type="scheduled_sync", from_status=old, to_status=row.status))
        count += 1
    db.session.commit()
    return {"tenant_id": tenant_id, "ok": True, "count": count}


if __name__ == "__main__":
    application = create_app()
    with application.app_context():
        tenant_ids = [row[0] for row in db.session.query(Integration.tenant_id).filter_by(type="whatsapp", is_active=True).distinct().all()]
        results = []
        for tenant_id in tenant_ids:
            try:
                results.append(reconcile_tenant(tenant_id))
            except Exception as exc:  # keep other tenants syncing after one failure
                db.session.rollback()
                application.logger.exception("WhatsApp template reconciliation failed for tenant %s", tenant_id)
                results.append({"tenant_id": tenant_id, "ok": False, "error": str(exc)})
        application.logger.info("WhatsApp template reconciliation: %s", results)
