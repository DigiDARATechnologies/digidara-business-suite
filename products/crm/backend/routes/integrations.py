import hashlib
import hmac
import json
import re
import secrets
import time
from datetime import datetime, timedelta, timezone

import requests
from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import ActivityLog, InboundWebhook, Integration, IntegrationConnectCode, IntegrationReceipt, Lead, Tenant, TenantSyncSource, User
from routes.utils import LEGACY_TENANT_ID, admin_required, current_tenant_id, current_user, log_activity, login_required, permission_required, tenant_get_or_404
from services.lead_acknowledgement_service import send_lead_acknowledgement
from services.lead_scoring_service import lead_scoring_signature, rescore_if_changed
from services.lead_identity_service import DuplicateLeadError, ensure_unique_lead_identity, find_lead_by_identity
from services import plan_service
from services.billing_usage_service import record_usage

bp = Blueprint("integrations", __name__, url_prefix="/api/integrations")

SOURCES = {"website", "chatbot", "whatsapp", "instagram", "messenger", "email", "inperson"}
AUTOMATION_SOURCE_CHANNELS = {"website":"chatbot", "widget":"chatbot", "chatbot":"chatbot", "whatsapp":"whatsapp", "instagram":"instagram", "messenger":"messenger"}
SOURCE_SYSTEM_DEFAULTS = {"google_form": "website"}
CATEGORIES = {"course", "internship", "business"}
STATUSES = {"new", "contacted", "qualified", "won", "lost", "converted", "closed", "not_interested"}
MAX_CLOCK_SKEW_SECONDS = 300
# Products whose sender treats any 2xx as "delivered": an unlinked lead from
# them gets a non-2xx reply so it stays queued until the workspace is linked
# once, manually, through a Settings connect code.
LINK_REQUIRED_SOURCES = {"voice_ai", "chatbot"}
CONNECTABLE_SOURCES = {"voice-ai": "voice_ai", "automation": "chatbot"}
CONNECT_CODE_TTL = timedelta(minutes=15)
CONNECT_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
# Voice AI's own per-call label; "unrated" = called but no hot/warm/cold label;
# "not_called" = Voice AI customer never called (contact-only, opt-in).
VOICE_TIERS = ("hot", "warm", "cold", "unrated", "not_called")
AUTOMATION_TIERS = ("hot", "warm", "cold", "unrated", "not_chatted")
AUTOMATION_CHANNELS = {"chatbot": "Chatbot", "whatsapp": "WhatsApp", "instagram": "Instagram", "messenger": "Messenger"}
IST_OFFSET = timedelta(hours=5, minutes=30)

GOOGLE_FORM_CONTAINERS = {"answers", "formdata", "namedvalues", "responses"}
FIELD_ALIASES = {
    "name": {"name", "fullname", "studentname", "candidatename", "yourname"},
    "phone": {"phone", "phonenumber", "mobile", "mobilenumber", "contactnumber", "whatsappnumber"},
    "email": {"email", "emailaddress"},
    "company": {"company", "companyname", "organization", "organisation"},
    "service": {"service", "serviceinterested", "interestedservice", "program", "programme"},
    "lead_category": {"leadcategory", "category", "enquirytype", "inquirytype", "leadtype"},
    "qualification": {"qualification", "educationalqualification", "education"},
    "program_duration": {"programduration", "programmeduration", "duration", "internshipduration"},
    "course_name": {"coursename", "course", "interestedcourse", "courseinterested"},
    "internship_name": {"internshipname", "internship", "interestedinternship", "internshipinterested"},
    "business_name": {"businessname", "clientname"},
    "business_requirement": {"businessrequirement", "projectrequirement", "requirement"},
    "notes": {"notes", "note", "message", "comments", "comment", "additionalinformation", "query"},
    "city": {"city", "location", "place"},
    "destination": {"destination", "traveldestination", "preferredlocation"},
    "travel_date": {"traveldate", "preferredtraveldate"},
    "marketing_opt_in": {"marketingoptin", "marketingconsent", "promotionalconsent"},
    "whatsapp_opt_in": {"whatsappoptin", "whatsappconsent"},
    "status": {"status", "leadstatus"},
    "external_id": {"externalid", "responseid", "formresponseid", "id"},
    "external_created_at": {"externalcreatedat", "createdat", "timestamp", "submittedat", "submissiontime"},
}
ALIAS_TO_FIELD = {
    alias: field
    for field, aliases in FIELD_ALIASES.items()
    for alias in aliases
}


def parse_datetime(value, assume_ist=False):
    if not value:
        return None
    text = clean(value)
    parsed = None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        for date_format in (
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y %H:%M",
            "%m/%d/%Y %H:%M:%S",
            "%m/%d/%Y %H:%M",
        ):
            try:
                parsed = datetime.strptime(text, date_format)
                break
            except ValueError:
                continue
    if parsed is None:
        return None
    if parsed.tzinfo is not None:
        return parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed - IST_OFFSET if assume_ist else parsed


def expected_signature(timestamp, body):
    secret = current_app.config.get("CRM_INTEGRATION_SIGNING_SECRET") or ""
    signed = f"{timestamp}.".encode("utf-8") + body
    return hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()


def verify_request():
    api_key = current_app.config.get("CRM_INTEGRATION_API_KEY") or ""
    signing_secret = current_app.config.get("CRM_INTEGRATION_SIGNING_SECRET") or ""
    if not api_key or not signing_secret:
        return "CRM integration secrets are not configured"
    if not hmac.compare_digest(request.headers.get("X-CRM-API-Key", ""), api_key):
        return "Invalid integration API key"
    timestamp = request.headers.get("X-CRM-Timestamp", "")
    try:
        sent_at = int(timestamp)
    except ValueError:
        return "Invalid integration timestamp"
    if abs(int(time.time()) - sent_at) > MAX_CLOCK_SKEW_SECONDS:
        return "Integration timestamp expired"
    signature = request.headers.get("X-CRM-Signature", "")
    if not hmac.compare_digest(signature, expected_signature(timestamp, request.get_data() or b"")):
        return "Invalid integration signature"
    return None


def clean(value):
    return str(value).strip() if value is not None else ""


def normalized_key(value):
    return re.sub(r"[^a-z0-9]", "", clean(value).lower())


def scalar_value(value):
    if isinstance(value, (list, tuple)):
        return next((clean(item) for item in value if clean(item)), "")
    if isinstance(value, dict):
        for key in ("answer", "value", "text"):
            if clean(value.get(key)):
                return clean(value[key])
        return ""
    return clean(value)


def canonical_field(label):
    key = normalized_key(label)
    field = ALIAS_TO_FIELD.get(key)
    if field:
        return field
    if "email" in key:
        return "email"
    if any(token in key for token in ("phone", "mobile", "whatsapp", "contactnumber")):
        return "phone"
    if "qualification" in key or key.startswith("education"):
        return "qualification"
    if "duration" in key:
        return "program_duration"
    if "timestamp" in key or "submittedat" in key or "submissiontime" in key:
        return "external_created_at"
    if "consent" in key and "whatsapp" in key:
        return "whatsapp_opt_in"
    if "consent" in key or "marketingoptin" in key:
        return "marketing_opt_in"
    if "internship" in key:
        return "internship_name"
    if "course" in key:
        return "course_name"
    if "business" in key and any(token in key for token in ("requirement", "service", "project")):
        return "business_requirement"
    if "company" in key or "businessname" in key:
        return "business_name"
    if key.endswith("name") and not any(token in key for token in ("course", "internship", "business", "company")):
        return "name"
    return None


def google_form_payload(data):
    """Promote Google Forms question headings/namedValues into CRM fields."""
    canonical = {}
    note_parts = []

    def add(label, raw_value, keep_unknown=False):
        value = scalar_value(raw_value)
        if not value:
            return
        field = canonical_field(label)
        if field == "notes":
            note_parts.append(value)
        elif field and field not in canonical:
            canonical[field] = value
        elif keep_unknown:
            note_parts.append(f"{clean(label)}: {value}")

    # Explicit top-level values win over question-heading aliases.
    for field in FIELD_ALIASES:
        if field in data and field != "notes":
            add(field, data[field])

    for label, value in data.items():
        key = normalized_key(label)
        if key in GOOGLE_FORM_CONTAINERS:
            if isinstance(value, dict):
                for question, answer in value.items():
                    add(question, answer, keep_unknown=True)
            elif isinstance(value, list):
                for response in value:
                    if not isinstance(response, dict):
                        continue
                    question = response.get("question") or response.get("title") or response.get("name")
                    answer = response.get("answer") or response.get("value") or response.get("text")
                    if question:
                        add(question, answer, keep_unknown=True)
        elif label not in FIELD_ALIASES and canonical_field(label):
            add(label, value)

    raw_notes = data.get("notes") or data.get("message") or data.get("last_message")
    if isinstance(raw_notes, dict):
        for question, answer in raw_notes.items():
            add(question, answer, keep_unknown=True)
    elif clean(raw_notes):
        text = clean(raw_notes)
        parsed_json = None
        if text.startswith("{"):
            try:
                parsed_json = json.loads(text)
            except (TypeError, ValueError):
                parsed_json = None
        if isinstance(parsed_json, dict):
            for question, answer in parsed_json.items():
                add(question, answer, keep_unknown=True)
        else:
            labeled_lines = 0
            plain_lines = []
            for line in text.splitlines():
                match = re.match(r"^\s*([^:=]{2,100})\s*[:=]\s*(.+?)\s*$", line)
                if match:
                    labeled_lines += 1
                    add(match.group(1), match.group(2), keep_unknown=True)
                elif clean(line):
                    plain_lines.append(clean(line))
            if labeled_lines:
                note_parts.extend(plain_lines)
            else:
                note_parts.append(text)

    canonical["notes"] = "\n".join(dict.fromkeys(note_parts)) or None
    return canonical


VOICE_NOTE_FIELDS = (
    ("Qualification", "qualification"),
    ("Qualification summary", "qualification_summary"),
    ("Call summary", "summary"),
    ("Lead score", "lead_score"),
    ("Outcome", "outcome"),
    ("Follow-up required", "followup_required"),
    ("Follow-up date", "followup_date"),
    ("Voice event", "event_id"),
    ("Call reference", "call_reference"),
)


def _voice_call_notes(existing_notes, data):
    """Fold Voice AI call context into lead notes (additive, voice_ai only).

    The sender's own `notes`/`message` (already in existing_notes) stay first;
    every present Voice AI field is appended as a labelled line so the Lead
    Dashboard shows who called, what was discussed, and what happens next.
    """
    parts = [existing_notes] if existing_notes else []
    for label, key in VOICE_NOTE_FIELDS:
        value = clean(data.get(key))
        if value:
            parts.append(f"{label}: {value}")
    return "\n".join(parts) or None


def automation_custom_values(fields, selected_form, supplied):
    """Map explicit enquiry fields to exact tenant custom labels/options."""
    if not isinstance(supplied, dict):
        return supplied
    values = dict(supplied)
    for field in (selected_form or {}).get("fields", []):
        key = field.get("key", "")
        if not key.startswith("cf_") or key in values:
            continue
        native = canonical_field(field.get("label", ""))
        if native not in {"course_name", "internship_name", "business_name", "business_requirement", "qualification", "program_duration", "city"}:
            continue
        value = fields.get(native)
        if not isinstance(value, str) or not value.strip():
            continue
        if field.get("type") == "select":
            options = [o for o in field.get("options", []) if o.get("active", True) and
                       value.strip().casefold() in {str(o.get("key", "")).casefold(), str(o.get("label", "")).strip().casefold()}]
            if len(options) != 1:
                continue
            value = options[0]["key"]
        elif field.get("type") not in {"text", "textarea"}:
            continue
        values[key] = value
    return values


def normalize_payload(data, inbound_webhook=False):
    source_system = "webhook" if inbound_webhook else clean(data.get("source_system") or data.get("source") or "whatsapp").lower()
    allowed_sources = current_app.config.get("INTEGRATION_ALLOWED_SOURCES") or ["whatsapp", "chatbot", "website"]
    if not inbound_webhook and source_system not in allowed_sources:
        raise ValueError("Source system is not allowed")
    if inbound_webhook:
        # Map common form/Zapier field names (Full Name, Mobile, Course, ...)
        # the same way Google Form rows are mapped.
        data = {**data, **google_form_payload(data)}
    if source_system == "google_form":
        data = {**data, **google_form_payload(data)}
    requested_source = clean(data.get("source")).lower()
    source = requested_source if requested_source in SOURCES else "website" if inbound_webhook else SOURCE_SYSTEM_DEFAULTS.get(
        source_system, source_system if source_system in SOURCES else "chatbot"
    )
    inferred_category = "business" if clean(data.get("business_requirement") or data.get("business_name")) else (
        "internship" if clean(data.get("internship_name")) else "course"
    )
    category = clean(data.get("lead_category") or data.get("category") or inferred_category).lower()
    if category not in CATEGORIES:
        category = "business" if clean(data.get("business_requirement") or data.get("business_name")) else "course"
    status = clean(data.get("status") or "new").lower()
    lead = {
        "name": clean(data.get("name") or data.get("full_name") or (
            "Google Form Lead" if source_system == "google_form"
            else "Voice AI Caller" if source_system == "voice_ai"
            else "Webhook Lead" if source_system == "webhook"
            else "WhatsApp User"
        )),
        "phone": clean(data.get("phone") or data.get("mobile") or data.get("whatsapp_number")),
        "email": clean(data.get("email")) or None,
        "company": clean(data.get("company") or data.get("business_name")) or None,
        "service": clean(data.get("service") or data.get("course_name") or data.get("internship_name") or data.get("business_requirement") or ("Webhook Enquiry" if inbound_webhook else "WhatsApp Enquiry")),
        "lead_category": category,
        "qualification": clean(data.get("qualification")) or None,
        "program_duration": clean(data.get("program_duration")) or None,
        "course_name": clean(data.get("course_name")) or None,
        "internship_name": clean(data.get("internship_name")) or None,
        "business_name": clean(data.get("business_name") or data.get("company")) or None,
        "business_requirement": clean(data.get("business_requirement")) or None,
        "source": source,
        "status": status if status in STATUSES else "new",
        "notes": clean(data.get("notes") or data.get("message") or data.get("last_message")) or None,
        "city": clean(data.get("city")) or None,
        "destination": clean(data.get("destination")) or None,
        "travel_date": parse_datetime(data.get("travel_date")).date() if parse_datetime(data.get("travel_date")) else None,
        "source_system": source_system,
        # Webhook senders' own ids are not trusted for matching (another
        # workspace's tool could reuse them); webhook leads match by phone/email.
        "external_id": None if inbound_webhook else clean(data.get("external_id") or data.get("id") or data.get("message_id")) or None,
        "external_created_at": parse_datetime(
            data.get("external_created_at") or data.get("created_at"),
            assume_ist=source_system == "google_form",
        ),
    }
    lead["source_channel"] = None
    if source_system == "chatbot" and data.get("channel") not in (None, ""):
        channel = clean(data["channel"]).lower()
        if channel not in AUTOMATION_SOURCE_CHANNELS:
            raise ValueError("Automation channel is not supported")
        lead["source_channel"] = AUTOMATION_SOURCE_CHANNELS[channel]
        lead["source"] = lead["source_channel"]
    if source_system == "voice_ai":
        # Voice AI call context (docs/integration/VOICE_TO_CRM_IMPLEMENTATION.md):
        # the caller's call summary/score/outcome are informational and belong
        # in notes + the integration activity log, never in lead columns that
        # carry different meaning (e.g. `qualification` is educational here).
        lead["notes"] = _voice_call_notes(lead["notes"], data)
        lead["qualification"] = None
    if inbound_webhook and clean(data.get("summary")):
        lead["notes"] = _voice_call_notes(lead["notes"], data)
    # Keep explicit, non-empty input separate from generated create defaults.
    supplied = {key for key, value in lead.items() if value not in (None, "") and key in data and clean(data.get(key))}
    aliases = {"name": ("full_name",), "phone": ("mobile", "whatsapp_number"),
               "service": ("course_name", "internship_name", "business_requirement"),
               "lead_category": ("category",), "external_id": ("id", "message_id"),
               "external_created_at": ("created_at",)}
    for key, keys in aliases.items():
        if any(clean(data.get(alias)) for alias in keys) and lead.get(key) not in (None, ""):
            supplied.add(key)
    if requested_source not in SOURCES:
        supplied.discard("source")
    if clean(data.get("lead_category") or data.get("category")).lower() not in CATEGORIES:
        supplied.discard("lead_category")
    if clean(data.get("source_system") or data.get("source")).lower() == "chatbot" and clean(data.get("channel")).lower() in AUTOMATION_SOURCE_CHANNELS:
        supplied.update({"source_channel", "source"})
    if inbound_webhook:
        supplied.discard("source_system")
    if lead["notes"]:
        supplied.add("notes")
    lead["_supplied"] = supplied
    if not lead["phone"]:
        raise ValueError("Phone is required")
    if inbound_webhook:
        temperature = clean(data.get("temperature") or data.get("tag")).lower()
        lead["_temperature"] = temperature if temperature in ("hot", "warm", "cold") else None
    affirmative = {"1", "true", "yes", "y", "consent", "agreed", "i agree"}
    for consent_field in ("marketing_opt_in", "whatsapp_opt_in"):
        if data.get(consent_field) not in (None, ""):
            lead[consent_field] = clean(data.get(consent_field)).lower() in affirmative
    return lead


def apply_lead_fields(lead, fields):
    for key, value in fields.items():
        setattr(lead, key, value)
    if lead.lead_category == "course":
        lead.service = lead.course_name or lead.service or "Course Enquiry"
        lead.program_duration = None
        lead.company = None
        lead.business_name = None
        lead.business_requirement = None
    elif lead.lead_category == "internship":
        lead.service = lead.internship_name or lead.service or "Internship Enquiry"
        lead.company = None
        lead.business_name = None
        lead.business_requirement = None
    elif lead.lead_category == "business":
        lead.service = lead.business_requirement or lead.service or "Business Enquiry"
        lead.qualification = None
        lead.program_duration = None
        lead.course_name = None
        lead.internship_name = None
        lead.company = lead.business_name or lead.company
    return lead


def resolve_crm_tenant(source_system, incoming_tenant_id):
    """Which CRM tenant an inbound synced lead belongs to.

    voice-ai and web-chatbot are themselves multi-tenant, so the tenant_id
    they send identifies one of THEIR tenants, not a CRM tenant directly --
    tenant_sync_sources is the mapping between the two. Unmapped or missing
    source tenants must fail closed; silently assigning them to a default
    workspace would leak one customer's records into another workspace."""
    if incoming_tenant_id:
        mapping = TenantSyncSource.query.filter_by(
            source_system=source_system, source_tenant_id=str(incoming_tenant_id),
        ).first()
        if mapping:
            return mapping.crm_tenant_id
    return None


def _ingest_rows_unreceipted(rows, tenant_for, normalize=None):
    """Create/update leads for a batch of incoming rows -- shared by the signed
    product integration (/leads) and a workspace's incoming webhook. Only how
    the workspace is chosen differs (`tenant_for(fields, row)`); matching,
    validation, scoring and logging are identical. Adds to the session only;
    the caller commits."""
    normalize = normalize or normalize_payload
    created = 0
    updated = 0
    skipped = []
    items = []
    unlinked = 0
    tenant_access = {}

    for index, row in enumerate(rows):
        try:
            fields = normalize(row)
        except ValueError as exc:
            skipped.append({"index": index, "reason": str(exc)})
            continue

        resolved_tenant_id = tenant_for(fields, row)
        if resolved_tenant_id is None:
            if fields["source_system"] in LINK_REQUIRED_SOURCES:
                unlinked += 1
            skipped.append({"index": index, "reason": "Source tenant is not mapped to a CRM workspace"})
            continue
        if resolved_tenant_id not in tenant_access:
            tenant = db.session.get(Tenant, resolved_tenant_id)
            tenant_access[resolved_tenant_id] = bool(
                tenant and tenant.status == "active" and plan_service.available(tenant, "sources")
            )
        if not tenant_access[resolved_tenant_id]:
            skipped.append({"index": index, "reason": "CRM workspace plan is inactive or does not allow connected sources"})
            continue

        if fields["source_system"] == "google_form":
            admin = User.query.filter(
                User.tenant_id == resolved_tenant_id, User.role == "admin", User.is_active == 1,
            ).order_by(User.id.asc()).first()
            if not admin:
                skipped.append({"index": index, "reason": "No active admin user is available for Google Form assignment"})
                continue
            fields["assigned_to"] = admin.id

        lead = None
        if fields.get("external_id"):
            lead = Lead.query.filter_by(tenant_id=resolved_tenant_id, source_system=fields["source_system"], external_id=fields["external_id"]).first()
        if not lead:
            try:
                lead = find_lead_by_identity(resolved_tenant_id, fields["phone"], fields.get("email"))
            except DuplicateLeadError as exc:
                skipped.append({"index": index, "reason": str(exc)})
                continue

        is_new = lead is None
        supplied = fields.pop("_supplied", None)
        webhook_temperature = fields.pop("_temperature", None)
        incoming_source = fields["source_system"]
        incoming_external_id = fields.get("external_id")
        note_entry = fields.get("notes")
        preserve_existing = not is_new and incoming_source in {"voice_ai", "webhook", "chatbot"}
        if preserve_existing:
            fields = {key: value for key, value in fields.items()
                      if key in supplied and value not in (None, "")
                      and key not in {"status", "stage", "assigned_to", "notes"}}
            # Acquisition source is supplied explicitly by the product, not inferred.
            if incoming_source in {"voice_ai", "chatbot"}:
                fields["source_system"] = incoming_source
        from services.lead_customization_service import apply_custom_values, config_for_tenant, form_for_key, validate_custom_values
        configuration = config_for_tenant(resolved_tenant_id)
        custom_data = {"custom_fields": row.get("custom_fields", {}) if isinstance(row, dict) else {}}
        if preserve_existing and isinstance(custom_data["custom_fields"], dict):
            custom_data["custom_fields"] = {key: value for key, value in custom_data["custom_fields"].items() if value not in (None, "", [])}
        selected_form = form_for_key(configuration, (row.get("lead_form_key") if isinstance(row, dict) else None) or (lead.lead_form_key if lead else None), include_disabled=lead is not None)
        if incoming_source == "chatbot" and row.get("lead_form_key") == "historical_import":
            if lead is not None:
                selected_form = form_for_key(configuration, lead.lead_form_key, include_disabled=True)
            elif not selected_form or selected_form.get("key") != "historical_import":
                skipped.append({"index": index, "reason": "Historical import form must be configured before replay"})
                continue
        if incoming_source == "chatbot":
            custom_data["custom_fields"] = automation_custom_values(fields, selected_form, custom_data["custom_fields"])
        if configuration.get("business_neutral") and is_new:
            fields["lead_category"] = "generic"
            fields["service"] = (row.get("service") if isinstance(row, dict) else None) or "General enquiry"
            for key in ("course_name", "internship_name", "business_requirement", "qualification", "program_duration"):
                fields[key] = None
        try:
            # Partial external leads retain the existing essential-contact behavior;
            # supplied custom values and applicable custom requirements are validated.
            validate_custom_values(custom_data, configuration, existing=lead, form=selected_form)
        except ValueError as exc:
            skipped.append({"index": index, "reason": str(exc)})
            continue
        if is_new:
            lead = Lead(tenant_id=resolved_tenant_id)
            db.session.add(lead)
        previous_scoring_signature = lead_scoring_signature(lead) if not is_new else None
        if not preserve_existing:
            apply_lead_fields(lead, fields)
        else:
            for key, value in fields.items():
                setattr(lead, key, value)
        if selected_form and is_new:
            lead.lead_form_key = selected_form["key"]
        apply_custom_values(lead, custom_data)
        try:
            ensure_unique_lead_identity(lead)
        except DuplicateLeadError as exc:
            db.session.expunge(lead) if is_new else db.session.refresh(lead)
            skipped.append({"index": index, "reason": str(exc)})
            continue
        if (lead.marketing_opt_in or lead.whatsapp_opt_in) and not lead.marketing_opt_in_at:
            lead.marketing_opt_in_at = fields.get("external_created_at") or datetime.utcnow()
            lead.marketing_opt_in_source = incoming_source
        if is_new and fields["source_system"] == "google_form" and fields.get("external_created_at"):
            lead.created_at = fields["external_created_at"]
        db.session.flush()
        rescore_if_changed(lead, previous_scoring_signature, force=is_new)
        voice_label = clean(row.get("qualification")).lower() if isinstance(row, dict) else ""
        if incoming_source == "voice_ai" and voice_label in ("hot", "warm", "cold"):
            # Voice AI heard the conversation: its label wins over CRM's re-score.
            lead.tag = voice_label
        if webhook_temperature:
            lead.tag = webhook_temperature
        if is_new:
            send_lead_acknowledgement(lead)
        db.session.add(ActivityLog(
            user_id=None,
            action="integration_lead_received",
            entity_type="lead",
            entity_id=lead.id,
            entity_name=lead.name,
            meta=f"{incoming_source}:{incoming_external_id or lead.phone}",
            tenant_id=lead.tenant_id,
        ))
        if preserve_existing and note_entry:
            db.session.add(ActivityLog(
                user_id=None, action="integration_note_added", entity_type="lead",
                entity_id=lead.id, entity_name=lead.name, meta=note_entry, tenant_id=lead.tenant_id,
            ))
        created += 1 if is_new else 0
        updated += 0 if is_new else 1
        items.append(lead.to_dict())

    return created, updated, skipped, items, unlinked


def _ingest_rows(rows, tenant_for, normalize=None):
    from services.integration_receipt_service import ingest_with_receipts
    return ingest_with_receipts(rows, tenant_for, _ingest_rows_unreceipted, normalize or normalize_payload)


@bp.post("/leads")
def receive_lead():
    error = verify_request()
    if error:
        return jsonify({"message": error}), 401

    data = request.get_json(silent=True) or {}
    rows = data if isinstance(data, list) else [data]
    if not rows:
        return jsonify({"message": "At least one lead is required"}), 400

    created, updated, skipped, items, unlinked, results = _ingest_rows(
        rows,
        lambda fields, row: resolve_crm_tenant(
            fields["source_system"], row.get("tenant_id") if isinstance(row, dict) else None,
        ),
    )

    if unlinked and not items:
        # Non-2xx so the sender keeps the event queued instead of marking it
        # delivered -- nothing was stored, and nothing falls back to legacy.
        db.session.rollback()
        return jsonify({"message": "Source workspace is not connected to a CRM workspace", "skipped": skipped, "results": results}), 409

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "Duplicate external lead id received"}), 409

    from services.integration_receipt_service import result_counts, result_http_status
    return jsonify({"created": created, "updated": updated, "skipped": skipped, "items": items,
                    "results": results, "counts": result_counts(results)}), result_http_status(created, results)


def _trigger_product_sync(product_label, url, api_key, tenant_id, extra=None, raw=False):
    """Calls a source product's own manual-sync endpoint (POST
    /integrations/crm/sync on Voice AI, POST /api/leads/sync-crm on the
    chatbot) using the shared service key, instead of that product
    pushing to CRM on its own -- see the "no automatic push" decision
    behind both of those endpoints. Never raises; every failure mode
    (not configured, unreachable, rejected) becomes a normal JSON
    response so the dashboard button always gets something to show.
    """
    if not (url and api_key and tenant_id):
        return jsonify({"message": f"{product_label} sync is not configured."}), 503
    try:
        response = requests.post(
            url,
            json={"tenant_id": tenant_id, **(extra or {})},
            headers={"X-Sync-Api-Key": api_key, "Content-Type": "application/json"},
            timeout=30,  # Voice AI drains its queue for up to ~8s per click
        )
        if product_label == "Automation" and response.status_code == 409:
            return jsonify({"message":"This channel is syncing a different selection. Wait for it to finish, then try again."}),409
        response.raise_for_status()
    except requests.RequestException as exc:
        current_app.logger.warning("%s sync trigger failed: %s", product_label, exc)
        return jsonify({"message": f"Could not reach {product_label}.", "detail": str(exc)[:300]}), 502
    if raw:
        return response.json()
    return jsonify(response.json()), 200


def outbound_sync_tenant(source_system, fallback=None):
    """The source product's own tenant id to sync THIS CRM tenant's leads
    from. Reads the same tenant_sync_sources mapping resolve_crm_tenant()
    uses for the inbound direction, just in reverse -- this CRM tenant's
    own mapping row. There is deliberately no global fallback because it can
    request another tenant's source records."""
    mapping = TenantSyncSource.query.filter_by(
        crm_tenant_id=current_tenant_id(), source_system=source_system,
    ).first()
    return mapping.source_tenant_id if mapping else None


@bp.post("/sync/voice-ai")
@permission_required("leads", "create")
def sync_voice_ai():
    """"Sync Voice AI Leads" button: trigger Voice AI to deliver its
    pending CRM events now."""
    cfg = current_app.config
    tenant_id = outbound_sync_tenant("voice_ai", cfg["VOICE_AI_SYNC_TENANT_ID"])
    if not tenant_id:
        return jsonify({"message": "Voice AI is not connected. Connect it once from Settings first."}), 409
    data = request.get_json(silent=True) or {}
    extra = {}
    if "tiers" in data:
        tiers = [tier for tier in VOICE_TIERS if tier in set(data.get("tiers") or [])]
        if not tiers:
            return jsonify({"message": "Choose at least one of Hot, Warm, Cold or Unrated."}), 400
        extra["tiers"] = tiers

    def voice_leads():
        return Lead.query.filter_by(tenant_id=current_tenant_id(), source_system="voice_ai").count()

    before = voice_leads()
    result = _trigger_product_sync(
        "Voice AI", cfg["VOICE_AI_SYNC_URL"], cfg["VOICE_AI_SYNC_API_KEY"], tenant_id, extra=extra, raw=True,
    )
    if not isinstance(result, dict):
        return result  # error response, passed through unchanged
    delivered = int(result.get("delivered") or 0)
    created = max(0, voice_leads() - before)
    summary = {
        "delivered": delivered,
        "accepted": int(result.get("accepted", delivered)),
        "skipped": int(result.get("skipped") or 0),
        "rejected": int(result.get("rejected", result.get("skipped") or 0)),
        "gave_up": int(result.get("gave_up") or 0),
        "failed": int(result.get("failed") or 0),
        "remaining": int(result.get("remaining") or 0),
        "created": int(result.get("created", created)),
        # Same caller again -> CRM updates their existing lead (phone match).
        "updated": int(result.get("updated", max(0, delivered - created))),
        "tiers": extra.get("tiers") or [tier for tier in VOICE_TIERS if tier != "not_called"],
    }
    log_activity(current_user().id, "voice_ai_sync", "integration", None, "voice_ai", json.dumps(summary))
    db.session.commit()
    return jsonify(summary), 200


@bp.get("/sync/voice-ai/summary")
@permission_required("leads", "create")
def voice_ai_sync_summary():
    """Leads waiting in Voice AI for this CRM workspace, per Voice AI label --
    feeds the hot/warm/cold/unrated choice shown before syncing."""
    cfg = current_app.config
    tenant_id = outbound_sync_tenant("voice_ai", cfg["VOICE_AI_SYNC_TENANT_ID"])
    if not tenant_id:
        return jsonify({"message": "Voice AI is not connected. Connect it once from Settings first."}), 409
    sync_url = cfg["VOICE_AI_SYNC_URL"] or ""
    url = sync_url.rsplit("/sync", 1)[0] + "/pending-summary" if sync_url.endswith("/sync") else ""
    return _trigger_product_sync("Voice AI", url, cfg["VOICE_AI_SYNC_API_KEY"], tenant_id)


@bp.post("/leads/<int:lead_id>/call")
@permission_required("communication", "send")
def call_lead_via_voice_ai(lead_id):
    """"Call via Voice AI" button on a lead: places a real outbound call
    right now, through Voice AI's telephony pipeline (do-not-call
    suppression, subscription/quota checks, and call-duration limits are all
    enforced on Voice AI's side, same as any other call there)."""
    lead = tenant_get_or_404(Lead, lead_id)
    phone = (lead.phone or "").strip()
    if not phone:
        return jsonify({"message": "This lead has no phone number."}), 400

    cfg = current_app.config
    url, api_key = cfg["VOICE_AI_CALL_URL"], cfg["VOICE_AI_SYNC_API_KEY"]
    tenant_id, campaign_id = outbound_sync_tenant("voice_ai"), cfg["VOICE_AI_CALL_CAMPAIGN_ID"]
    if not (url and api_key and tenant_id and campaign_id):
        return jsonify({"message": "Call via Voice AI is not configured."}), 503

    try:
        response = requests.post(
            url,
            json={
                "tenant_id": int(tenant_id),
                "campaign_id": int(campaign_id),
                "name": lead.name or "Lead",
                "phone": phone,
            },
            headers={"X-Sync-Api-Key": api_key, "Content-Type": "application/json"},
            timeout=15,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        current_app.logger.warning("Voice AI call trigger failed for lead %s: %s", lead_id, exc)
        return jsonify({"message": "Could not reach Voice AI.", "detail": str(exc)[:300]}), 502

    log_activity(current_user().id, "voice_ai_call_triggered", "lead", lead.id, lead.name)
    response_data = response.json()
    external_id = response_data.get("call_id") or response_data.get("id") if isinstance(response_data, dict) else None
    record_usage(
        current_tenant_id(), "voice_ai", "call_started", external_id=external_id,
        metadata={"lead_id": lead.id},
    )
    db.session.commit()
    return jsonify(response_data), 200


# --------------------------------------------------------------------------
# Tely IVR calling
# --------------------------------------------------------------------------

TELY_EVENT_TITLES = {
    "call.started": "Tely call started",
    "call.answered": "Tely call answered",
    "call.completed": "Tely call completed",
    "call.ended": "Tely call ended",
    "call.missed": "Tely call missed",
    "recording.ready": "Tely call recording ready",
    "ai.completed": "Tely call AI summary",
}
TELY_CONTACT_EVENTS = {"call.answered", "call.completed"}
TELY_PHONE_KEYS = ("phone", "customer_phone", "customer_number", "to", "lead_phone")


def _tely_integration(tenant_id):
    return Integration.query.filter_by(tenant_id=tenant_id, type="tely", is_active=True).first()


@bp.post("/leads/<int:lead_id>/tely-call")
@permission_required("communication", "send")
def call_lead_via_tely(lead_id):
    """Start a Tely IVR call from the CRM server: Tely rings the signed-in
    staff member's phone first, then connects the lead. The lead id travels
    as crm_lead_id so Tely's call-result webhook lands on this lead."""
    lead = tenant_get_or_404(Lead, lead_id)
    if not _tely_integration(lead.tenant_id):
        return jsonify({"message": "Tely calling is not enabled for this workspace."}), 403
    phone = (lead.phone or "").strip()
    if not phone:
        return jsonify({"message": "This lead has no phone number."}), 400
    cfg = current_app.config
    url, api_key = cfg.get("TELY_CALLS_URL"), cfg.get("TELY_API_KEY")
    if not (url and api_key):
        return jsonify({"message": "Tely calling is not configured on the server."}), 503

    staff = current_user()
    try:
        response = requests.post(
            url,
            json={"to": phone, "staff_email": staff.email, "crm_lead_id": str(lead.id), "name": lead.name or None},
            headers={"X-API-Key": api_key, "Content-Type": "application/json"},
            timeout=15,
        )
    except requests.RequestException as exc:
        current_app.logger.warning("Tely call trigger failed for lead %s: %s", lead_id, exc)
        return jsonify({"message": "Could not reach Tely."}), 502
    try:
        body = response.json()
    except ValueError:
        body = {}
    if not response.ok:
        message = body.get("message") or body.get("detail") or body.get("error") if isinstance(body, dict) else None
        current_app.logger.warning("Tely refused call for lead %s: HTTP %s", lead_id, response.status_code)
        return jsonify({"message": str(message or f"Tely refused the call (HTTP {response.status_code}).")[:300]}), 502

    log_activity(staff.id, "tely_call_started", "lead", lead.id, lead.name)
    external_id = (body.get("call_id") or body.get("id")) if isinstance(body, dict) else None
    record_usage(current_tenant_id(), "tely", "call_started", external_id=external_id, metadata={"lead_id": lead.id})
    db.session.commit()
    return jsonify({
        "status": "initiated",
        "call_id": external_id,
        "message": "Tely is ringing your phone. Pick up to be connected to the lead.",
    }), 200


@bp.get("/tely")
@admin_required
def tely_status():
    """Admin view of the Tely connection: the webhook address to register in
    Tely Settings -> Webhooks (CRM), and whether the server keys are set."""
    integration = _tely_integration(current_tenant_id())
    if not integration:
        return jsonify({"enabled": False})
    cfg = current_app.config
    base = (cfg.get("CRM_PUBLIC_API_URL") or request.host_url.rstrip("/")).rstrip("/")
    last = ActivityLog.query.filter(
        ActivityLog.tenant_id == integration.tenant_id, ActivityLog.action.like("tely\\_%", escape="\\"),
        ActivityLog.user_id.is_(None),
    ).order_by(ActivityLog.created_at.desc()).first()
    return jsonify({
        "enabled": True,
        "webhook_url": f"{base}/api/integrations/tely/webhook/{integration.id}",
        "api_key_configured": bool(cfg.get("TELY_API_KEY")),
        "webhook_secret_configured": bool(cfg.get("TELY_WEBHOOK_SECRET")),
        "last_event_at": last.created_at.isoformat() if last and last.created_at else None,
    })


def _tely_signature_ok(raw_body, signature, secret):
    if not (secret and signature):
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    got = signature.strip()
    if got.lower().startswith("sha256="):
        got = got[7:]
    return hmac.compare_digest(got.lower(), expected)


def _tely_find_lead(tenant_id, data):
    raw_id = str(data.get("crm_lead_id") or "").strip()
    if raw_id.isdigit():
        lead = Lead.query.filter_by(tenant_id=tenant_id, id=int(raw_id)).first()
        if lead:
            return lead
    for key in TELY_PHONE_KEYS:
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            lead = find_lead_by_identity(tenant_id, phone=value)
            if lead:
                return lead
    return None


def _tely_duration(seconds):
    try:
        seconds = int(float(seconds))
    except (TypeError, ValueError):
        return None
    return f"{seconds // 60}m {seconds % 60:02d}s" if seconds >= 60 else f"{seconds}s"


def _tely_summary_text(event, data):
    parts = [TELY_EVENT_TITLES.get(event, f"Tely {event}")]
    status = data.get("status") or data.get("disposition")
    if status and event not in {"ai.completed", "recording.ready"}:
        parts.append(str(status).replace("_", " "))
    duration = _tely_duration(data.get("duration") or data.get("duration_seconds") or data.get("talk_time"))
    if duration:
        parts.append(duration)
    staff = data.get("agent_name") or data.get("staff_name") or data.get("staff_email")
    if staff:
        parts.append(f"by {staff}")
    if data.get("lead_temperature"):
        parts.append(f"{str(data['lead_temperature']).title()} lead")
    if data.get("overall_score") is not None:
        parts.append(f"score {data['overall_score']}")
    text = " · ".join(str(part) for part in parts)
    if data.get("summary"):
        text += f"\n{str(data['summary']).strip()}"
    if data.get("next_action"):
        text += f"\nNext: {str(data['next_action']).strip()}"
    return text[:4000]


@bp.post("/tely/webhook/<int:integration_id>")
def receive_tely_webhook(integration_id):
    """Public: Tely posts each call event here, signed with HMAC-SHA256 of the
    raw body in X-Tely-Signature. The integration id picks the workspace; the
    signature is the credential. Body: {"event": ..., "data": {crm_lead_id, ...}}."""
    from routes.auth import client_ip

    if _inbound_rate_limited("tely_ip", client_ip(), int(current_app.config.get("INBOUND_WEBHOOK_IP_RATE_LIMIT") or 120)):
        db.session.commit()
        return jsonify({"message": "Too many requests"}), 429
    raw = request.get_data(cache=True) or b""
    secret = current_app.config.get("TELY_WEBHOOK_SECRET") or ""
    if not _tely_signature_ok(raw, request.headers.get("X-Tely-Signature", ""), secret):
        db.session.commit()
        return jsonify({"message": "Invalid signature"}), 401
    integration = db.session.get(Integration, integration_id)
    tenant = db.session.get(Tenant, integration.tenant_id) if integration else None
    if not integration or integration.type != "tely" or not integration.is_active or not tenant or tenant.status != "active":
        db.session.commit()
        return jsonify({"message": "Unknown webhook URL"}), 404

    try:
        payload = json.loads(raw.decode("utf-8") or "{}")
    except (UnicodeDecodeError, ValueError):
        return jsonify({"message": "Body must be JSON"}), 400
    if not isinstance(payload, dict):
        return jsonify({"message": "Body must be a JSON object"}), 400
    event = str(payload.get("event") or payload.get("type") or "").strip()[:60]
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    if not event:
        return jsonify({"message": "Missing event"}), 400

    call_id = str(data.get("call_id") or data.get("id") or "").strip()
    event_id = str(payload.get("event_id") or payload.get("id") or request.headers.get("X-Tely-Event-Id") or "").strip()
    if not event_id:
        event_id = f"{event}:{call_id}" if call_id else hashlib.sha256(raw).hexdigest()
    event_id = event_id[:190]
    if IntegrationReceipt.query.filter_by(crm_tenant_id=tenant.id, source_system="tely", event_id=event_id).first():
        return jsonify({"status": "duplicate"}), 200

    lead = _tely_find_lead(tenant.id, data)
    result = {"status": "recorded" if lead else "unmatched", "lead_id": lead.id if lead else None, "event": event}
    if lead:
        meta = {key: data.get(key) for key in (
            "call_id", "status", "direction", "duration", "staff_email", "agent_name", "recording_url",
            "summary", "overall_score", "lead_temperature", "next_action",
        ) if data.get(key) not in (None, "")}
        meta["event"] = event
        db.session.add(ActivityLog(
            tenant_id=tenant.id, user_id=None, action=f"tely_{event.replace('.', '_')}",
            entity_type="lead", entity_id=lead.id, entity_name=_tely_summary_text(event, data),
            meta=json.dumps(meta, default=str)[:8000],
        ))
        if event in TELY_CONTACT_EVENTS:
            lead.last_contacted = datetime.utcnow()
    db.session.add(IntegrationReceipt(
        crm_tenant_id=tenant.id, source_system="tely", event_id=event_id, result_json=json.dumps(result),
    ))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"status": "duplicate"}), 200
    # Unmatched events are acknowledged (200) so Tely does not retry forever.
    return jsonify(result), 200


@bp.post("/sync/automation")
@bp.post("/sync/chatbot")
@bp.post("/sync/automation/<channel>")
@permission_required("leads", "create")
def sync_chatbot(channel=None):
    if channel is not None and channel not in AUTOMATION_CHANNELS:
        return jsonify({"message": "Unknown Automation sync channel."}), 400
    cfg = current_app.config
    tenant_id = outbound_sync_tenant("chatbot")
    if not tenant_id:
        return jsonify({"message": "Automation is not connected. Connect it once from Settings first."}), 409
    extra = {"background": True}
    payload = request.get_json(silent=True)
    if payload is not None and not isinstance(payload, dict):
        return jsonify({"message":"Invalid sync selection."}),400
    if payload is not None and "tiers" in payload:
        tiers = payload["tiers"]
        if not isinstance(tiers,list) or not tiers or any(not isinstance(t,str) or t not in AUTOMATION_TIERS for t in tiers):
            return jsonify({"message":"Choose at least one valid lead group."}),400
        extra["tiers"] = [t for t in AUTOMATION_TIERS if t in tiers]
    if channel is not None:
        extra["channel"] = channel
    result = _trigger_product_sync("Automation", cfg["CHATBOT_SYNC_URL"], cfg["CHATBOT_SYNC_API_KEY"], tenant_id, extra=extra, raw=True)
    if not isinstance(result, dict):
        return result
    log_activity(current_user().id, "automation_sync", "integration", None, "chatbot", json.dumps(result))
    db.session.commit()
    return jsonify(result), 200


# ---------------------------------------------------------------------------
# One-time manual workspace linking (Settings -> Connected products).
#
# A CRM admin generates a short-lived connect code; the source product's admin
# pastes it into that product's own Settings page, and the source product's
# backend redeems it here, server-to-server, signed with the same integration
# key + HMAC as lead delivery. The resulting tenant_sync_sources row is the
# only thing that lets that workspace's leads into this CRM tenant.
# ---------------------------------------------------------------------------

def _hash_connect_code(code):
    normalized = re.sub(r"[^A-Z0-9]", "", clean(code).upper())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _new_connect_code():
    raw = "".join(secrets.choice(CONNECT_CODE_ALPHABET) for _ in range(12))
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def _connection_dict(mapping):
    return {
        "id": mapping.id,
        "source_system": mapping.source_system,
        "source_tenant_id": mapping.source_tenant_id,
        "source_tenant_name": mapping.source_tenant_name,
        "connected_at": mapping.created_at.isoformat() if mapping.created_at else None,
    }


@bp.get("/connections")
@login_required
def list_connections():
    mappings = TenantSyncSource.query.filter(
        TenantSyncSource.crm_tenant_id == current_tenant_id(),
        TenantSyncSource.source_system.in_(CONNECTABLE_SOURCES.values()),
    ).order_by(TenantSyncSource.created_at.asc()).all()
    items = [_connection_dict(mapping) for mapping in mappings]
    last = ActivityLog.query.filter_by(tenant_id=current_tenant_id(), action="voice_ai_sync").order_by(ActivityLog.id.desc()).first()
    for item in items:
        source_last = last if item["source_system"] == "voice_ai" else ActivityLog.query.filter_by(tenant_id=current_tenant_id(), action="automation_sync").order_by(ActivityLog.id.desc()).first()
        if source_last:
            try:
                details = json.loads(source_last.meta or "{}")
            except ValueError:
                details = {}
            item["last_sync"] = {"at": source_last.created_at.isoformat() if source_last.created_at else None, **details}
    return jsonify({"items": items})


@bp.post("/connections/<product>/code")
@admin_required
def create_connect_code(product):
    source_system = CONNECTABLE_SOURCES.get(product)
    if not source_system:
        return jsonify({"message": "Unknown product"}), 404
    if source_system == "voice_ai":
        try:
            plan_service.check(db.session.get(Tenant, current_tenant_id()), "feature", "voice_webhooks")
        except plan_service.PlanLimitError as exc:
            return jsonify({"message": str(exc), "code": exc.code}), 402
    if TenantSyncSource.query.filter_by(crm_tenant_id=current_tenant_id(), source_system=source_system).first():
        return jsonify({"message": "A workspace is already connected. Disconnect it first."}), 409
    now = datetime.utcnow()
    # Only one live code per tenant and product: generating a new one retires the old.
    IntegrationConnectCode.query.filter_by(
        crm_tenant_id=current_tenant_id(), source_system=source_system, used_at=None,
    ).update({"used_at": now})
    code = _new_connect_code()
    expires_at = now + CONNECT_CODE_TTL
    db.session.add(IntegrationConnectCode(
        crm_tenant_id=current_tenant_id(),
        source_system=source_system,
        code_hash=_hash_connect_code(code),
        created_by=current_user().id,
        expires_at=expires_at,
    ))
    log_activity(current_user().id, "integration_connect_code_created", "integration", None, source_system)
    db.session.commit()
    return jsonify({"code": code, "expires_at": expires_at.isoformat() + "Z"}), 201


@bp.delete("/connections/<int:connection_id>")
@admin_required
def delete_connection(connection_id):
    mapping = TenantSyncSource.query.filter_by(id=connection_id, crm_tenant_id=current_tenant_id()).first()
    if not mapping or mapping.source_system not in CONNECTABLE_SOURCES.values():
        return jsonify({"message": "Connection not found"}), 404
    label = f"{mapping.source_system}:{mapping.source_tenant_name or mapping.source_tenant_id}"
    db.session.delete(mapping)
    log_activity(current_user().id, "integration_disconnected", "integration", None, label)
    db.session.commit()
    return jsonify({"message": "Disconnected"})


def _signed_source_request():
    """Body of a server-to-server call from a source product, or an error response."""
    error = verify_request()
    if error:
        return None, (jsonify({"message": error}), 401)
    data = request.get_json(silent=True) or {}
    source_system = clean(data.get("source_system"))
    source_tenant_id = clean(data.get("source_tenant_id"))
    if source_system not in CONNECTABLE_SOURCES.values() or not source_tenant_id:
        return None, (jsonify({"message": "source_system and source_tenant_id are required"}), 422)
    return data, None


@bp.post("/connect/redeem")
def redeem_connect_code():
    data, error = _signed_source_request()
    if error:
        return error
    source_system = clean(data["source_system"])
    source_tenant_id = clean(data["source_tenant_id"])
    now = datetime.utcnow()
    record = IntegrationConnectCode.query.filter_by(
        code_hash=_hash_connect_code(data.get("code")), source_system=source_system,
    ).with_for_update().first()
    if not record or record.used_at or record.expires_at < now:
        return jsonify({"message": "This connect code is invalid or has expired. Generate a new one in CRM Settings."}), 400

    existing = TenantSyncSource.query.filter_by(source_system=source_system, source_tenant_id=source_tenant_id).first()
    if existing and existing.crm_tenant_id != record.crm_tenant_id:
        return jsonify({"message": "This workspace is already connected to another CRM workspace. Disconnect it there first."}), 409
    other = TenantSyncSource.query.filter_by(crm_tenant_id=record.crm_tenant_id, source_system=source_system).first()
    if other and other.source_tenant_id != source_tenant_id:
        return jsonify({"message": "That CRM workspace is already connected to a different workspace."}), 409

    tenant = db.session.get(Tenant, record.crm_tenant_id)
    if tenant is None or not plan_service.available(tenant, "sources"):
        return jsonify({"message": "This CRM workspace plan cannot connect lead sources."}), 402
    if source_system == "voice_ai":
        try:
            plan_service.check(tenant, "feature", "voice_webhooks")
        except plan_service.PlanLimitError as exc:
            return jsonify({"message": str(exc), "code": exc.code}), 402
    if not existing:
        try:
            plan_service.check(tenant, "limit", "sources")
        except plan_service.PlanLimitError as exc:
            return jsonify({"message": str(exc), "code": exc.code}), 402

    mapping = existing or TenantSyncSource(
        crm_tenant_id=record.crm_tenant_id, source_system=source_system, source_tenant_id=source_tenant_id,
    )
    mapping.source_tenant_name = clean(data.get("source_tenant_name"))[:190] or None
    db.session.add(mapping)
    record.used_at = now
    db.session.add(ActivityLog(
        user_id=None, action="integration_connected", entity_type="integration",
        entity_name=f"{source_system}:{mapping.source_tenant_name or source_tenant_id}",
        tenant_id=record.crm_tenant_id,
    ))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "This workspace is already connected."}), 409
    return jsonify({"connected": True, "crm_workspace_name": tenant.name if tenant else None})


@bp.post("/connect/status")
def connection_status():
    data, error = _signed_source_request()
    if error:
        return error
    mapping = TenantSyncSource.query.filter_by(
        source_system=clean(data["source_system"]), source_tenant_id=clean(data["source_tenant_id"]),
    ).first()
    if not mapping:
        return jsonify({"connected": False})
    tenant = db.session.get(Tenant, mapping.crm_tenant_id)
    return jsonify({
        "connected": True,
        "crm_workspace_name": tenant.name if tenant else None,
        "connected_at": mapping.created_at.isoformat() if mapping.created_at else None,
    })


@bp.post("/connect/unlink")
def unlink_source():
    data, error = _signed_source_request()
    if error:
        return error
    mapping = TenantSyncSource.query.filter_by(
        source_system=clean(data["source_system"]), source_tenant_id=clean(data["source_tenant_id"]),
    ).first()
    if mapping:
        db.session.add(ActivityLog(
            user_id=None, action="integration_disconnected", entity_type="integration",
            entity_name=f"{mapping.source_system}:{mapping.source_tenant_name or mapping.source_tenant_id}",
            tenant_id=mapping.crm_tenant_id,
        ))
        db.session.delete(mapping)
        db.session.commit()
    return jsonify({"connected": False})


# ---------------------------------------------------------------------------
# Incoming lead webhook: any outside tool -> this CRM workspace.
# ---------------------------------------------------------------------------

INBOUND_MAX_ROWS = 100


def _hash_token(token):
    return hashlib.sha256(clean(token).encode("utf-8")).hexdigest()


def _inbound_url(token):
    base = (current_app.config.get("CRM_PUBLIC_API_URL") or request.host_url.rstrip("/")).rstrip("/")
    return f"{base}/api/integrations/inbound/{token}"


def _inbound_rate_limited(scope, value, limit):
    """Fixed one-minute window on the shared auth_rate_limits table."""
    from routes.auth import increment_rate_bucket

    now_epoch = time.time()
    window_id = int(now_epoch // 60)
    now = datetime.fromtimestamp(now_epoch, timezone.utc).replace(tzinfo=None)
    expires_at = datetime.fromtimestamp((window_id + 1) * 60, timezone.utc).replace(tzinfo=None)
    row = increment_rate_bucket(scope, value, window_id, expires_at, now)
    return row.attempts > limit


def _inbound_status(hook):
    if not hook:
        return {"configured": False}
    return {
        "configured": True,
        "token_hint": hook.token_hint,
        "created_at": hook.created_at.isoformat() if hook.created_at else None,
        "last_used_at": hook.last_used_at.isoformat() if hook.last_used_at else None,
        "use_count": hook.use_count or 0,
    }


@bp.get("/inbound-webhook")
@admin_required
def inbound_webhook_status():
    return jsonify(_inbound_status(InboundWebhook.query.filter_by(crm_tenant_id=current_tenant_id()).first()))


@bp.post("/inbound-webhook")
@admin_required
def generate_inbound_webhook():
    """Create or regenerate this workspace's URL. The previous URL stops working."""
    tenant = db.session.get(Tenant, current_tenant_id())
    existing_hook = InboundWebhook.query.filter_by(crm_tenant_id=current_tenant_id()).first()
    if not existing_hook:
        try:
            plan_service.check(tenant, "limit", "sources")
        except plan_service.PlanLimitError as exc:
            return jsonify({"message": str(exc), "code": exc.code}), 402
    token = secrets.token_urlsafe(32)
    hook = existing_hook
    if not hook:
        hook = InboundWebhook(crm_tenant_id=current_tenant_id())
        db.session.add(hook)
    hook.token_hash = _hash_token(token)
    hook.token_hint = token[-4:]
    hook.created_by = current_user().id
    hook.created_at = datetime.utcnow()
    hook.last_used_at = None
    hook.use_count = 0
    log_activity(current_user().id, "inbound_webhook_generated", "integration", None, "webhook")
    db.session.commit()
    return jsonify({**_inbound_status(hook), "url": _inbound_url(token)}), 201


@bp.delete("/inbound-webhook")
@admin_required
def disable_inbound_webhook():
    hook = InboundWebhook.query.filter_by(crm_tenant_id=current_tenant_id()).first()
    if hook:
        db.session.delete(hook)
        log_activity(current_user().id, "inbound_webhook_disabled", "integration", None, "webhook")
        db.session.commit()
    return jsonify({"configured": False})


@bp.post("/inbound/<token>")
def receive_inbound_webhook(token):
    """Public: the token in the URL is the credential and picks the workspace.
    Body: one lead object, a list of them, or {"leads": [...]}. Leads arrive
    unassigned with source_system "webhook" and are matched by phone/email."""
    from routes.auth import client_ip

    address = client_ip()
    if _inbound_rate_limited("inbound_ip", address, int(current_app.config.get("INBOUND_WEBHOOK_IP_RATE_LIMIT") or 120)):
        db.session.commit()
        return jsonify({"message": "Too many requests"}), 429
    hook = InboundWebhook.query.filter_by(token_hash=_hash_token(token)).first()
    tenant = db.session.get(Tenant, hook.crm_tenant_id) if hook else None
    if not hook or not tenant or tenant.status != "active":
        # Repeated misses from one address are throttled harder (URL guessing).
        limited = _inbound_rate_limited("inbound_miss", address, 20)
        db.session.commit()
        if limited:
            return jsonify({"message": "Too many requests"}), 429
        return jsonify({"message": "Unknown webhook URL"}), 404
    if not plan_service.available(tenant, "sources"):
        db.session.commit()
        return jsonify({"message": "This workspace plan is inactive."}), 402
    if _inbound_rate_limited("inbound_hook", str(hook.id), int(current_app.config.get("INBOUND_WEBHOOK_RATE_LIMIT") or 60)):
        db.session.commit()
        return jsonify({"message": "Too many requests"}), 429

    data = request.get_json(silent=True)
    if isinstance(data, dict) and isinstance(data.get("leads"), list):
        data = data["leads"]
    rows = data if isinstance(data, list) else [data] if isinstance(data, dict) else []
    # Envelope senders (e.g. DigiDARA Voice AI's lead webhook) nest the lead
    # under "lead"; use it, and map Voice AI's "interest" to the service.
    rows = [
        {**row["lead"], "service": row["lead"].get("service") or row["lead"].get("interest"),
         "_event_id": row.get("event_id"), "_receipt_source": "voice_ai" if row["lead"].get("source") == "voice_ai" else "webhook"}
        if isinstance(row, dict) and isinstance(row.get("lead"), dict) else row
        for row in rows
    ]
    if len(rows) == 1 and isinstance(rows[0], dict) and not (rows[0].get("event_id") or rows[0].get("_event_id")):
        rows[0] = {**rows[0], "_event_id": request.headers.get("Idempotency-Key")}
    rows = [row for row in rows if isinstance(row, dict)]
    if not rows:
        db.session.commit()
        return jsonify({"message": "Send a JSON object (or a list) with at least a phone number"}), 400
    if len(rows) > INBOUND_MAX_ROWS:
        db.session.commit()
        return jsonify({"message": f"At most {INBOUND_MAX_ROWS} leads per request"}), 413

    created, updated, skipped, items, _unlinked, results = _ingest_rows(
        rows,
        lambda fields, row: hook.crm_tenant_id,
        normalize=lambda row: normalize_payload(row, inbound_webhook=True),
    )
    hook.last_used_at = datetime.utcnow()
    hook.use_count = (hook.use_count or 0) + 1
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "Duplicate lead received"}), 409
    from services.integration_receipt_service import result_counts, result_http_status
    return jsonify({
        "created": created, "updated": updated, "skipped": skipped,
        "lead_ids": [item["id"] for item in items], "results": results, "counts": result_counts(results),
    }), result_http_status(created, results)


@bp.get("/sync/automation/jobs/<job_id>")
@bp.get("/sync/automation/<channel>/jobs/<job_id>")
@permission_required("leads", "create")
def automation_sync_status(job_id, channel=None):
    if channel is not None and channel not in AUTOMATION_CHANNELS:
        return jsonify({"message":"Unknown Automation sync channel."}),400
    cfg = current_app.config
    tenant_id = outbound_sync_tenant("chatbot")
    if not tenant_id:
        return jsonify({"message":"Automation is not connected."}),409
    import uuid
    try:
        uuid.UUID(job_id)
    except ValueError:
        return jsonify({"message":"Invalid sync job."}),400
    url = cfg["CHATBOT_SYNC_URL"].rstrip("/") + "/jobs/" + job_id
    try:
        response = requests.get(url,params={"tenant_id":tenant_id},
            headers={"X-Sync-Api-Key":cfg["CHATBOT_SYNC_API_KEY"]},timeout=15)
        response.raise_for_status()
        result = response.json()
        if channel is not None and result.get("channel") != channel:
            return jsonify({"message":"Sync job not found for this channel."}),404
        return jsonify(result),200
    except (requests.RequestException, ValueError):
        return jsonify({"message":"Could not check Automation sync progress."}),502


@bp.get("/sync/automation/<channel>/summary")
@permission_required("leads", "create")
def automation_sync_summary(channel):
    if channel not in AUTOMATION_CHANNELS:
        return jsonify({"message":"Unknown Automation sync channel."}),400
    cfg = current_app.config
    tenant_id = outbound_sync_tenant("chatbot")
    if not tenant_id:
        return jsonify({"message":"Automation is not connected."}),409
    if not cfg.get("CHATBOT_SYNC_URL") or not cfg.get("CHATBOT_SYNC_API_KEY"):
        return jsonify({"message":"Automation sync is not configured."}),503
    try:
        response = requests.get(cfg["CHATBOT_SYNC_URL"].rstrip("/") + "/summary",
            params={"tenant_id":tenant_id,"channel":channel},
            headers={"X-Sync-Api-Key":cfg["CHATBOT_SYNC_API_KEY"]},timeout=15)
        response.raise_for_status()
        return jsonify(response.json()),200
    except (requests.RequestException,ValueError):
        return jsonify({"message":"Could not check waiting Automation leads."}),502
