import io
import re
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request
from werkzeug.utils import secure_filename

from extensions import db
from models import WhatsAppTemplate, WhatsAppTemplateAudit, WhatsAppTemplateMedia, WhatsAppTemplateTrigger
from services.integration_service import configured_agency_id
from services.whatsapp_service import (
    fetch_whatsapp_templates, submit_whatsapp_template, upload_template_sample,
    validate_whatsapp_credentials, whatsapp_meta_config,
)
from services.whatsapp_template_library import BLUEPRINTS, GROUPS, TRIGGERS, blueprint_for
from .utils import current_tenant_id, current_user, log_activity, permission_required

bp = Blueprint("whatsapp_templates", __name__, url_prefix="/api/whatsapp-templates")
ALLOWED_MEDIA = {"image/jpeg": {"jpg", "jpeg"}, "image/png": {"png"}, "image/webp": {"webp"}}
STATUSES = {"NOT_SUBMITTED", "SUBMITTING", "PENDING", "APPROVED", "REJECTED", "PAUSED", "DISABLED", "IN_APPEAL", "STALE"}


def scoped():
    return WhatsAppTemplate.query.filter_by(tenant_id=current_tenant_id())


def variables(body):
    return sorted({int(value) for value in re.findall(r"{{\s*(\d+)\s*}}", str(body or ""))})


def valid_variable_sequence(body):
    found = variables(body)
    return found == list(range(1, len(found) + 1))


def template_parts(item):
    components = item.get("components") or []
    header = next((part for part in components if str(part.get("type")).upper() == "HEADER"), {})
    body = next((part for part in components if str(part.get("type")).upper() == "BODY"), {})
    footer = next((part for part in components if str(part.get("type")).upper() == "FOOTER"), {})
    buttons = next((part.get("buttons") for part in components if str(part.get("type")).upper() == "BUTTONS"), []) or []
    return str(header.get("format") or "TEXT").upper(), body.get("text") or "", footer.get("text") or "", buttons


def audit(row, event_type, old=None, detail=None):
    db.session.add(WhatsAppTemplateAudit(
        tenant_id=row.tenant_id, template_id=row.id, event_type=event_type,
        from_status=old, to_status=row.status, detail=detail or {}, created_by=getattr(current_user(), "id", None),
    ))


def sync_from_meta():
    result = fetch_whatsapp_templates(after=request.args.get("after"), limit=request.args.get("limit", 100))
    if not result.get("ok"):
        return None, result
    now = datetime.utcnow()
    waba_id = str(result.get("waba_id") or "")
    rows = []
    seen = set()
    for item in result.get("templates", []):
        meta_id = str(item.get("id") or f"{item.get('name')}:{item.get('language')}")
        seen.add(meta_id)
        row = scoped().filter_by(meta_template_id=meta_id).first()
        if not row and item.get("name"):
            row = scoped().filter_by(name=str(item.get("name")), language=str(item.get("language") or "en")).first()
        if not row:
            row = WhatsAppTemplate(
                tenant_id=current_tenant_id(), agency_id=configured_agency_id(), meta_template_id=meta_id,
                source="meta", created_by=current_user().id,
            )
            db.session.add(row)
        old = row.status
        row.meta_template_id = meta_id
        header_type, body_text, footer_text, buttons = template_parts(item)
        row.name = str(item.get("name") or "")
        row.language = str(item.get("language") or "en")
        row.category = str(item.get("category") or "").upper()
        row.status = str(item.get("status") or "PENDING").upper()
        row.components = item.get("components") or []
        row.header_type, row.body_text, row.footer_text, row.buttons = header_type, body_text, footer_text, buttons
        row.waba_id = waba_id
        row.rejection_reason = str(item.get("rejected_reason") or item.get("rejection_reason") or "") or None
        row.is_campaign_eligible = row.category != "AUTHENTICATION"
        row.last_synced_at = now
        db.session.flush()
        if old and old != row.status:
            audit(row, "status_synced", old, {"source": "manual_sync"})
        rows.append(row)
    if not request.args.get("after") and not (result.get("paging") or {}).get("next"):
        scoped().filter(WhatsAppTemplate.meta_template_id.notin_(seen) if seen else True).update({"status": "STALE"}, synchronize_session=False)
    db.session.commit()
    return rows, result


def payload_for(data, blueprint=None):
    category = str((blueprint or {}).get("category") or data.get("category") or "UTILITY").upper()
    language = str(data.get("language") or "en").strip()
    body = str((blueprint or {}).get("body") or data.get("body") or "").strip()
    samples = data.get("sample_values") or (blueprint or {}).get("samples") or []
    header_type = str(data.get("header_type") or "NONE").upper()
    footer = str(data.get("footer") or "").strip()
    buttons = data.get("buttons") or []
    if category not in {"UTILITY", "MARKETING", "AUTHENTICATION"}:
        raise ValueError("Choose Utility, Marketing, or Authentication")
    if not valid_variable_sequence(body):
        raise ValueError("Variables must be sequential: {{1}}, {{2}}, {{3}}")
    required = variables(body)
    if len(samples) != len(required) or any(not str(value).strip() for value in samples):
        raise ValueError(f"Add exactly {len(required)} sample value(s) for Meta review")
    if category == "AUTHENTICATION":
        if not (blueprint or {}).get("otp"):
            raise ValueError("Use a ready-made Authentication template; custom authentication text is not allowed")
        return {
            "name": data["name"], "language": language, "category": category,
            "components": [
                {"type": "BODY", "add_security_recommendation": True},
                {"type": "FOOTER", "code_expiration_minutes": 10},
                {"type": "BUTTONS", "buttons": [{"type": "OTP", "otp_type": "COPY_CODE"}]},
            ],
        }, body, samples, "NONE", "", [{"type": "OTP", "otp_type": "COPY_CODE"}]
    components = []
    if header_type == "IMAGE":
        handle = str(data.get("sample_media_handle") or "").strip()
        if not handle:
            raise ValueError("Upload a sample image before submitting this image template")
        components.append({"type": "HEADER", "format": "IMAGE", "example": {"header_handle": [handle]}})
    elif header_type not in {"NONE", "TEXT"}:
        raise ValueError("Only text or image headers are supported")
    body_component = {"type": "BODY", "text": body}
    if required:
        body_component["example"] = {"body_text": [[str(value) for value in samples]]}
    components.append(body_component)
    if footer:
        components.append({"type": "FOOTER", "text": footer[:60]})
    clean_buttons = []
    for item in buttons[:10]:
        button_type = str(item.get("type") or "QUICK_REPLY").upper()
        if button_type not in {"QUICK_REPLY", "URL", "PHONE_NUMBER"}:
            raise ValueError("Use Quick reply, Website, or Phone buttons")
        clean = {"type": button_type, "text": str(item.get("text") or "").strip()[:25]}
        if not clean["text"]:
            raise ValueError("Every button needs a label")
        if button_type == "URL": clean["url"] = str(item.get("url") or "").strip()
        if button_type == "PHONE_NUMBER": clean["phone_number"] = str(item.get("phone_number") or "").strip()
        clean_buttons.append(clean)
    if clean_buttons:
        components.append({"type": "BUTTONS", "buttons": clean_buttons})
    return {"name": data["name"], "language": language, "category": category, "components": components}, body, samples, header_type, footer, clean_buttons


@bp.get("")
@permission_required("settings", "view")
def list_templates():
    rows = scoped().order_by(WhatsAppTemplate.updated_at.desc()).all()
    triggers = {row.event_key: row.to_dict() for row in WhatsAppTemplateTrigger.query.filter_by(tenant_id=current_tenant_id()).all()}
    return jsonify({
        "library": BLUEPRINTS, "groups": GROUPS, "trigger_definitions": TRIGGERS,
        "templates": [row.to_dict() for row in rows], "triggers": triggers,
        "configuration": validate_whatsapp_credentials(require_waba=True),
    })


@bp.post("/sample-media")
@permission_required("campaigns", "manage_templates")
def sample_media():
    upload = request.files.get("file")
    if not upload or not upload.filename:
        return jsonify({"message": "Choose a sample image"}), 400
    filename = secure_filename(upload.filename)
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if upload.mimetype not in ALLOWED_MEDIA or extension not in ALLOWED_MEDIA[upload.mimetype]:
        return jsonify({"message": "Choose a JPG, PNG, or WEBP image"}), 400
    content = upload.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        return jsonify({"message": "Sample image must be 5 MB or smaller"}), 413
    result = upload_template_sample(content, upload.mimetype, filename)
    if not result.get("ok") or not result.get("handle"):
        return jsonify({"message": result.get("error") or "Meta sample upload failed"}), 502
    media = WhatsAppTemplateMedia(
        tenant_id=current_tenant_id(), filename=filename, mime_type=upload.mimetype,
        meta_handle=result["handle"], created_by=current_user().id,
    )
    db.session.add(media)
    db.session.commit()
    return jsonify({"id": media.id, "filename": media.filename, "handle": media.meta_handle}), 201


@bp.post("/submit")
@permission_required("campaigns", "manage_templates")
def submit():
    data = request.get_json() or {}
    blueprint = blueprint_for(str(data.get("blueprint_key") or ""))
    raw_name = str(data.get("name") or (f"digidara_{blueprint['key']}" if blueprint else "")).lower().strip()
    name = re.sub(r"[^a-z0-9_]+", "_", raw_name).strip("_")
    if not name or len(name) > 190:
        return jsonify({"message": "Use a template name with lowercase letters, numbers, and underscores"}), 400
    data["name"] = name
    try:
        meta_payload, body, samples, header_type, footer, buttons = payload_for(data, blueprint)
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    existing = scoped().filter_by(name=name, language=meta_payload["language"]).first()
    if existing and existing.status not in {"REJECTED", "DISABLED", "NOT_SUBMITTED", "STALE"}:
        return jsonify({"message": "This template is already submitted. Sync Meta to see its latest status."}), 409
    row = existing or WhatsAppTemplate(
        tenant_id=current_tenant_id(), agency_id=configured_agency_id(), meta_template_id=f"local:{uuid.uuid4().hex}",
        name=name, language=meta_payload["language"], status="NOT_SUBMITTED", components=[], created_by=current_user().id,
    )
    if not existing: db.session.add(row)
    old = row.status
    row.status = "SUBMITTING"
    row.source = "library" if blueprint else "custom"
    row.blueprint_key = blueprint["key"] if blueprint else None
    row.category = meta_payload["category"]
    row.components = meta_payload["components"]
    row.header_type, row.body_text, row.footer_text, row.buttons = header_type, body, footer, buttons
    row.sample_values = samples
    row.sample_media_handle = data.get("sample_media_handle") or None
    row.sample_media_filename = data.get("sample_media_filename") or None
    row.is_campaign_eligible = bool((blueprint or {}).get("campaign_eligible", True)) and row.category != "AUTHENTICATION"
    row.waba_id = whatsapp_meta_config().get("waba_id") or None
    db.session.flush()
    audit(row, "submission_started", old, {"blueprint_key": row.blueprint_key})
    db.session.commit()
    result = submit_whatsapp_template(meta_payload)
    old = row.status
    if result.get("ok"):
        response = result.get("data") or {}
        row.meta_template_id = str(response.get("id") or row.meta_template_id)
        row.status = str(response.get("status") or "PENDING").upper()
        row.category = str(response.get("category") or row.category).upper()
        row.submitted_at = datetime.utcnow()
        row.rejection_reason = None
        audit(row, "submitted", old, {"meta_template_id": row.meta_template_id})
        log_activity(current_user().id, "whatsapp_template_submitted", "whatsapp_template", row.id, row.name)
        db.session.commit()
        return jsonify(row.to_dict()), 201
    row.status = "REJECTED" if int(result.get("status_code") or 500) < 500 else "NOT_SUBMITTED"
    row.rejection_reason = str(result.get("error") or "Meta submission failed")[:2000]
    audit(row, "submission_failed", old, {"error_code": result.get("error_code")})
    db.session.commit()
    status = int(result.get("status_code") or 502)
    return jsonify({"message": row.rejection_reason, "template": row.to_dict()}), status if 400 <= status < 600 else 502


@bp.post("/sync")
@permission_required("campaigns", "manage_templates")
def sync():
    rows, result = sync_from_meta()
    if rows is None:
        status = int(result.get("status_code") or 502)
        return jsonify({"message": result.get("error") or "Could not synchronize Meta templates"}), status if 400 <= status < 600 else 502
    return jsonify({"items": [row.to_dict() for row in rows], "count": len(rows), "paging": result.get("paging") or {}})


@bp.put("/triggers/<event_key>")
@permission_required("settings", "update")
def save_trigger(event_key):
    definition = next((item for item in TRIGGERS if item["key"] == event_key), None)
    if not definition:
        return jsonify({"message": "Unknown operational trigger"}), 404
    data = request.get_json() or {}
    template_id = data.get("template_id")
    template = scoped().filter_by(id=template_id, status="APPROVED").first() if template_id else None
    if data.get("enabled") and not template:
        return jsonify({"message": "Select an approved template before enabling this trigger"}), 400
    if event_key == "login_otp" and template and template.category != "AUTHENTICATION":
        return jsonify({"message": "Login OTP requires an approved Authentication template"}), 400
    if event_key != "login_otp" and template and template.category == "AUTHENTICATION":
        return jsonify({"message": "Authentication templates cannot be used for this trigger"}), 400
    row = WhatsAppTemplateTrigger.query.filter_by(tenant_id=current_tenant_id(), event_key=event_key).first()
    if not row:
        row = WhatsAppTemplateTrigger(tenant_id=current_tenant_id(), event_key=event_key)
        db.session.add(row)
    row.enabled = bool(data.get("enabled"))
    row.template_id = template.id if template else None
    row.variable_mapping = data.get("variable_mapping") or {}
    db.session.commit()
    return jsonify(row.to_dict())
