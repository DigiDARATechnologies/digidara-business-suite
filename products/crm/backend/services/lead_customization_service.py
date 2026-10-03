import json
import re
from copy import deepcopy

from models import CompanySettings


MANDATORY_KEYS = {"name", "phone", "email", "source", "status", "city", "notes", "lead_type"}
PROTECTED_STATUS_KEYS = ("new", "contacted", "qualified", "won", "lost", "closed", "not_interested")
FORM_KINDS = {"course", "internship", "business", "generic"}

FIELD_DEFINITIONS = [
    ("name", "Name", "text"), ("phone", "Phone Number", "tel"), ("email", "Email ID", "email"),
    ("source", "Source", "source"), ("status", "Status", "status"), ("city", "City", "text"),
    ("notes", "Notes", "textarea"), ("lead_type", "Lead Type", "readonly"),
    ("company", "Company / Organization", "text"), ("industry", "Industry", "text"),
    ("contact_role", "Contact Person's Role", "text"), ("service", "Product / Service Interested In", "text"),
    ("specific_requirement", "Specific Requirement", "textarea"), ("quantity_seats", "Quantity / Seats Needed", "number"),
    ("budget_range", "Budget Range", "text"), ("deal_value", "Estimated Deal Value", "number"),
    ("tag", "Priority", "priority"), ("assigned_to", "Assigned Staff", "assignee"),
    ("preferred_contact_method", "Preferred Contact Method", "select"), ("preferred_contact_time", "Preferred Contact Time", "time"),
    ("next_follow_up_date", "Next Follow-up Date", "date"), ("expected_close_date", "Expected Closing Date", "date"),
    ("campaign_referral_detail", "Campaign / Referral Detail", "text"),
    ("qualification", "Qualification", "text"), ("program_duration", "Internship Duration", "select"),
    ("course_name", "Course Name", "select"), ("internship_name", "Internship Name", "select"),
    ("business_name", "Client / Company Name", "text"), ("business_requirement", "Services", "select"),
    ("destination", "Destination", "text"), ("travel_date", "Preferred Start Date", "date"),
    ("lead_category", "Category", "text"), ("created_at", "Date and Time", "datetime"),
]
FIELD_MAP = {key: {"key": key, "label": label, "type": field_type} for key, label, field_type in FIELD_DEFINITIONS}
CUSTOM_FIELD_KEYS = {
    "industry", "contact_role", "specific_requirement", "quantity_seats", "budget_range",
    "preferred_contact_method", "preferred_contact_time", "next_follow_up_date", "campaign_referral_detail",
}


def _lines(value, fallback):
    values = [item.strip() for item in str(value or "").splitlines() if item.strip()]
    return values or list(fallback)


def _field(key, required=False, placeholder="", options=None):
    definition = FIELD_MAP[key]
    return {
        "key": key, "label": definition["label"], "type": definition["type"], "visible": True,
        "required": key in MANDATORY_KEYS or required, "placeholder": placeholder, "options": list(options or []),
    }


def _mandatory_fields():
    return [_field(key) for key in ("name", "phone", "email", "source", "status", "city", "notes", "lead_type")]


def default_config(settings=None):
    courses = _lines(getattr(settings, "course_name_options", None), ["GenAI Course", "Python Full Stack", "AI Training"])
    internships = _lines(getattr(settings, "internship_name_options", None), ["AI Internship", "ML / Data Science", "Web Development Internship"])
    services = _lines(getattr(settings, "business_service_options", None), ["AI Product Development", "Digital Marketing", "AI Consulting", "Website Development", "Software Development"])
    forms = [
        {"key": "course_enquiry", "name": "Course Enquiry", "description": "Course and training enquiries", "enabled": True, "kind": "course", "is_default": True,
         "fields": _mandatory_fields() + [_field("assigned_to", True), _field("qualification", True), _field("course_name", True, "Select course", courses), _field("travel_date")]},
        {"key": "internship_enquiry", "name": "Internship Enquiry", "description": "Internship and practical training enquiries", "enabled": True, "kind": "internship", "is_default": True,
         "fields": _mandatory_fields() + [_field("assigned_to", True), _field("qualification", True), _field("program_duration", False, "Select duration", ["2 weeks", "4 weeks"]), _field("internship_name", True, "Select internship", internships), _field("travel_date")]},
        {"key": "project_enquiry", "name": "Project Enquiry", "description": "Business and client project enquiries", "enabled": True, "kind": "business", "is_default": True,
         "fields": _mandatory_fields() + [_field("assigned_to", True), _field("business_name", True), _field("business_requirement", True, "Select service", services), _field("destination"), _field("travel_date")]},
    ]
    columns = [{"key": key, "label": FIELD_MAP[key]["label"], "visible": key in {"name", "lead_category", "service", "source", "assigned_to", "created_at", "tag", "status"}} for key in FIELD_MAP]
    return {
        "version": 2, "forms": forms, "form_fields": deepcopy(forms[0]["fields"]), "table_columns": columns,
        "sources": [{"key": "website", "label": "Website", "active": True}, {"key": "chatbot", "label": "Chatbot", "active": True}, {"key": "whatsapp", "label": "WhatsApp", "active": True}, {"key": "email", "label": "Email", "active": True}, {"key": "inperson", "label": "In Person", "active": True}],
        "statuses": [{"key": "new", "label": "New"}, {"key": "contacted", "label": "Contacted"}, {"key": "qualified", "label": "Qualified"}, {"key": "won", "label": "Won"}, {"key": "lost", "label": "Lost"}, {"key": "closed", "label": "Closed"}, {"key": "not_interested", "label": "Not Interested"}],
    }


def config_for_tenant(tenant_id):
    settings = CompanySettings.query.filter_by(tenant_id=tenant_id).first()
    defaults = default_config(settings)
    if not settings or not settings.lead_customization_json:
        return defaults
    try:
        return validate_config(json.loads(settings.lead_customization_json), defaults=defaults)
    except (TypeError, ValueError, json.JSONDecodeError):
        return defaults


def customization_enabled(tenant_id):
    settings = CompanySettings.query.filter_by(tenant_id=tenant_id).first()
    return bool(settings and settings.lead_customization_json)


def _clean_label(value, fallback, maximum=80):
    label = str(value or "").strip()
    return label if label and len(label) <= maximum else fallback


def _slug(value, fallback="form"):
    key = re.sub(r"[^a-z0-9_]+", "_", str(value or "").strip().lower()).strip("_")[:40]
    return key or fallback


def _clean_options(value):
    if not isinstance(value, list):
        return []
    result, seen = [], set()
    for raw in value[:100]:
        item = str(raw or "").strip()[:190]
        if item and item.casefold() not in seen:
            seen.add(item.casefold())
            result.append(item)
    return result


def _validate_fields(incoming, defaults=None):
    incoming = incoming if isinstance(incoming, list) else (defaults or [])
    rows, seen = [], set()
    for item in incoming:
        key = str(item.get("key") or "") if isinstance(item, dict) else ""
        if key not in FIELD_MAP or key in seen or key in {"lead_category", "created_at"}:
            continue
        seen.add(key)
        definition = FIELD_MAP[key]
        mandatory = key in MANDATORY_KEYS
        rows.append({"key": key, "label": _clean_label(item.get("label"), definition["label"]), "type": definition["type"],
                     "visible": True if mandatory else bool(item.get("visible", True)), "required": True if mandatory else bool(item.get("required", False)),
                     "placeholder": str(item.get("placeholder") or "").strip()[:120], "options": _clean_options(item.get("options"))})
    fallback_by_key = {item["key"]: item for item in (defaults or [])}
    for key in MANDATORY_KEYS:
        if key not in seen:
            rows.append(deepcopy(fallback_by_key.get(key) or _field(key)))
    return rows


def _upgrade_v1_forms(payload, defaults):
    legacy_fields = payload.get("form_fields")
    if not isinstance(legacy_fields, list):
        return defaults["forms"]
    forms = deepcopy(defaults["forms"])
    legacy_by_key = {item.get("key"): item for item in legacy_fields if isinstance(item, dict)}
    for form in forms:
        existing = {item["key"]: item for item in form["fields"]}
        ordered = []
        for row in legacy_fields:
            key = row.get("key") if isinstance(row, dict) else None
            if key in existing:
                current = existing.pop(key)
                current.update({name: row[name] for name in ("label", "visible", "required") if name in row})
                ordered.append(current)
        for field in form["fields"]:
            if field["key"] in existing:
                source = legacy_by_key.get(field["key"], {})
                field.update({name: source[name] for name in ("label", "visible", "required") if name in source})
                ordered.append(field)
        form["fields"] = ordered
    return forms


def validate_config(payload, defaults=None):
    if not isinstance(payload, dict):
        raise ValueError("Lead customization must be an object")
    defaults = defaults or default_config()
    clean = {"version": 2}
    incoming_forms = payload.get("forms")
    if not isinstance(incoming_forms, list):
        incoming_forms = _upgrade_v1_forms(payload, defaults)
    forms, form_keys = [], set()
    default_by_key = {item["key"]: item for item in defaults["forms"]}
    for position, item in enumerate(incoming_forms[:30]):
        if not isinstance(item, dict):
            continue
        key = _slug(item.get("key") or item.get("name"), f"form_{position + 1}")
        if key in form_keys:
            continue
        form_keys.add(key)
        base = default_by_key.get(key, {})
        kind = str(item.get("kind") or base.get("kind") or "generic")
        if kind not in FORM_KINDS or (not base and kind != "generic"):
            kind = "generic"
        forms.append({"key": key, "name": _clean_label(item.get("name"), base.get("name") or key.replace("_", " ").title(), 120),
                      "description": str(item.get("description") or base.get("description") or "").strip()[:240], "enabled": bool(item.get("enabled", True)),
                      "kind": kind, "is_default": bool(base.get("is_default", False)), "fields": _validate_fields(item.get("fields"), base.get("fields"))})
    if not forms:
        raise ValueError("Keep at least one lead form")
    if not any(form["enabled"] for form in forms):
        raise ValueError("Keep at least one lead form enabled")
    clean["forms"] = forms
    clean["form_fields"] = deepcopy(forms[0]["fields"])

    incoming_columns = payload.get("table_columns")
    incoming_columns = incoming_columns if isinstance(incoming_columns, list) else defaults["table_columns"]
    columns, seen = [], set()
    for item in incoming_columns:
        key = str(item.get("key") or "") if isinstance(item, dict) else ""
        if key not in FIELD_MAP or key in seen:
            continue
        seen.add(key)
        columns.append({"key": key, "label": _clean_label(item.get("label"), FIELD_MAP[key]["label"]), "visible": True if key == "name" else bool(item.get("visible", True))})
    for item in defaults["table_columns"]:
        if item["key"] not in seen:
            columns.append(deepcopy(item))
    clean["table_columns"] = columns

    sources, source_keys = [], set()
    for item in payload.get("sources", defaults["sources"]):
        if not isinstance(item, dict):
            continue
        key = _slug(item.get("key"), "")[:30]
        if not key or key in source_keys:
            continue
        source_keys.add(key)
        sources.append({"key": key, "label": _clean_label(item.get("label"), key.replace("_", " ").title()), "active": bool(item.get("active", True))})
    if not sources or not any(item["active"] for item in sources):
        raise ValueError("Keep at least one active Source choice")
    clean["sources"] = sources

    incoming_statuses = payload.get("statuses", defaults["statuses"])
    by_key = {str(item.get("key")): item for item in incoming_statuses if isinstance(item, dict)}
    order = [str(item.get("key")) for item in incoming_statuses if isinstance(item, dict)]
    clean["statuses"] = []
    for key in order + [key for key in PROTECTED_STATUS_KEYS if key not in order]:
        if key not in PROTECTED_STATUS_KEYS or any(row["key"] == key for row in clean["statuses"]):
            continue
        fallback = next(item["label"] for item in defaults["statuses"] if item["key"] == key)
        clean["statuses"].append({"key": key, "label": _clean_label(by_key.get(key, {}).get("label"), fallback)})
    return clean


def form_for_key(config, key=None, lead_category=None, include_disabled=False):
    legacy = {"course": "course_enquiry", "internship": "internship_enquiry", "business": "project_enquiry", "project": "project_enquiry"}
    requested = str(key or legacy.get(lead_category) or "").strip()
    form = next((item for item in config.get("forms", []) if item["key"] == requested), None)
    if not form and lead_category:
        form = next((item for item in config.get("forms", []) if item.get("kind") == lead_category), None)
    if not form:
        form = next((item for item in config.get("forms", []) if item.get("enabled")), None)
    return form if form and (include_disabled or form.get("enabled")) else None


def custom_values(lead):
    try:
        value = json.loads(lead.custom_fields_json or "{}")
        return value if isinstance(value, dict) else {}
    except (TypeError, json.JSONDecodeError):
        return {}


def apply_custom_values(lead, data):
    values = custom_values(lead)
    for key in CUSTOM_FIELD_KEYS:
        if key in data:
            value = data[key]
            values[key] = value.strip() if isinstance(value, str) else value
    lead.custom_fields_json = json.dumps(values, separators=(",", ":"), ensure_ascii=False)


def validate_manual_lead(data, config, existing=None):
    key = data.get("lead_form_key") or (existing.lead_form_key if existing else None)
    category = data.get("lead_category") or (existing.lead_category if existing else None)
    form = form_for_key(config, key, category, include_disabled=existing is not None)
    if not form:
        raise ValueError("Choose an enabled Lead Form")
    required = {row["key"] for row in form["fields"] if row.get("required") and row.get("visible")}
    custom = custom_values(existing) if existing else {}
    missing, labels = [], {row["key"]: row["label"] for row in form["fields"]}
    for field_key in required - {"lead_type"}:
        # Historical and externally-ingested leads may legitimately predate a
        # field. Do not block an unrelated edit or invent missing customer data.
        if existing is not None and field_key not in data:
            continue
        value = data.get(field_key, custom.get(field_key))
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(labels.get(field_key, field_key))
    if missing:
        raise ValueError(f"Required lead fields: {', '.join(missing)}")
    active_sources = {item["key"] for item in config["sources"] if item["active"]}
    requested_source = data.get("source")
    if requested_source and requested_source not in active_sources and (not existing or requested_source != existing.source):
        raise ValueError("Choose an active Source")
    requested_status = data.get("status")
    if requested_status and requested_status not in PROTECTED_STATUS_KEYS:
        raise ValueError("Choose a valid Status")
    return form


def display_name(config, section, key, fallback=None):
    row = next((item for item in config.get(section, []) if item.get("key") == key), None)
    return row.get("label") if row else (fallback or key.replace("_", " ").title())
