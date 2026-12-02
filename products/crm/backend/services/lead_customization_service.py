import json
import re
import math
from datetime import date, datetime
from copy import deepcopy

from models import CompanySettings


MANDATORY_KEYS = {"name", "phone", "email", "source", "status", "city", "notes", "lead_type"}
NEW_FORM_MANDATORY_KEYS = {"name", "phone", "email", "source", "status", "city", "notes"}
REQUIRED_STATUS_KEYS = ("new", "won")
# Every pipeline stage has a type. Reports, the open-leads filter, AI
# follow-ups and the "Why Lost" question read these types instead of fixed
# stage keys, so a tenant can rename, add or repurpose stages safely.
STAGE_TYPES = ("open", "won", "lost", "closed")
DEFAULT_STAGE_TYPES = {
    "new": "open", "contacted": "open", "qualified": "open", "won": "won",
    "lost": "lost", "closed": "closed", "not_interested": "closed", "converted": "closed",
}


def default_stage_type(key):
    return DEFAULT_STAGE_TYPES.get(key, "open")


def clean_stage_type(key, value, label=None):
    """New is always open and Won always won; others take the saved type.

    A built-in Lost stage that a tenant renamed (e.g. to "Interested") before
    stage types existed is no longer a loss stage, so it defaults to open.
    """
    if key == "won":
        return "won"
    if key == "new":
        return "open"
    value = str(value or "").strip().lower()
    if value in ("open", "lost", "closed"):
        return value
    if key == "lost" and label and str(label).strip().lower() != "lost":
        return "open"
    return default_stage_type(key)


def with_stage_types(statuses):
    return [{**item, "type": clean_stage_type(item.get("key"), item.get("type"), item.get("label"))} for item in statuses]


def stage_type_map(config):
    """Type for every stage key, including legacy keys a tenant later removed."""
    types = dict(DEFAULT_STAGE_TYPES)
    for item in (config or {}).get("statuses", []):
        types[item.get("key")] = clean_stage_type(item.get("key"), item.get("type"), item.get("label"))
    return types


def status_keys_by_type(tenant_id, *kinds):
    """Stage keys of the given type(s) for a tenant, cached per request."""
    try:
        from flask import g, has_request_context
    except ImportError:  # pragma: no cover
        has_request_context = lambda: False
    cache = None
    if has_request_context():
        cache = g.setdefault("_stage_type_maps", {})
    types = cache.get(tenant_id) if cache is not None else None
    if types is None:
        types = stage_type_map(config_for_tenant(tenant_id))
        if cache is not None:
            cache[tenant_id] = types
    return sorted(key for key, kind in types.items() if kind in kinds)


def is_lost_status(tenant_id, status):
    """True only for a stage the tenant still has and has typed "lost".

    Leads left on a stage the tenant deleted are never asked "Why Lost".
    """
    if not status:
        return False
    configured = {item.get("key") for item in config_for_tenant(tenant_id).get("statuses", [])}
    return status in configured and status in status_keys_by_type(tenant_id, "lost")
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
CUSTOM_TYPES = {"text", "textarea", "number", "currency", "date", "datetime", "select", "multiselect", "checkbox"}
ESSENTIAL_KEYS = {"name", "phone", "email", "source", "status", "assigned_to", "next_follow_up_date"}


def fresh_config():
    """Explicit opt-in for new signups; legacy defaults stay unchanged."""
    config = default_config()
    fields = [_field(key) for key in ("name", "phone", "email", "source", "status", "assigned_to", "next_follow_up_date")]
    for field in fields:
        field["required"] = field["key"] in {"name", "phone"}
    config.update(version=3, business_neutral=True, setup_complete=False,
                  forms=[{"key": "lead", "name": "Lead", "description": "Contact and sales information", "enabled": True, "kind": "generic", "is_default": True, "fields": fields}],
                  form_fields=deepcopy(fields), entities={"customers": {"fields": []}, "tasks": {"fields": []}})
    config["table_columns"] = [{"key": key, "label": FIELD_MAP[key]["label"], "visible": True} for key in ("name", "phone", "email", "source", "assigned_to", "status", "next_follow_up_date", "created_at")]
    return config


def is_custom_key(key):
    return bool(re.fullmatch(r"cf_[a-z0-9_]{3,60}", str(key)))


def clean_custom_field(item):
    if not isinstance(item, dict):
        raise ValueError("Field definitions must be objects")
    key = item.get("key")
    if not is_custom_key(key) or item.get("type") not in CUSTOM_TYPES:
        raise ValueError("Custom fields need a stable cf_ identifier and a supported type")
    label = str(item.get("label") or "").strip()
    if not label or len(label) > 80:
        raise ValueError("Field names must contain 1 to 80 characters")
    options, seen, seen_labels = [], set(), set()
    if not isinstance(item.get("options", []), list):
        raise ValueError("Dropdown choices must be a list")
    for option in item.get("options", []):
        if not isinstance(option, dict) or not re.fullmatch(r"opt_[a-z0-9_]{3,60}", str(option.get("key", ""))):
            raise ValueError("Dropdown choices need stable opt_ identifiers")
        if option["key"] in seen or not str(option.get("label") or "").strip():
            raise ValueError("Dropdown choices must have unique identifiers and nonempty labels")
        seen.add(option["key"])
        normalized_label = str(option["label"]).strip().casefold()
        if normalized_label in seen_labels:
            raise ValueError("Dropdown choice names must be unique")
        seen_labels.add(normalized_label)
        options.append({"key": option["key"], "label": str(option["label"]).strip()[:190], "active": bool(option.get("active", True))})
    if len(options) > 100:
        raise ValueError("A dropdown supports up to 100 choices")
    rule = item.get("condition") or None
    if rule and (not isinstance(rule, dict) or rule.get("operator") not in {"equals", "not_equals", "contains", "is_set"}):
        raise ValueError("Choose a valid conditional visibility rule")
    return {"key": key, "label": label, "type": item["type"], "active": bool(item.get("active", True)),
            "visible": bool(item.get("visible", True)), "required": bool(item.get("required", False)),
            "help_text": str(item.get("help_text") or "")[:240], "placeholder": str(item.get("placeholder") or "")[:120],
            "section": str(item.get("section") or "")[:80], "default": item.get("default"), "options": options,
            "show_detail": bool(item.get("show_detail", True)), "show_table": bool(item.get("show_table", False)),
            "show_filter": bool(item.get("show_filter", False)), "use_for_categories": bool(item.get("use_for_categories", False)) and item["type"] == "select", "condition": rule}


def field_applies(field, values, fields=None, trail=None):
    if not field.get("active", True) or not field.get("visible", True):
        return False
    rule = field.get("condition")
    if not rule:
        return True
    trail = (trail or set()) | {field["key"]}
    dependency = next((row for row in (fields or []) if row["key"] == rule.get("field")), None)
    if dependency and (dependency["key"] in trail or not field_applies(dependency, values, fields, trail)):
        return False
    actual, expected = values.get(rule.get("field")), rule.get("value")
    if dependency and dependency["type"] in {"number", "currency"}:
        try:
            actual, expected = float(actual), float(expected)
        except (TypeError, ValueError):
            pass
    if dependency and dependency["type"] == "checkbox" and isinstance(expected, str):
        expected = expected.lower() == "true"
    if rule["operator"] == "is_set":
        return actual not in (None, "", [])
    if rule["operator"] == "contains":
        return expected in actual if isinstance(actual, list) else str(expected or "") in str(actual or "")
    return (actual == expected) if rule["operator"] == "equals" else (actual != expected)


def validate_conditions(fields):
    by_key = {field["key"]: field for field in fields}
    for field in fields:
        visited, current = set(), field
        while current.get("condition"):
            if current["key"] in visited:
                raise ValueError("Conditional fields cannot have circular dependencies")
            visited.add(current["key"])
            target = current["condition"].get("field")
            if target not in by_key:
                raise ValueError("Conditional rule refers to an unknown field")
            current = by_key[target]


def entity_fields(config, entity="leads", form=None):
    if entity == "leads":
        rows = (form or form_for_key(config) or {}).get("fields", [])
    else:
        rows = config.get("entities", {}).get(entity, {}).get("fields", [])
    return rows


def all_entity_fields(config, entity="leads"):
    rows = [field for form in config.get("forms", []) for field in form["fields"]] if entity == "leads" else entity_fields(config, entity)
    return list({field["key"]: field for field in rows}.values())


def configured_category_rows(query, config):
    from sqlalchemy import func, case
    from models import Lead
    field = next((field for field in all_entity_fields(config) if field.get("active", True) and field.get("use_for_categories") and field["type"] == "select"), None)
    if not field:
        return []
    expression = custom_sql_value(Lead, field["key"])
    types = stage_type_map(config)
    open_keys = [key for key, kind in types.items() if kind == "open"]
    lost_keys = [key for key, kind in types.items() if kind == "lost"]
    grouped = query.with_entities(expression, func.count(Lead.id), func.sum(case((Lead.status.in_(open_keys), 1), else_=0)), func.sum(case((Lead.status == "won", 1), else_=0)), func.sum(case((Lead.status.in_(lost_keys), 1), else_=0))).group_by(expression).all()
    counts = {str(value): (total, opened, won, lost) for value, total, opened, won, lost in grouped}
    rows = []
    for option in field["options"]:
        total, opened, won, lost = counts.get(option["key"], (0, 0, 0, 0))
        if not option["active"] and not total:
            continue
        rows.append({"id": option["key"], "key": option["key"], "name": option["label"], "field_key": field["key"], "field_label": field["label"], "leads": total, "total": total, "open": int(opened or 0), "won": int(won or 0), "lost": int(lost or 0), "conversion_rate": round(int(won or 0) / max(total, 1) * 100, 1)})
    return rows


def configured_form_rows(query, config):
    """Return dashboard totals for the tenant's enabled lead forms only."""
    from sqlalchemy import case, func, or_
    from models import Lead

    forms = [form for form in config.get("forms", []) if form.get("enabled", True)]
    types = stage_type_map(config)
    open_keys = [key for key, kind in types.items() if kind == "open"]
    lost_keys = [key for key, kind in types.items() if kind == "lost"]
    grouped = query.with_entities(
        Lead.lead_form_key,
        func.count(Lead.id),
        func.sum(case((Lead.status.in_(open_keys), 1), else_=0)),
        func.sum(case((Lead.status == "won", 1), else_=0)),
        func.sum(case((Lead.status.in_(lost_keys), 1), else_=0)),
    ).group_by(Lead.lead_form_key).all()
    by_form = {str(key): tuple(int(value or 0) for value in values) for key, *values in grouped if key}

    # Older leads may predate lead_form_key. Attribute those records by their
    # legacy category only when one enabled form unambiguously owns the kind.
    legacy_grouped = query.filter(or_(Lead.lead_form_key.is_(None), Lead.lead_form_key == "")).with_entities(
        Lead.lead_category,
        func.count(Lead.id),
        func.sum(case((Lead.status.in_(open_keys), 1), else_=0)),
        func.sum(case((Lead.status == "won", 1), else_=0)),
        func.sum(case((Lead.status.in_(lost_keys), 1), else_=0)),
    ).group_by(Lead.lead_category).all()
    legacy = {}
    for category, *values in legacy_grouped:
        kind = "business" if str(category or "").lower() in {"business", "project"} else str(category or "").lower()
        totals = legacy.setdefault(kind, [0, 0, 0, 0])
        for index, value in enumerate(values):
            totals[index] += int(value or 0)

    def display_kind(form):
        kind = str(form.get("kind") or "generic").lower()
        if kind in {"course", "internship", "business"}:
            return kind
        words = set(re.findall(r"[a-z]+", f"{form.get('key', '')} {form.get('name', '')}".lower()))
        if "course" in words:
            return "course"
        if "internship" in words:
            return "internship"
        if words & {"project", "business"}:
            return "business"
        return "generic"

    form_kinds = [display_kind(form) for form in forms]
    rows = []
    for form, kind in zip(forms, form_kinds):
        total, opened, won, lost = by_form.get(str(form.get("key")), (0, 0, 0, 0))
        if kind != "generic" and form_kinds.count(kind) == 1:
            old_total, old_opened, old_won, old_lost = legacy.get(kind, (0, 0, 0, 0))
            total += old_total
            opened += old_opened
            won += old_won
            lost += old_lost
        rows.append({
            "id": form["key"], "key": form["key"], "form_key": form["key"],
            "kind": kind, "name": form["name"], "total": total, "leads": total,
            "open": opened, "won": won, "lost": lost,
            "conversion_rate": round(won / max(total, 1) * 100, 1),
        })
    return rows


def display_custom_value(field, value):
    if value is None:
        return ""
    labels = {option["key"]: option["label"] for option in (field or {}).get("options", []) if isinstance(option, dict)}
    if isinstance(value, list):
        return ", ".join(str(labels.get(item, item)) for item in value)
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return str(labels.get(value, value))


def custom_sql_value(model, key):
    from sqlalchemy import func
    from extensions import db
    expression = func.json_extract(func.coalesce(model.custom_fields_json, "{}"), '$."' + key + '"')
    return func.json_unquote(expression) if db.engine.dialect.name in {"mysql", "mariadb"} else expression


def apply_custom_filters(query, model, config, entity, filters):
    """Parameterized JSON filters; callers must already tenant/permission-scope query."""
    from sqlalchemy import String, Numeric, cast, or_
    from extensions import db
    definitions = {field["key"]: field for field in all_entity_fields(config, entity) if is_custom_key(field["key"])}
    for key, value in filters.items():
        if not is_custom_key(key) or value in (None, ""):
            continue
        field = definitions.get(key)
        if not field or not field.get("active", True) or not field.get("show_filter"):
            raise ValueError("Unknown or unavailable custom filter")
        expression = custom_sql_value(model, key)
        if field["type"] == "multiselect":
            query = query.filter(cast(expression, String).contains(json.dumps(str(value)), autoescape=True))
        elif field["type"] in {"text", "textarea"}:
            query = query.filter(cast(expression, String).icontains(str(value), autoescape=True))
        elif field["type"] in {"number", "currency"}:
            try:
                query = query.filter(cast(expression, Numeric) == float(value))
            except (TypeError, ValueError):
                raise ValueError("Custom numeric filters require a number")
        else:
            if field["type"] == "checkbox":
                value = str(value).lower()
                if value not in {"true", "false", "0", "1"}:
                    raise ValueError("Checkbox filters require true or false")
                value = ("true" if value in {"true", "1"} else "false") if db.engine.dialect.name in {"mysql", "mariadb"} else ("1" if value in {"true", "1"} else "0")
            query = query.filter(cast(expression, String) == str(value))
    search = str(filters.get("search") or "").strip()
    if search:
        matches = [cast(custom_sql_value(model, key), String).icontains(search, autoescape=True) for key in definitions]
        for key, field in definitions.items():
            for option in field.get("options", []):
                if search.casefold() in option["label"].casefold():
                    matches.append(cast(custom_sql_value(model, key), String).contains(option["key"], autoescape=True))
        matches += [getattr(model, key).icontains(search, autoescape=True) for key in ("name", "phone", "email", "title", "notes", "company", "service") if hasattr(model, key)]
        query = query.filter(or_(*matches))
    return query


def validate_custom_values(data, config, entity="leads", existing=None, form=None):
    fields = entity_fields(config, entity, form)
    previous = custom_values(existing) if existing else {}
    incoming = data.get("custom_fields", {})
    if not isinstance(incoming, dict):
        raise ValueError("Custom field values must be an object")
    incoming = {**incoming, **{key: value for key, value in data.items() if is_custom_key(key)}}
    provided_keys = set(incoming)
    by_key = {field["key"]: field for field in fields if is_custom_key(field["key"])}
    if set(incoming) - set(by_key):
        raise ValueError("Unknown custom field for this tenant or form")
    base_values = existing.to_dict() if existing else {}
    values = {**base_values, **previous, **data, **incoming}
    if not existing:
        for key, field in by_key.items():
            default = field.get("default")
            if default is None and field["type"] == "checkbox":
                default = False
            if key not in incoming and default is not None:
                incoming[key] = values[key] = default
    for key, field in by_key.items():
        applicable = field_applies(field, values, fields)
        value = values.get(key)
        changed = key in incoming and incoming[key] != previous.get(key)
        if changed and key in provided_keys and not applicable and value not in (None, "", []):
            raise ValueError(f"{field['label']} is disabled or not applicable")
        if not applicable:
            incoming.pop(key, None)
            continue
        rule = field.get("condition") or {}
        newly_applicable = existing and rule and not field_applies(field, {**base_values, **previous}, fields)
        if field.get("required") and (not existing or key in incoming or newly_applicable) and value in (None, "", []):
            # CSV and external imports may legitimately predate a field or
            # omit fields that are required only for manual entry. Preserve
            # that historical blank during unrelated edits, but still reject
            # clearing a value that was previously populated.
            historical_blank = existing and not newly_applicable and previous.get(key) in (None, "", [])
            if not historical_blank:
                raise ValueError(f"{field['label']} is required")
        if key not in incoming or value in (None, "", []):
            continue
        kind = field["type"]
        if kind in {"select", "multiselect"}:
            if kind == "multiselect" and not isinstance(value, list):
                raise ValueError(f"{field['label']} must be a list of choices")
            choices = value if kind == "multiselect" else [value]
            old_choices = previous.get(key, []) if kind == "multiselect" else [previous.get(key)]
            allowed = {option["key"] for option in field["options"] if option["active"] or option["key"] in old_choices}
            if any(not isinstance(choice, str) or choice not in allowed for choice in choices):
                raise ValueError(f"Choose an active option for {field['label']}")
        elif kind in {"number", "currency"}:
            if isinstance(value, bool):
                raise ValueError(f"{field['label']} must be a number")
            try:
                number = float(value)
                if not math.isfinite(number):
                    raise ValueError()
                incoming[key] = number
            except (TypeError, ValueError):
                raise ValueError(f"{field['label']} must be a finite number")
        elif kind == "checkbox":
            if not isinstance(value, bool):
                raise ValueError(f"{field['label']} must be true or false")
        elif kind in {"date", "datetime"}:
            try:
                (date.fromisoformat if kind == "date" else datetime.fromisoformat)(str(value))
            except ValueError:
                raise ValueError(f"{field['label']} must be a valid {kind}")
        elif not isinstance(value, str) or len(value) > (10000 if kind == "textarea" else 1000):
            raise ValueError(f"Invalid text value for {field['label']}")
    data["custom_fields"] = incoming
    return incoming


def preserve_definitions(clean, previous):
    """Configuration edits archive definitions instead of orphaning records."""
    for entity in ("leads", "customers", "tasks"):
        groups = clean["forms"] if entity == "leads" else [clean.get("entities", {}).get(entity, {"fields": []})]
        old_groups = previous["forms"] if entity == "leads" else [previous.get("entities", {}).get(entity, {"fields": []})]
        if entity == "leads":
            for old in old_groups:
                if not any(group["key"] == old["key"] for group in groups):
                    groups.append({**deepcopy(old), "enabled": False})
        for position, group in enumerate(groups):
            old_group = next((old for old in old_groups if old.get("key") == group.get("key")), {}) if entity == "leads" else old_groups[0]
            current = {field["key"]: field for field in group["fields"]}
            for old in old_group.get("fields", []):
                if not is_custom_key(old["key"]):
                    continue
                field = current.get(old["key"])
                if not field:
                    group["fields"].append({**deepcopy(old), "active": False, "visible": False, "show_table": False, "show_filter": False})
                    continue
                if field["type"] != old["type"]:
                    raise ValueError("Existing custom field types cannot be changed; create a new field")
                for option in old.get("options", []):
                    if not any(row["key"] == option["key"] for row in field["options"]):
                        field["options"].append({**option, "active": False})
    definitions = {field["key"]: field for field in all_entity_fields(clean) if is_custom_key(field["key"])}
    for column in clean.get("table_columns", []):
        if column["key"] in definitions:
            field = definitions[column["key"]]
            column.update(label=field["label"], visible=field.get("active", True) and field.get("show_table", False))
    clean["form_fields"] = deepcopy(clean["forms"][0]["fields"])
    return clean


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
    courses = _lines(getattr(settings, "course_name_options", None), [])
    forms = [
        {"key": "course_enquiry", "name": "Course", "description": "Course and training enquiries", "enabled": True, "kind": "course", "is_default": True,
         "fields": _mandatory_fields() + [_field("assigned_to", True), _field("qualification", True), _field("course_name", True, "Select course", courses), _field("travel_date")]},
    ]
    columns = [{"key": key, "label": FIELD_MAP[key]["label"], "visible": key in {"name", "lead_category", "service", "source", "assigned_to", "created_at", "tag", "status"}} for key in FIELD_MAP]
    return {
        "version": 2, "forms": forms, "form_fields": deepcopy(forms[0]["fields"]), "table_columns": columns,
        "sources": [{"key": "website", "label": "Website", "active": True}, {"key": "chatbot", "label": "Chatbot", "active": True}, {"key": "whatsapp", "label": "WhatsApp", "active": True}, {"key": "email", "label": "Email", "active": True}, {"key": "inperson", "label": "In Person", "active": True}],
        "statuses": with_stage_types([{"key": "new", "label": "New"}, {"key": "contacted", "label": "Contacted"}, {"key": "qualified", "label": "Qualified"}, {"key": "won", "label": "Won"}, {"key": "lost", "label": "Lost"}, {"key": "closed", "label": "Closed"}, {"key": "not_interested", "label": "Not Interested"}]),
    }


def config_for_tenant(tenant_id):
    settings = CompanySettings.query.filter_by(tenant_id=tenant_id).first()
    defaults = default_config(settings)
    if not settings or not settings.lead_customization_json:
        return defaults
    try:
        saved = json.loads(settings.lead_customization_json)
        return sync_managed_options(validate_config(saved, defaults=fresh_config() if saved.get("business_neutral") else defaults), settings)
    except (TypeError, ValueError, json.JSONDecodeError):
        return defaults


def sync_managed_options(config, settings):
    managed = {
        "course_name": _lines(getattr(settings, "course_name_options", None), []),
        "internship_name": _lines(getattr(settings, "internship_name_options", None), []),
        "business_requirement": _lines(getattr(settings, "business_service_options", None), []),
    }
    for form in config.get("forms", []):
        for field in form.get("fields", []):
            if field.get("key") in managed:
                field["options"] = list(managed[field["key"]])
    if config.get("forms"):
        config["form_fields"] = deepcopy(config["forms"][0]["fields"])
    return config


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


def _validate_fields(incoming, defaults=None, neutral=False, mandatory_keys=None):
    incoming = incoming if isinstance(incoming, list) else (defaults or [])
    required_keys = set(mandatory_keys) if mandatory_keys is not None else ({"name", "phone"} if neutral else MANDATORY_KEYS)
    if len(incoming) > 100:
        raise ValueError("Each form supports up to 100 fields")
    rows, seen = [], set()
    for item in incoming:
        key = str(item.get("key") or "") if isinstance(item, dict) else ""
        if is_custom_key(key):
            if key in seen:
                raise ValueError("Field identifiers must be unique")
            seen.add(key)
            rows.append(clean_custom_field(item))
            continue
        if key not in FIELD_MAP or key in seen or key in {"lead_category", "created_at"}:
            continue
        seen.add(key)
        definition = FIELD_MAP[key]
        mandatory = key in required_keys
        rows.append({"key": key, "label": _clean_label(item.get("label"), definition["label"]), "type": definition["type"],
                     "visible": True if mandatory else bool(item.get("visible", True)), "required": True if mandatory else bool(item.get("required", False)),
                     "placeholder": str(item.get("placeholder") or "").strip()[:120], "options": _clean_options(item.get("options"))})
    fallback_by_key = {item["key"]: item for item in (defaults or [])}
    for key in required_keys:
        if key not in seen:
            rows.append(deepcopy(fallback_by_key.get(key) or _field(key)))
    validate_conditions(rows)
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
    neutral = bool(defaults.get("business_neutral"))
    clean = {"version": 3, "business_neutral": neutral, "setup_complete": bool(payload.get("setup_complete", False))}
    clean["entities"] = {}
    for entity in ("customers", "tasks"):
        rows = payload.get("entities", {}).get(entity, {}).get("fields", [])
        if not isinstance(rows, list) or len(rows) > 100:
            raise ValueError("Each entity supports up to 100 custom fields")
        fields = [clean_custom_field(item) for item in rows if isinstance(item, dict)]
        if len({field["key"] for field in fields}) != len(fields):
            raise ValueError("Field identifiers must be unique")
        validate_conditions(fields)
        clean["entities"][entity] = {"fields": fields}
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
        is_default = bool(base.get("is_default", False))
        form_mandatory_keys = NEW_FORM_MANDATORY_KEYS if kind == "generic" and not is_default else None
        forms.append({"key": key, "name": _clean_label(item.get("name"), base.get("name") or key.replace("_", " ").title(), 120),
                      "description": str(item.get("description") or base.get("description") or "").strip()[:240], "enabled": bool(item.get("enabled", True)),
                      "kind": kind, "is_default": is_default, "fields": _validate_fields(item.get("fields"), base.get("fields"), neutral=neutral, mandatory_keys=form_mandatory_keys)})
    if not forms:
        raise ValueError("Keep at least one lead form")
    if not any(form["enabled"] for form in forms):
        raise ValueError("Keep at least one lead form enabled")
    clean["forms"] = forms
    category_fields = {field["key"] for form in forms for field in form["fields"] if field.get("use_for_categories") and field.get("active", True)}
    if len(category_fields) > 1:
        raise ValueError("Choose one lead dropdown for the dashboard category breakdown")
    clean["form_fields"] = deepcopy(forms[0]["fields"])

    incoming_columns = payload.get("table_columns")
    incoming_columns = incoming_columns if isinstance(incoming_columns, list) else defaults["table_columns"]
    columns, seen = [], set()
    for item in incoming_columns:
        key = str(item.get("key") or "") if isinstance(item, dict) else ""
        custom_definition = next((field for form in forms for field in form["fields"] if field["key"] == key and is_custom_key(key)), None)
        if (key not in FIELD_MAP and not custom_definition) or key in seen:
            continue
        seen.add(key)
        columns.append({"key": key, "label": custom_definition["label"] if custom_definition else _clean_label(item.get("label"), FIELD_MAP[key]["label"]), "visible": (custom_definition["active"] and custom_definition["show_table"]) if custom_definition else (True if key == "name" else bool(item.get("visible", True)))})
    for form in forms:
        for field in form["fields"]:
            if is_custom_key(field["key"]) and field["key"] not in seen:
                seen.add(field["key"])
                columns.append({"key": field["key"], "label": field["label"], "visible": field["active"] and field["show_table"]})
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
    if not isinstance(incoming_statuses, list) or len(incoming_statuses) > 30:
        raise ValueError("Pipeline supports up to 30 stages")
    statuses, status_keys = [], set()
    for position, item in enumerate(incoming_statuses):
        if not isinstance(item, dict):
            continue
        key = _slug(item.get("key") or item.get("label"), f"stage_{position + 1}")[:30]
        if not key or key in status_keys:
            continue
        status_keys.add(key)
        label = _clean_label(item.get("label"), key.replace("_", " ").title(), 80)
        statuses.append({"key": key, "label": label, "type": clean_stage_type(key, item.get("type"), label)})
    default_statuses = {item["key"]: item["label"] for item in default_config()["statuses"]}
    for key in REQUIRED_STATUS_KEYS:
        if key not in status_keys:
            statuses.append({"key": key, "label": default_statuses[key], "type": clean_stage_type(key, None)})
            status_keys.add(key)
    clean["statuses"] = statuses
    # Validate and normalize defaults before publishing, even for conditional fields.
    for group in forms + list(clean["entities"].values()):
        defaults_fields = [{**field, "required": False, "visible": True, "active": True, "condition": None} for field in group["fields"] if is_custom_key(field["key"])]
        default_data = {"custom_fields": {field["key"]: field["default"] for field in defaults_fields if field.get("default") not in (None, "", [])}}
        validate_custom_values(default_data, {"forms": [{"enabled": True, "fields": defaults_fields}]})
        for field in group["fields"]:
            if field["key"] in default_data["custom_fields"]:
                field["default"] = default_data["custom_fields"][field["key"]]
    clean["form_fields"] = deepcopy(forms[0]["fields"])
    return clean


def form_for_key(config, key=None, lead_category=None, include_disabled=False):
    legacy = {"course": "course_enquiry", "internship": "internship_enquiry", "business": "project_enquiry", "project": "project_enquiry"}
    requested = str(key or legacy.get(lead_category) or "").strip()
    form = next((item for item in config.get("forms", []) if item.get("key") == requested and requested), None)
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
    values.update(data.get("custom_fields") or {})
    # Drop stale copies of real columns (and derived display keys) so legacy
    # rows heal on their next save instead of carrying shadow values forever.
    columns = {column.name for column in lead.__table__.columns} | {"assigned_name"}
    values = {key: value for key, value in values.items() if key not in columns}
    lead.custom_fields_json = json.dumps(values, separators=(",", ":"), ensure_ascii=False)


def validate_manual_lead(data, config, existing=None, required_keys=None):
    if existing and existing.lead_form_key and data.get("lead_form_key") not in (None, "", existing.lead_form_key):
        raise ValueError("An existing lead's form identifier cannot be changed")
    key = data.get("lead_form_key") or (existing.lead_form_key if existing else None)
    category = data.get("lead_category") or (existing.lead_category if existing else None)
    form = form_for_key(config, key, category, include_disabled=existing is not None)
    if not form:
        raise ValueError("Choose an enabled Lead Form")
    validation_form = form
    if required_keys is not None:
        required_keys = set(required_keys)
        validation_form = {
            **form,
            "fields": [
                {**row, "required": row["key"] in required_keys}
                for row in form["fields"]
            ],
        }
    validate_custom_values(data, config, existing=existing, form=validation_form)
    required = {row["key"] for row in validation_form["fields"] if row.get("required") and row.get("visible") and not is_custom_key(row["key"])}
    custom = custom_values(existing) if existing else {}
    missing, labels = [], {row["key"]: row["label"] for row in form["fields"]}
    for field_key in required - {"lead_type"}:
        # Historical and externally-ingested leads may legitimately predate a
        # field. Do not block an unrelated edit or invent missing customer data.
        if existing is not None and field_key not in data:
            continue
        value = data.get(field_key, custom.get(field_key))
        if existing is not None and value in (None, ""):
            previous = getattr(existing, field_key, custom.get(field_key))
            if previous in (None, ""):
                continue
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(labels.get(field_key, field_key))
    if missing:
        raise ValueError(f"Required lead fields: {', '.join(missing)}")
    active_sources = {item["key"] for item in config["sources"] if item["active"]}
    requested_source = data.get("source")
    if requested_source and requested_source not in active_sources and (not existing or requested_source != existing.source):
        raise ValueError("Choose an active Source")
    requested_status = data.get("status")
    valid_statuses = {item["key"] for item in config["statuses"]}
    if requested_status and requested_status not in valid_statuses:
        raise ValueError("Choose a valid Status")
    return form


def display_name(config, section, key, fallback=None):
    row = next((item for item in config.get(section, []) if item.get("key") == key), None)
    return row.get("label") if row else (fallback or key.replace("_", " ").title())
