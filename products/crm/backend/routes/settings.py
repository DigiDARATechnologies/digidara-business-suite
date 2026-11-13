import base64
import binascii
import re
import json
from copy import deepcopy
from urllib.parse import urlparse

from flask import Blueprint, current_app, jsonify, request
from extensions import db
from models import CompanySettings, Lead, Role, RolePermission, Tenant, User
from permissions import PERMISSION_PAGES, default_allowed, role_definitions
from services.email_service import email_credentials
from services.integration_service import integration_config, save_integration_config
from services.entitlement_service import EntitlementError, get_plan_limit, require_feature, require_feature_access
from services.whatsapp_service import whatsapp_credentials, whatsapp_meta_config
from services import plan_service
from services.lead_customization_service import config_for_tenant, default_config, fresh_config, preserve_definitions, sync_managed_options, validate_config
from .utils import admin_required, current_tenant_id, current_user, login_required, log_activity, permission_required

bp = Blueprint("settings", __name__, url_prefix="/api/settings")

COMPANY_FIELDS = [
    "company_name", "tagline", "website", "email", "phone", "city", "gst_number", "logo_url",
]
OPTION_FIELDS = ["course_name_options", "internship_name_options", "business_service_options"]
AI_FIELDS = [
    "ai_followups_enabled", "ai_followup_hot_interval_days", "ai_followup_warm_interval_days",
    "ai_followup_cold_interval_days", "ai_followup_business_hours", "ai_followup_working_days",
    "ai_followup_max_count", "ai_followup_stop_after_no_response",
    "ai_followup_preferred_channel", "ai_followup_llm_model",
]
PUBLIC_FIELDS = COMPANY_FIELDS + OPTION_FIELDS + AI_FIELDS
INTEGRATION_FIELDS = {
    "whatsapp": ["whatsapp_business_account_id", "whatsapp_app_id", "whatsapp_phone_number_id", "whatsapp_api_token"],
    "gmail": ["gmail_address", "gmail_app_password"],
    "google_reviews": ["google_review_url", "google_review_place_id", "google_review_api_key"],
}


def customization_counts(config):
    from services.lead_customization_service import is_custom_key

    forms = [form for form in config.get("forms", []) if form.get("enabled", True)]
    keys = {
        field.get("key")
        for form in forms
        for field in form.get("fields", [])
        if field.get("active", True) and is_custom_key(field.get("key"))
    }
    for entity in (config.get("entities") or {}).values():
        keys.update(
            field.get("key") for field in entity.get("fields", [])
            if field.get("active", True) and is_custom_key(field.get("key"))
        )
    return {"custom_fields": len(keys), "custom_forms": len(forms)}


def customization_limit_error(previous, proposed):
    before = customization_counts(previous)
    after = customization_counts(proposed)
    tenant = db.session.get(Tenant, current_tenant_id())
    for resource, label in (("custom_fields", "custom fields"), ("custom_forms", "custom forms")):
        limit = get_plan_limit(tenant, resource)
        if limit is not None and after[resource] > limit and after[resource] > before[resource]:
            return jsonify({
                "message": f"Your current subscription supports {limit} {label}.",
                "code": "RESOURCE_LIMIT_REACHED",
                "resource": resource,
                "limit": limit,
                "used": before[resource],
            }), 409
    return None
SECRET_FIELDS = {"whatsapp_api_token", "gmail_app_password", "google_review_api_key"}
DAY_KEYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DEFAULT_EMPLOYEE_BRANCHES = ["Coimbatore", "Chennai", "Bengaluru", "Remote"]
DEFAULT_EMPLOYEE_DEPARTMENTS = ["Sales", "Marketing", "Support", "Management", "Training", "Operations"]


def row():
    settings = CompanySettings.query.filter_by(tenant_id=current_tenant_id()).first()
    if not settings:
        settings = CompanySettings(tenant_id=current_tenant_id())
        db.session.add(settings)
        db.session.commit()
    return settings


def public_company(settings):
    payload = {field: getattr(settings, field) for field in PUBLIC_FIELDS}
    payload["updated_at"] = settings.updated_at.isoformat() if settings.updated_at else None
    return payload


def integration_payload(settings):
    whatsapp_token, whatsapp_phone_number_id, _ = whatsapp_credentials()
    whatsapp_config = whatsapp_meta_config()
    _, gmail_address, gmail_password, _, _ = email_credentials()
    return {
        "whatsapp": {
            "configured": bool(whatsapp_token and whatsapp_phone_number_id),
            "templates_configured": bool(whatsapp_token and whatsapp_config["waba_id"]),
            "phone_number_id": whatsapp_phone_number_id or "",
            "business_account_id": whatsapp_config["waba_id"] or "",
            "app_id": integration_config("whatsapp").get("app_id") or "",
            "secret_configured": bool(whatsapp_token),
            "display_phone_number": integration_config("whatsapp").get("display_phone_number") or "",
            "business_name": integration_config("whatsapp").get("business_name") or "",
            "connection_method": integration_config("whatsapp").get("connection_method") or "manual",
        },
        "gmail": {
            "configured": bool(gmail_address and gmail_password),
            "address": gmail_address or "",
            "secret_configured": bool(gmail_password),
        },
        "google_reviews": {
            "configured": bool(settings.google_review_url),
            "url": settings.google_review_url or "",
            "place_id": settings.google_review_place_id or "",
            "secret_configured": bool(settings.google_review_api_key),
        },
        "updated_at": settings.updated_at.isoformat() if settings.updated_at else None,
    }


def clean_options(value, label, allow_empty=False):
    values = []
    seen = set()
    for raw in str(value or "").splitlines():
        item = raw.strip()
        if not item:
            continue
        key = item.casefold()
        if key in seen:
            continue
        if len(item) > 190:
            raise ValueError(f"{label} entries must be 190 characters or fewer")
        seen.add(key)
        values.append(item)
    if not values and not allow_empty:
        raise ValueError(f"Add at least one {label.lower()} option")
    if len(values) > 100:
        raise ValueError(f"{label} supports up to 100 options")
    return "\n".join(values)


def employee_option_values(value, defaults):
    values = [item.strip() for item in str(value or "").splitlines() if item.strip()]
    return values or list(defaults)


def clean_employee_options(value, label):
    raw_values = value if isinstance(value, list) else str(value or "").splitlines()
    values = []
    seen = set()
    for raw in raw_values:
        item = str(raw or "").strip()
        if not item:
            continue
        key = item.casefold()
        if key in seen:
            continue
        if len(item) > 100:
            raise ValueError(f"{label} names must be 100 characters or fewer")
        seen.add(key)
        values.append(item)
    if not values:
        raise ValueError(f"Keep at least one {label.lower()}")
    if len(values) > 100:
        raise ValueError(f"{label} supports up to 100 entries")
    return values


def employee_options_payload(settings):
    return {
        "branches": employee_option_values(settings.employee_branch_options, DEFAULT_EMPLOYEE_BRANCHES),
        "departments": employee_option_values(settings.employee_department_options, DEFAULT_EMPLOYEE_DEPARTMENTS),
    }


def validate_company_update(data):
    clean = {}
    for field in COMPANY_FIELDS:
        if field in data:
            clean[field] = str(data[field] or "").strip()
    required_labels = {
        "company_name": "Company name",
        "email": "Company email",
        "phone": "Phone",
        "website": "Website",
        "city": "City",
    }
    for field, label in required_labels.items():
        if field in clean and not clean[field]:
            raise ValueError(f"{label} is required")
    if "company_name" in clean and len(clean["company_name"]) > 150:
        raise ValueError("Company name must be 150 characters or fewer")
    if "email" in clean and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean["email"]):
        raise ValueError("Enter a valid company email")
    if "phone" in clean and not re.match(r"^\+?[0-9][0-9 ()-]{6,24}$", clean["phone"]):
        raise ValueError("Enter a valid company phone number")
    if "website" in clean:
        website = urlparse(clean["website"])
        if website.scheme not in {"http", "https"} or not website.netloc:
            raise ValueError("Website must be a complete http:// or https:// address")
    if clean.get("logo_url", "").startswith("data:"):
        match = re.fullmatch(r"data:(image/(?:png|jpeg|webp));base64,([A-Za-z0-9+/=]+)", clean["logo_url"])
        if not match:
            raise ValueError("Logo must be a PNG, JPEG or WebP image")
        try:
            image = base64.b64decode(match.group(2), validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("Logo image data is invalid")
        if len(image) > 1024 * 1024:
            raise ValueError("Logo image must be 1 MB or smaller")
        signatures = {
            "image/png": image.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/jpeg": image.startswith(b"\xff\xd8\xff"),
            "image/webp": image.startswith(b"RIFF") and image[8:12] == b"WEBP",
        }
        if not signatures.get(match.group(1)):
            raise ValueError("Logo file content does not match its image type")
    elif clean.get("logo_url"):
        logo = urlparse(clean["logo_url"])
        if logo.scheme not in {"http", "https"} or not logo.netloc:
            raise ValueError("Logo must be an uploaded image or a complete image URL")
    option_labels = {
        "course_name_options": ("Course", True),
        "internship_name_options": ("Internship", False),
        "business_service_options": ("Project service", False),
    }
    for field, (label, allow_empty) in option_labels.items():
        if field in data:
            clean[field] = clean_options(data[field], label, allow_empty=allow_empty)

    integer_ranges = {
        "ai_followup_hot_interval_days": (1, 90),
        "ai_followup_warm_interval_days": (1, 90),
        "ai_followup_cold_interval_days": (1, 90),
        "ai_followup_max_count": (0, 50),
        "ai_followup_stop_after_no_response": (0, 50),
    }
    for field, (minimum, maximum) in integer_ranges.items():
        if field in data:
            try:
                value = int(data[field])
            except (TypeError, ValueError):
                raise ValueError("Follow-up values must be whole numbers")
            if value < minimum or value > maximum:
                raise ValueError(f"Follow-up value must be between {minimum} and {maximum}")
            clean[field] = value
    if "ai_followups_enabled" in data:
        clean["ai_followups_enabled"] = bool(data["ai_followups_enabled"])
    if "ai_followup_business_hours" in data:
        hours = str(data["ai_followup_business_hours"] or "").strip()
        match = re.match(r"^(\d{2}):(\d{2})-(\d{2}):(\d{2})$", hours)
        if not match or any(int(value) > limit for value, limit in zip(match.groups(), [23, 59, 23, 59])):
            raise ValueError("Business hours must use HH:MM-HH:MM")
        if hours[:5] >= hours[6:]:
            raise ValueError("Business end time must be after start time")
        clean["ai_followup_business_hours"] = hours
    if "ai_followup_working_days" in data:
        requested = [item.strip().title()[:3] for item in str(data["ai_followup_working_days"] or "").split(",")]
        days = [day for day in DAY_KEYS if day in requested]
        if not days:
            raise ValueError("Select at least one working day")
        clean["ai_followup_working_days"] = ",".join(days)
    if "ai_followup_preferred_channel" in data:
        channel = str(data["ai_followup_preferred_channel"] or "").title()
        if channel not in {"Whatsapp", "Email"}:
            raise ValueError("Preferred channel must be WhatsApp or Email")
        clean["ai_followup_preferred_channel"] = "WhatsApp" if channel == "Whatsapp" else channel
    if "ai_followup_llm_model" in data:
        model = str(data["ai_followup_llm_model"] or "").strip()
        if not model or len(model) > 120:
            raise ValueError("Enter a valid AI model name")
        clean["ai_followup_llm_model"] = model
    return clean


@bp.get("/company")
@permission_required("settings", "view")
def company():
    return jsonify(public_company(row()))


@bp.put("/company")
@permission_required("settings", "update")
def update_company():
    try:
        clean = validate_company_update(request.get_json() or {})
    except (ValueError, TypeError, AttributeError) as exc:
        return jsonify({"message": str(exc)}), 400
    settings = row()
    for key, value in clean.items():
        setattr(settings, key, value)
    if "company_name" in clean:
        tenant = db.session.get(Tenant, current_tenant_id())
        if tenant:
            tenant.name = clean["company_name"]
    user = current_user()
    log_activity(user.id, "updated CRM settings", "settings", settings.id, settings.company_name)
    db.session.commit()
    return jsonify(public_company(settings))


@bp.get("/integrations")
@permission_required("settings", "view")
def integrations():
    return jsonify(integration_payload(row()))


@bp.put("/integrations")
@permission_required("settings", "update")
def update_integrations():
    data = request.get_json() or {}
    provider = data.get("provider")
    if provider not in INTEGRATION_FIELDS:
        return jsonify({"message": "Choose a valid integration"}), 400
    if provider == "gmail":
        try:
            require_feature_access(db.session.get(Tenant, current_tenant_id()), "integrations.gmail")
        except EntitlementError as exc:
            return exc.response()
    if provider == "whatsapp":
        from models import WhatsAppConnection
        from sqlalchemy import or_
        phone = str(data.get("whatsapp_phone_number_id") or "").strip()
        waba = str(data.get("whatsapp_business_account_id") or "").strip()
        managed = WhatsAppConnection.query.filter_by(tenant_id=current_tenant_id()).first()
        if managed and ((phone and managed.phone_number_id != phone) or (waba and managed.waba_id != waba)):
            return jsonify({"message": "Use guided setup or contact support before replacing a connected number."}), 409
        conflict = WhatsAppConnection.query.filter(WhatsAppConnection.tenant_id != current_tenant_id(),
            or_(WhatsAppConnection.phone_number_id == phone, WhatsAppConnection.waba_id == waba)).first()
        if conflict:
            return jsonify({"message": "This WhatsApp account is already linked to another workspace."}), 409
    settings = row()
    for field in INTEGRATION_FIELDS[provider]:
        if field not in data:
            continue
        value = str(data[field] or "").strip()
        if field in SECRET_FIELDS and not value:
            continue
        if field in {"whatsapp_business_account_id", "whatsapp_app_id"}:
            continue
        if field == "whatsapp_api_token":
            continue
        setattr(settings, field, value)
    if provider == "gmail" and settings.gmail_address and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", settings.gmail_address):
        return jsonify({"message": "Enter a valid Gmail sender address"}), 400
    if provider == "whatsapp":
        current = integration_config("whatsapp")
        waba_id = str(data.get("whatsapp_business_account_id") or "").strip()
        app_id = str(data.get("whatsapp_app_id") or "").strip()
        if waba_id and not waba_id.isdigit():
            return jsonify({"message": "WhatsApp Business Account ID must contain numbers only"}), 400
        if app_id and not app_id.isdigit():
            return jsonify({"message": "Meta App ID must contain numbers only"}), 400
        if data.get("whatsapp_api_token"):
            settings.whatsapp_api_token = ""
        save_integration_config("whatsapp", {
            "api_url": current.get("api_url") or f"https://graph.facebook.com/{current_app.config.get('WHATSAPP_GRAPH_API_VERSION', 'v23.0')}",
            "sender_number": settings.whatsapp_phone_number_id,
            "api_key": str(data.get("whatsapp_api_token") or "").strip() or current.get("api_key"),
            "waba_id": waba_id or current.get("waba_id") or current.get("business_account_id"),
            "app_id": app_id or current.get("app_id"),
            "app_secret": current.get("app_secret", ""),
            "verify_token": current.get("verify_token", ""),
            "template_namespace": current.get("template_namespace", ""),
        })
    elif provider == "gmail":
        current = integration_config("gmail")
        save_integration_config("gmail", {
            "use_tls": current.get("use_tls", True),
            "smtp_host": current.get("smtp_host") or "smtp.gmail.com",
            "smtp_port": current.get("smtp_port") or 587,
            "from_email": settings.gmail_address,
            "app_password": str(data.get("gmail_app_password") or "").strip() or current.get("app_password"),
        })
    user = current_user()
    log_activity(user.id, f"updated {provider.replace('_', ' ')} integration", "settings", settings.id, provider)
    db.session.commit()
    return jsonify(integration_payload(settings))


@bp.get("/lead-options")
@login_required
def lead_options():
    settings = row()
    return jsonify({field: getattr(settings, field) for field in OPTION_FIELDS} | {
        "lead_customization": config_for_tenant(current_tenant_id()),
    })


@bp.get("/employee-options")
@login_required
def employee_options():
    return jsonify(employee_options_payload(row()))


@bp.put("/employee-options")
@permission_required("settings", "update")
@require_feature("branches.manage")
def update_employee_options():
    data = request.get_json() or {}
    settings = row()
    try:
        if "branches" in data:
            branches = clean_employee_options(data["branches"], "Branch")
            limit = get_plan_limit(db.session.get(Tenant, current_tenant_id()), "branches")
            current_count = len(employee_options_payload(settings)["branches"])
            if limit is not None and len(branches) > limit and len(branches) > current_count:
                return jsonify({"message": f"Your current subscription supports {limit} branches.", "code": "RESOURCE_LIMIT_REACHED", "resource": "branches", "limit": limit, "used": current_count}), 409
            settings.employee_branch_options = "\n".join(branches)
        if "departments" in data:
            settings.employee_department_options = "\n".join(clean_employee_options(data["departments"], "Department"))
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 400
    if "branches" not in data and "departments" not in data:
        return jsonify({"message": "Provide branches or departments to update"}), 400
    log_activity(current_user().id, "updated employee branches and departments", "settings", settings.id, "Employee setup")
    db.session.commit()
    return jsonify(employee_options_payload(settings))


@bp.get("/lead-customization")
@login_required
def lead_customization():
    return jsonify(config_for_tenant(current_tenant_id()))


@bp.put("/lead-customization")
@permission_required("settings", "update")
def update_lead_customization():
    settings = row()
    if current_user().role != "admin":
        return jsonify({"message": "Only tenant administrators may configure fields and forms"}), 403
    try:
        previous = config_for_tenant(current_tenant_id())
        clean = preserve_definitions(validate_config(request.get_json() or {}, defaults=previous), previous)
    except (ValueError, TypeError, AttributeError) as exc:
        return jsonify({"message": str(exc)}), 400
    clean = sync_managed_options(clean, settings)
    limit_error = customization_limit_error(previous, clean)
    if limit_error:
        return limit_error
    previous_statuses = {item["key"] for item in previous.get("statuses", [])}
    current_statuses = {item["key"] for item in clean.get("statuses", [])}
    removed_statuses = previous_statuses - current_statuses
    reassigned = 0
    if removed_statuses:
        reassigned = Lead.query.filter(
            Lead.tenant_id == current_tenant_id(), Lead.status.in_(removed_statuses),
        ).update({Lead.status: "new"}, synchronize_session=False)
    settings.lead_customization_json = json.dumps(clean, separators=(",", ":"), ensure_ascii=False)
    detail = "Lead customization"
    if removed_statuses:
        detail += f"; removed stages {', '.join(sorted(removed_statuses))}; moved {reassigned} leads to New"
    log_activity(current_user().id, "updated lead customization", "settings", settings.id, detail)
    db.session.commit()
    return jsonify(clean)


@bp.delete("/lead-customization/forms/<string:form_key>")
@permission_required("settings", "update")
def delete_lead_form(form_key):
    settings = row()
    if current_user().role != "admin":
        return jsonify({"message": "Only tenant administrators may delete lead forms"}), 403
    tenant_id = current_tenant_id()
    previous = config_for_tenant(tenant_id)
    target = next((form for form in previous.get("forms", []) if form.get("key") == form_key and form.get("enabled", True)), None)
    if not target:
        return jsonify({"message": "Lead form not found or already deleted"}), 404
    if len([form for form in previous.get("forms", []) if form.get("enabled", True)]) <= 1:
        return jsonify({"message": "Create another form before deleting the last active form"}), 400

    data = request.get_json(silent=True) or {}
    delete_data = data.get("delete_data") is True
    payload = data.get("customization") if isinstance(data.get("customization"), dict) else deepcopy(previous)
    payload = deepcopy(payload)
    if delete_data:
        payload["forms"] = [form for form in payload.get("forms", []) if form.get("key") != form_key]
    else:
        payload["forms"] = [
            {**form, "enabled": False} if form.get("key") == form_key else form
            for form in payload.get("forms", [])
        ]

    try:
        clean = validate_config(payload, defaults=previous)
        definitions_to_preserve = previous if not delete_data else {
            **previous,
            "forms": [form for form in previous.get("forms", []) if form.get("key") != form_key],
        }
        clean = preserve_definitions(clean, definitions_to_preserve)
    except (ValueError, TypeError, AttributeError) as exc:
        return jsonify({"message": str(exc)}), 400

    clean = sync_managed_options(clean, settings)
    deleted_leads = 0
    if delete_data:
        from routes.leads import delete_lead_records
        leads = Lead.query.filter(Lead.tenant_id == tenant_id, Lead.lead_form_key == form_key).all()
        deleted_leads = delete_lead_records(leads)

    settings.lead_customization_json = json.dumps(clean, separators=(",", ":"), ensure_ascii=False)
    detail = f"Deleted lead form {target.get('name', form_key)}"
    detail += f" and {deleted_leads} associated leads" if delete_data else "; retained existing lead data"
    log_activity(current_user().id, "deleted lead form", "settings", settings.id, detail)
    db.session.commit()
    return jsonify({"configuration": clean, "deleted_leads": deleted_leads, "data_deleted": delete_data})


@bp.post("/lead-customization/restore")
@permission_required("settings", "update")
def restore_lead_customization():
    settings = row()
    if current_user().role != "admin":
        return jsonify({"message": "Only tenant administrators may configure fields and forms"}), 403
    if any(field.get("key", "").startswith("cf_") for form in config_for_tenant(current_tenant_id())["forms"] for field in form["fields"]) or any(config_for_tenant(current_tenant_id()).get("entities", {}).get(entity, {}).get("fields") for entity in ("customers", "tasks")):
        return jsonify({"message": "Disable custom fields instead of restoring defaults; historical definitions must be preserved"}), 400
    if config_for_tenant(current_tenant_id()).get("business_neutral"):
        settings.lead_customization_json = json.dumps(fresh_config())
        db.session.commit()
        return jsonify(fresh_config())
    settings.lead_customization_json = None
    log_activity(current_user().id, "restored lead customization", "settings", settings.id, "Lead customization")
    db.session.commit()
    return jsonify(default_config(settings))


def permission_response():
    rows = RolePermission.query.filter_by(tenant_id=current_tenant_id()).all()
    saved = {(item.role, item.page_key, item.action): bool(item.allowed) for item in rows}
    last_updates = {}
    for item in rows:
        if item.updated_at and (item.role not in last_updates or item.updated_at > last_updates[item.role]):
            last_updates[item.role] = item.updated_at
    user_counts = dict(
        db.session.query(User.role, db.func.count(User.id))
        .filter(User.tenant_id == current_tenant_id())
        .group_by(User.role)
        .all()
    )
    user_counts["staff"] = user_counts.get("staff", 0) + user_counts.get("employee", 0)
    permissions = {}
    roles = role_definitions(include_inactive=True)
    for role in roles:
        role_key = role["key"]
        permissions[role_key] = {}
        allowed_actions = 0
        allowed_pages = 0
        for page in PERMISSION_PAGES:
            page_key = page["key"]
            permissions[role_key][page_key] = {}
            for action in page["actions"]:
                allowed = True if role_key == "admin" else saved.get(
                    (role_key, page_key, action), default_allowed(role_key, page_key, action)
                )
                permissions[role_key][page_key][action] = allowed
                allowed_actions += int(allowed)
            allowed_pages += int(permissions[role_key][page_key].get("view", False))
        role["user_count"] = user_counts.get(role_key, 0)
        role["allowed_pages"] = allowed_pages
        role["allowed_actions"] = allowed_actions
        role["permissions_updated_at"] = last_updates.get(role_key).isoformat() if last_updates.get(role_key) else None
    return {"roles": roles, "pages": PERMISSION_PAGES, "permissions": permissions}


@bp.get("/permissions")
@permission_required("settings", "manage")
def get_permissions():
    return jsonify(permission_response())


def save_role_permissions(role_key, pages):
    role_keys = {role["key"] for role in role_definitions(include_inactive=True)}
    if role_key not in role_keys:
        raise ValueError("Role not found")
    role = Role.query.filter_by(tenant_id=current_tenant_id(), key=role_key).first()
    if role and not role.is_system:
        plan_service.check(db.session.get(Tenant, current_tenant_id()), "feature", "custom_roles")
    user = current_user()
    for page in PERMISSION_PAGES:
        page_key = page["key"]
        incoming = pages.get(page_key) if isinstance(pages, dict) else {}
        incoming = incoming if isinstance(incoming, dict) else {}
        view_allowed = role_key == "admin" or bool(incoming.get("view", False))
        for action in page["actions"]:
            allowed = role_key == "admin" or (view_allowed and bool(incoming.get(action, False)))
            item = RolePermission.query.filter_by(tenant_id=current_tenant_id(), role=role_key, page_key=page_key, action=action).first()
            if not item:
                item = RolePermission(tenant_id=current_tenant_id(), role=role_key, page_key=page_key, action=action)
                db.session.add(item)
            item.allowed = int(allowed)
            item.updated_by = user.id


@bp.put("/permissions/<role_key>")
@permission_required("settings", "manage")
def save_role_permission_set(role_key):
    data = request.get_json() or {}
    try:
        save_role_permissions(role_key, data.get("permissions") or {})
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 404
    except plan_service.PlanLimitError as exc:
        return jsonify({"message": str(exc), "code": exc.code}), 402
    user = current_user()
    log_activity(user.id, "updated role permissions", "role", None, role_key)
    db.session.commit()
    return jsonify(permission_response())


@bp.put("/permissions")
@permission_required("settings", "manage")
def save_permissions():
    data = request.get_json() or {}
    for role_key, pages in (data.get("permissions") or {}).items():
        try:
            save_role_permissions(role_key, pages)
        except ValueError:
            continue
        except plan_service.PlanLimitError as exc:
            db.session.rollback()
            return jsonify({"message": str(exc), "code": exc.code}), 402
    db.session.commit()
    return jsonify(permission_response())


@bp.post("/whatsapp/signup-session")
@admin_required
@permission_required("settings", "update")
def whatsapp_signup_session():
    import secrets
    import hashlib
    import uuid
    from datetime import datetime, timedelta
    from models import OAuthLoginTransaction
    from services.meta_signup_service import ready
    from routes.integrations import _inbound_rate_limited
    if not ready():
        return jsonify({"message": "Guided WhatsApp setup is not available yet. Contact your administrator."}), 503
    if _inbound_rate_limited("wa_signup", str(current_user().id), 10):
        db.session.commit()
        return jsonify({"message": "Please wait a minute before trying again."}), 429
    state = secrets.token_urlsafe(32)
    db.session.add(OAuthLoginTransaction(id=str(uuid.uuid4()), tenant_id=current_tenant_id(),
        provider="whatsapp", state_hash=hashlib.sha256(state.encode()).hexdigest(),
        nonce=str(current_user().id), return_path="/settings", expires_at=datetime.utcnow()+timedelta(minutes=5)))
    db.session.commit()
    response = jsonify({"session": state, "app_id": current_app.config["CRM_META_APP_ID"],
        "config_id": current_app.config["CRM_META_CONFIG_ID"],
        "version": current_app.config.get("WHATSAPP_GRAPH_API_VERSION", "v23.0"), "expires_in": 300})
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/whatsapp/connect")
@admin_required
@permission_required("settings", "update")
def whatsapp_embedded_connect():
    import hashlib
    from datetime import datetime
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy import or_
    from models import Integration, OAuthLoginTransaction, WhatsAppConnection
    from services import meta_signup_service as meta
    from services.integration_crypto import encrypt
    if not meta.ready():
        return jsonify({"message": "Guided WhatsApp setup is not available yet."}), 503
    data = request.get_json(silent=True) or {}
    code, state, waba, phone = (data.get(k) for k in ("code", "session", "waba_id", "phone_number_id"))
    if not all(isinstance(v, str) for v in (code, state, waba, phone)) or not (1 <= len(code) <= 4096 and 20 <= len(state) <= 128) or not all(re.fullmatch(r"[0-9]{1,64}", v) for v in (waba, phone)):
        return jsonify({"message": "The Meta signup response is incomplete. Please connect again."}), 400
    tid = current_tenant_id()
    now = datetime.utcnow()
    consumed = OAuthLoginTransaction.query.filter_by(provider="whatsapp", tenant_id=tid,
        nonce=str(current_user().id), state_hash=hashlib.sha256(state.encode()).hexdigest(), consumed_at=None).filter(
        OAuthLoginTransaction.expires_at > now).update({"consumed_at": now}, synchronize_session=False)
    db.session.commit()
    if not consumed:
        return jsonify({"message": "This connection attempt expired or was already used. Please connect again."}), 409
    try:
        existing = WhatsAppConnection.query.filter_by(tenant_id=tid).first()
        if existing and (existing.waba_id != waba or existing.phone_number_id != phone):
            raise meta.SignupError("A different WhatsApp number is already connected. Contact support before replacing it.", 409)
        conflict = WhatsAppConnection.query.filter(WhatsAppConnection.tenant_id != tid,
            or_(WhatsAppConnection.waba_id == waba, WhatsAppConnection.phone_number_id == phone)).first()
        manual_conflict = Integration.query.filter(Integration.type == "whatsapp", Integration.tenant_id != tid,
            or_(Integration.config["waba_id"].as_string() == waba, Integration.config["sender_number"].as_string() == phone)).first()
        legacy_conflict = CompanySettings.query.filter(CompanySettings.tenant_id != tid,
            CompanySettings.whatsapp_phone_number_id == phone).first()
        if conflict or manual_conflict or legacy_conflict:
            raise meta.SignupError("This WhatsApp account is already linked to another workspace.", 409)
        token, selected = meta.exchange_and_validate(code, waba, phone)
        if not selected.get("display_phone_number"):
            raise meta.SignupError("Meta did not confirm the business phone number.", 502)
        if not existing:
            existing = WhatsAppConnection(tenant_id=tid, waba_id=waba, phone_number_id=phone,
                display_phone_number=selected["display_phone_number"], business_name=selected.get("verified_name", ""))
            db.session.add(existing)
        pending = integration_config("whatsapp")
        same_pending = pending.get("pending_signup_waba") == waba and pending.get("pending_signup_phone") == phone
        reconnect = bool(existing.connected_at) or bool(same_pending and pending.get("pending_registration_complete"))
        db.session.flush()  # Unique database claims prevent concurrent tenant takeovers.
        def save_pin(pin):
            save_integration_config("whatsapp", {"encrypted_registration_pin": encrypt(pin),
                "pending_signup_waba": waba, "pending_signup_phone": phone, "pending_registration_complete": False})
            db.session.commit()  # Preserve PIN/ownership before the external registration.
        def mark_registered():
            save_integration_config("whatsapp", {"pending_registration_complete": True})
            db.session.commit()
        from services.integration_crypto import decrypt
        previous_pin = decrypt(pending["encrypted_registration_pin"]) if same_pending and pending.get("encrypted_registration_pin") else None
        pin = meta.subscribe_and_register(token, waba, phone, reconnect=reconnect,
            registration_pin=previous_pin, save_pin=save_pin, mark_registered=mark_registered)
        updates = {"api_key": token, "api_url": f"https://graph.facebook.com/{current_app.config['WHATSAPP_GRAPH_API_VERSION']}",
            "waba_id": waba, "sender_number": phone, "app_id": current_app.config["CRM_META_APP_ID"],
            "connection_method": "embedded_signup", "token_expires_at": selected.get("token_expires_at", 0), "display_phone_number": selected["display_phone_number"],
            "business_name": selected.get("verified_name", "")}
        if pin: updates["encrypted_registration_pin"] = encrypt(pin)
        save_integration_config("whatsapp", updates)
        existing.connected_at = datetime.utcnow()
        settings = row()
        settings.whatsapp_phone_number_id = phone
        settings.whatsapp_api_token = ""
        log_activity(current_user().id, "connected WhatsApp through Meta", "settings", settings.id, "whatsapp")
        db.session.commit()
        return jsonify(integration_payload(settings))
    except meta.SignupError as exc:
        db.session.rollback()
        return jsonify({"message": str(exc)}), exc.status
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "This WhatsApp account is already being connected. Please try again."}), 409


@bp.get("/whatsapp/webhook")
def whatsapp_webhook_verification():
    import hmac
    token = current_app.config.get("CRM_META_WEBHOOK_VERIFY_TOKEN") or ""
    if token and request.args.get("hub.mode") == "subscribe" and hmac.compare_digest(request.args.get("hub.verify_token", ""), token):
        return request.args.get("hub.challenge", ""), 200, {"Content-Type": "text/plain"}
    return jsonify({"message": "Invalid webhook verification"}), 403


@bp.post("/whatsapp/webhook")
def whatsapp_embedded_webhook():
    import hmac
    import hashlib
    from models import WhatsAppConnection
    from services.campaign_service import process_webhook_payload
    from services.whatsapp_template_status import process_template_status_webhook
    secret = current_app.config.get("CRM_META_APP_SECRET") or ""
    raw = request.get_data()
    signature = request.headers.get("X-Hub-Signature-256", "")
    if not secret or not hmac.compare_digest(signature, "sha256="+hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()):
        return jsonify({"message": "Invalid Meta signature"}), 403
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("entry"), list):
        return jsonify({"message": "Invalid webhook payload"}), 400
    processed = 0
    for entry in payload["entry"]:
        if not isinstance(entry, dict): continue
        connection = WhatsAppConnection.query.filter_by(waba_id=str(entry.get("id") or "")).first()
        if not connection or not connection.connected_at: continue
        changes = []
        for change in entry.get("changes", []):
            if not isinstance(change, dict) or not isinstance(change.get("value"), dict): continue
            incoming_phone = str((change["value"].get("metadata") or {}).get("phone_number_id") or "")
            if change.get("field") == "messages" and incoming_phone != connection.phone_number_id: continue
            changes.append(change)
        scoped = {"entry": [{"id": connection.waba_id, "changes": changes}]}
        processed += process_webhook_payload(scoped, tenant_id=connection.tenant_id)["processed"]
        process_template_status_webhook(scoped, tenant_id=connection.tenant_id)
    return jsonify({"processed": processed})
