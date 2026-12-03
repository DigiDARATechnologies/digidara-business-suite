"""Server-owned CRM tools available to the AI assistant.

The language model may choose a tool and propose arguments, but it never receives
database or SQL access.  Every mutation is validated, tenant scoped, permission
checked again at execution time, and recorded by the caller in AIActionLog.
"""
import json
import secrets
from dataclasses import dataclass
from datetime import datetime

from extensions import db
from models import Campaign, CompanySettings, Customer, Lead, MessageLog, Role, Task, User, WorkflowRule
from permissions import has_permission
from routes.utils import parse_date, parse_datetime


class ToolError(ValueError):
    pass


def _normalize_employee_active_flag(changes):
    if "is_active" not in changes:
        return False
    value = changes["is_active"]
    if type(value) not in (bool, int) or value not in (0, 1):
        raise ToolError("is_active must be true or false.")
    changes["is_active"] = 1 if value else 0
    return changes["is_active"] == 0


@dataclass(frozen=True)
class ToolSpec:
    page: str
    action: str
    risk: str
    target_type: str
    allowed: tuple[str, ...]
    required: tuple[str, ...] = ()
    admin_only: bool = False


TOOL_REGISTRY = {
    "lead_create": ToolSpec("leads", "create", "medium", "lead", ("name", "phone", "email", "company", "service", "lead_category", "qualification", "program_duration", "course_name", "internship_name", "business_name", "business_requirement", "source", "tag", "status", "deal_value", "probability", "expected_close_date", "lost_reason", "lost_reason_detail", "assigned_to", "notes", "city", "destination", "travel_date", "marketing_opt_in", "marketing_opt_in_source", "whatsapp_opt_in", "opted_out", "opted_out_reason"), ("name", "phone")),
    "lead_update": ToolSpec("leads", "update", "medium", "lead", ("name", "phone", "email", "company", "service", "lead_category", "qualification", "program_duration", "course_name", "internship_name", "business_name", "business_requirement", "source", "tag", "status", "deal_value", "probability", "expected_close_date", "lost_reason", "lost_reason_detail", "assigned_to", "notes", "city", "destination", "travel_date", "marketing_opt_in", "marketing_opt_in_source", "whatsapp_opt_in", "opted_out", "opted_out_reason")),
    "lead_delete": ToolSpec("leads", "delete", "high", "lead", ()),
    "lead_assign": ToolSpec("leads", "assign", "medium", "lead", ("assigned_to",), ("assigned_to",)),
    "lead_classify": ToolSpec("leads", "classify", "low", "lead", ()),
    "lead_convert_to_customer": ToolSpec("leads", "convert", "high", "lead", ()),
    "customer_create": ToolSpec("customers", "create", "medium", "customer", ("lead_id",), ("lead_id",)),
    "customer_update": ToolSpec("customers", "update", "medium", "customer", ("name", "phone", "email", "company", "service", "value", "status", "assigned_to", "last_contact", "notes", "rating")),
    "customer_delete": ToolSpec("customers", "delete", "high", "customer", ()),
    "task_create": ToolSpec("tasks", "create", "low", "task", ("title", "notes", "related_type", "related_id", "related_name", "assigned_to", "priority", "status", "due_date", "reminder_at", "recurrence_rule", "dependency_task_id", "meeting_start", "meeting_end", "meeting_location"), ("title",)),
    "task_update": ToolSpec("tasks", "update", "low", "task", ("title", "notes", "related_type", "related_id", "related_name", "assigned_to", "priority", "status", "due_date", "reminder_at", "recurrence_rule", "dependency_task_id", "meeting_start", "meeting_end", "meeting_location")),
    "task_assign": ToolSpec("tasks", "assign", "medium", "task", ("assigned_to",), ("assigned_to",)),
    "task_complete": ToolSpec("tasks", "complete", "medium", "task", ()),
    "task_delete": ToolSpec("tasks", "delete", "high", "task", ()),
    "meeting_schedule": ToolSpec("calendar", "schedule", "medium", "task", ("title", "notes", "assigned_to", "meeting_start", "meeting_end", "meeting_location"), ("title", "meeting_start")),
    "campaign_create": ToolSpec("campaigns", "create", "medium", "campaign", ("name", "audience", "message_body", "template_name", "template_language", "audience_type", "audience_filter"), ("name",)),
    "campaign_update": ToolSpec("campaigns", "update", "medium", "campaign", ("name", "audience", "message_body", "template_name", "template_language", "audience_type", "audience_filter")),
    "campaign_schedule": ToolSpec("campaigns", "schedule", "high", "campaign", ("scheduled_at",), ("scheduled_at",)),
    "campaign_pause": ToolSpec("campaigns", "pause", "medium", "campaign", ()),
    "campaign_cancel": ToolSpec("campaigns", "cancel", "high", "campaign", ()),
    "campaign_send": ToolSpec("campaigns", "send", "critical", "campaign", ()),
    "whatsapp_send": ToolSpec("communication", "send", "critical", "lead", ("message",), ("message",)),
    "workflow_create": ToolSpec("workflows", "manage", "medium", "workflow", ("name", "description", "entity_type", "trigger_type", "trigger_config", "conditions", "actions", "is_active"), ("name", "actions")),
    "workflow_update": ToolSpec("workflows", "manage", "medium", "workflow", ("name", "description", "entity_type", "trigger_type", "trigger_config", "conditions", "actions")),
    "workflow_enable": ToolSpec("workflows", "manage", "medium", "workflow", ()),
    "workflow_disable": ToolSpec("workflows", "manage", "medium", "workflow", ()),
    "workflow_delete": ToolSpec("workflows", "manage", "high", "workflow", ()),
    "employee_create": ToolSpec("employees", "create", "high", "employee", ("name", "phone", "email", "branch", "department", "role"), ("name", "phone", "email", "branch", "department", "role"), True),
    "employee_update": ToolSpec("employees", "update", "high", "employee", ("name", "phone", "branch", "department", "role", "is_active"), admin_only=True),
    "employee_deactivate": ToolSpec("employees", "update", "high", "employee", (), admin_only=True),
    "settings_update": ToolSpec("settings", "update", "high", "settings", ("company_name", "tagline", "about_crm", "website", "email", "phone", "city", "gst_number", "primary_color", "google_review_url"), admin_only=True),
}

READ_TOOLS = ("lead_search", "lead_get", "customer_search", "customer_get", "task_search", "campaign_search", "workflow_search", "employee_search", "settings_get")

# Keep the existing guarded tools; add a validated nested custom-values object.
from dataclasses import replace
for _tool in ("lead_create", "lead_update", "customer_update", "task_create", "task_update"):
    TOOL_REGISTRY[_tool] = replace(TOOL_REGISTRY[_tool], allowed=TOOL_REGISTRY[_tool].allowed + ("custom_fields", "lead_form_key") if _tool.startswith("lead_") else TOOL_REGISTRY[_tool].allowed + ("custom_fields",))
TOOL_REGISTRY["lead_convert_to_customer"] = replace(TOOL_REGISTRY["lead_convert_to_customer"], allowed=("custom_fields",))
TOOL_REGISTRY["customer_create"] = replace(TOOL_REGISTRY["customer_create"], allowed=("lead_id", "custom_fields"))


def tenant_field_catalog(tenant_id):
    from services.lead_customization_service import config_for_tenant
    config = config_for_tenant(tenant_id)
    return {"business_neutral": config.get("business_neutral", False), "lead_forms": config["forms"], "entities": config.get("entities", {}), "sources": config["sources"], "stages": config["statuses"], "instruction": "Use only configured field identifiers and active option identifiers inside custom_fields. Never invent fields or choices. Ask for missing applicable required values. Preserve archived values; do not select disabled options."}


def capability_payload(user):
    tools = []
    for name in READ_TOOLS:
        page = "leads" if name.startswith("lead") else "customers" if name.startswith("customer") else "tasks" if name.startswith("task") else "campaigns" if name.startswith("campaign") else "workflows" if name.startswith("workflow") else "employees" if name.startswith("employee") else "settings"
        if has_permission(user, page, "view"):
            tools.append({"name": name, "mode": "read", "risk_level": "none", "requires_confirmation": False})
    for name, spec in TOOL_REGISTRY.items():
        if (not spec.admin_only or user.role == "admin") and has_permission(user, spec.page, spec.action):
            tools.append({"name": name, "mode": "write", "risk_level": spec.risk, "requires_confirmation": True})
    return tools


def validate_proposal(tool, raw_changes, user):
    spec = TOOL_REGISTRY.get(tool)
    if not spec:
        raise ToolError("That action is not available to the CRM assistant.")
    if spec.admin_only and user.role != "admin":
        raise PermissionError("Administrator access is required for this action.")
    if not has_permission(user, spec.page, spec.action):
        raise PermissionError(f"You do not have permission to {spec.action} {spec.page}.")
    raw_changes = raw_changes or {}
    if tool in {"lead_create", "lead_update"} and str(raw_changes.get("status") or "").lower() == "won":
        raise ToolError("Changing a lead to won through a general update is not supported. Use lead conversion instead.")
    if "assigned_to" in raw_changes:
        assignment_page = "leads" if tool.startswith("lead_") else "tasks" if tool.startswith("task_") else None
        if assignment_page and not has_permission(user, assignment_page, "assign"):
            raise PermissionError(f"You do not have permission to assign {assignment_page}.")
    changes = {key: value for key, value in raw_changes.items() if key in spec.allowed}
    missing = [key for key in spec.required if changes.get(key) in (None, "")]
    if missing:
        raise ToolError("Please provide: " + ", ".join(missing) + ".")
    return spec, changes


def _record(model, tenant_id, record_id):
    row = model.query.filter(model.id == record_id, model.tenant_id == tenant_id).first()
    if not row:
        raise ToolError("The requested CRM record is unavailable in your tenant.")
    return row


def _staff_scope(row, user, field="assigned_to"):
    if user.role != "admin" and getattr(row, field, None) != user.id:
        raise ToolError("The requested record is outside your assigned scope.")


def _reserve_capacity(tenant_id, resource_key, quantity, operation, action, user_id):
    from services.entitlement_service import EntitlementError
    from services.usage_meter_service import reserve

    try:
        return reserve(
            tenant_id, resource_key, quantity, operation,
            f"ai-action:{action.id}:{resource_key}:{operation}",
            created_by=user_id, metadata={"ai_action_id": action.id, "tool": action.tool},
        )
    except EntitlementError as exc:
        raise ToolError(f"{exc.code}: {exc}") from exc


def _commit_capacity(transaction):
    from services.usage_meter_service import commit

    commit(transaction, count_usage=False)


def execute_action(action, user, tenant_id):
    """Execute one already-confirmed action. Caller owns commit/rollback and audit status."""
    spec, changes = validate_proposal(action.tool, json.loads(action.payload or "{}"), user)
    tool, record_id = action.tool, action.target_id

    if tool == "task_create" or tool == "meeting_schedule":
        from services.lead_customization_service import apply_custom_values, config_for_tenant, validate_custom_values
        validate_custom_values(changes, config_for_tenant(tenant_id), "tasks")
        task = Task(tenant_id=tenant_id, created_by=user.id)
        apply_custom_values(task, {"custom_fields": changes["custom_fields"]})
        _apply(task, changes)
        task.assigned_to = int(changes.get("assigned_to") or user.id)
        _ensure_user(task.assigned_to, tenant_id)
        _validate_task_relations(task, tenant_id)
        _task_dates(task, changes)
        db.session.add(task); db.session.flush()
        from routes.tasks import notify_assignment
        notify_assignment(task, user)
        return task
    if tool.startswith("task_"):
        task = _record(Task, tenant_id, record_id); _staff_scope(task, user)
        old_assignee = task.assigned_to
        if tool == "task_delete": db.session.delete(task); return None
        if tool == "task_complete":
            if task.dependency_task and task.dependency_task.status != "done": raise ToolError(f"Complete dependency first: {task.dependency_task.title}")
            task.status, task.completed_at = "done", datetime.utcnow()
        else:
            from services.lead_customization_service import apply_custom_values, config_for_tenant, validate_custom_values
            validate_custom_values(changes, config_for_tenant(tenant_id), "tasks", existing=task)
            apply_custom_values(task, {"custom_fields": changes["custom_fields"]})
            if "assigned_to" in changes: _ensure_user(int(changes["assigned_to"]), tenant_id)
            _apply(task, changes); _task_dates(task, changes); _validate_task_relations(task, tenant_id)
            if task.assigned_to and task.assigned_to != old_assignee:
                from routes.tasks import notify_assignment
                notify_assignment(task, user)
        return task

    if tool == "lead_create":
        from services.lead_customization_service import apply_custom_values, config_for_tenant, validate_manual_lead
        config = config_for_tenant(tenant_id)
        form = validate_manual_lead(changes, config)
        changes["lead_form_key"] = form["key"]
        changes["lead_category"] = form["kind"]
        lead = Lead(tenant_id=tenant_id, service=changes.get("service") or changes.get("course_name") or changes.get("internship_name") or changes.get("business_requirement") or "General enquiry")
        apply_custom_values(lead, changes)
        _apply(lead, changes); lead.assigned_to = int(changes.get("assigned_to") or user.id); _ensure_user(lead.assigned_to, tenant_id)
        from routes.leads import normalize_consent, normalize_lead
        normalize_lead(lead); normalize_consent(lead, changes, user.id)
        if "phone" in changes or "email" in changes:
            from services.lead_identity_service import ensure_unique_lead_identity
            ensure_unique_lead_identity(lead)
        for key in ("expected_close_date", "travel_date"):
            if key in changes: setattr(lead, key, parse_date(changes[key]) if changes[key] else None)
        capacity = _reserve_capacity(tenant_id, "records", 1, "lead_create", action, user.id)
        db.session.add(lead); db.session.flush(); _commit_capacity(capacity); return lead
    if tool.startswith("lead_"):
        lead = _record(Lead, tenant_id, record_id); _staff_scope(lead, user)
        if tool == "lead_delete":
            from routes.leads import delete_lead_records
            delete_lead_records([lead]); return None
        if tool == "lead_assign": _ensure_user(int(changes["assigned_to"]), tenant_id)
        if tool == "lead_classify":
            from services.lead_scoring_service import score_and_apply_lead
            score_and_apply_lead(lead, meter_usage=False); return lead
        if tool == "lead_convert_to_customer":
            from routes.leads import customer_conversion_data
            customer_conversion_data(lead, changes.get("custom_fields"))
            lead.status, lead.probability = "won", 100
            from routes.leads import convert_won_lead_to_customer
            existing_customer = Customer.query.filter_by(tenant_id=tenant_id, lead_id=lead.id).first()
            capacity = None if existing_customer else _reserve_capacity(tenant_id, "records", 1, "lead_conversion", action, user.id)
            customer = convert_won_lead_to_customer(lead, changes.get("custom_fields"))
            if capacity is not None: _commit_capacity(capacity)
            db.session.flush(); return customer
        from routes.leads import normalize_consent, normalize_lead
        from services.lead_scoring_service import lead_scoring_signature, rescore_if_changed
        from services.lead_customization_service import apply_custom_values, config_for_tenant, validate_manual_lead
        validate_manual_lead(changes, config_for_tenant(tenant_id), existing=lead)
        apply_custom_values(lead, changes)
        previous_signature = lead_scoring_signature(lead)
        old_assignee = lead.assigned_to
        _apply(lead, changes); normalize_lead(lead); normalize_consent(lead, changes, user.id)
        if "phone" in changes or "email" in changes:
            from services.lead_identity_service import ensure_unique_lead_identity
            ensure_unique_lead_identity(lead)
        for key in ("expected_close_date", "travel_date"):
            if key in changes: setattr(lead, key, parse_date(changes[key]) if changes[key] else None)
        # The confirmed action has its own Business credit charge. Rescoring is
        # an internal consequence and must not create a second charge.
        rescore_if_changed(lead, previous_signature, meter_usage=False)
        if tool == "lead_assign" and old_assignee != lead.assigned_to:
            from services.lead_assignment_service import send_lead_assignment_notification
            send_lead_assignment_notification(lead, _ensure_user(int(lead.assigned_to), tenant_id))
        return lead

    if tool == "customer_create":
        lead = _record(Lead, tenant_id, int(changes["lead_id"])); _staff_scope(lead, user)
        if lead.status != "won": raise ToolError("The lead must be won before creating a customer.")
        customer = Customer.query.filter_by(tenant_id=tenant_id, lead_id=lead.id).first()
        from services.lead_customization_service import apply_custom_values, config_for_tenant, validate_custom_values
        validate_custom_values(changes, config_for_tenant(tenant_id), "customers", existing=customer)
        if not customer:
            capacity = _reserve_capacity(tenant_id, "records", 1, "customer_create", action, user.id)
            customer = Customer(tenant_id=tenant_id, lead_id=lead.id, name=lead.name, phone=lead.phone, email=lead.email, company=lead.company, service=lead.service, value=lead.deal_value or 0, assigned_to=lead.assigned_to, notes=lead.notes)
            db.session.add(customer); db.session.flush(); _commit_capacity(capacity)
        apply_custom_values(customer, {"custom_fields": changes["custom_fields"]})
        return customer
    if tool.startswith("customer_"):
        customer = _record(Customer, tenant_id, record_id); _staff_scope(customer, user)
        if tool == "customer_delete": db.session.delete(customer); return None
        from services.lead_customization_service import apply_custom_values, config_for_tenant, validate_custom_values
        validate_custom_values(changes, config_for_tenant(tenant_id), "customers", existing=customer)
        apply_custom_values(customer, {"custom_fields": changes["custom_fields"]})
        from routes.customers import validate_customer_references
        reference_error = validate_customer_references(changes, tenant_id)
        if reference_error: raise ToolError(reference_error)
        _apply(customer, changes)
        if "last_contact" in changes: customer.last_contact = parse_date(changes["last_contact"]) if changes["last_contact"] else None
        from routes.customers import normalize_rating
        normalize_rating(customer)
        return customer

    if tool == "campaign_create":
        campaign = Campaign(tenant_id=tenant_id, agency_id=2, created_by=user.id, name=changes["name"], channel="WhatsApp", audience=changes.get("audience") or "All leads", message_body=changes.get("message_body") or "", status="draft")
        _apply(campaign, changes); db.session.add(campaign); db.session.flush(); return campaign
    if tool.startswith("campaign_"):
        campaign = _record(Campaign, tenant_id, record_id)
        if user.role != "admin" and campaign.created_by != user.id: raise ToolError("The campaign is outside your scope.")
        if tool == "campaign_pause":
            if campaign.status not in {"queued", "sending", "scheduled"}: raise ToolError("Only active campaigns can be paused.")
            campaign.status, campaign.paused_at = "paused", datetime.utcnow()
        elif tool == "campaign_cancel":
            if campaign.status in {"completed", "sent", "cancelled"}: raise ToolError("This campaign can no longer be cancelled.")
            campaign.status, campaign.cancelled_at = "cancelled", datetime.utcnow()
        elif tool == "campaign_schedule":
            scheduled_at = parse_datetime(changes["scheduled_at"])
            if not scheduled_at or scheduled_at <= datetime.utcnow(): raise ToolError("Choose a future campaign schedule date and time.")
            from routes.campaigns import snapshot_campaign, validate_campaign
            errors, _ = validate_campaign(campaign)
            if errors: raise ToolError("Campaign validation failed: " + "; ".join(errors))
            snapshot_campaign(campaign, user); campaign.status, campaign.scheduled_at = "scheduled", scheduled_at
        elif tool == "campaign_send":
            if campaign.status in {"queued", "sending", "completed", "sent"}:
                raise ToolError("Campaign has already been launched. Create a new campaign to send again.")
            from routes.campaigns import snapshot_campaign, validate_campaign
            errors, _ = validate_campaign(campaign)
            if errors: raise ToolError("Campaign validation failed: " + "; ".join(errors))
            snapshot_campaign(campaign, user); campaign.status, campaign.started_at = "queued", datetime.utcnow()
        else: _apply(campaign, changes)
        return campaign

    if tool == "workflow_create":
        capacity = _reserve_capacity(tenant_id, "workflows", 1, "workflow_create", action, user.id)
        rule = WorkflowRule(tenant_id=tenant_id, created_by=user.id, name=changes["name"], entity_type=changes.get("entity_type") or "lead", trigger_type=changes.get("trigger_type") or "status_changed", actions=_json(changes.get("actions") or []), trigger_config=_json(changes.get("trigger_config") or {}), conditions=_json(changes.get("conditions") or {}), is_active=1 if changes.get("is_active", True) else 0)
        from routes.workflows import normalize
        normalize(rule, changes)
        db.session.add(rule); db.session.flush(); _commit_capacity(capacity); return rule
    if tool.startswith("workflow_"):
        rule = _record(WorkflowRule, tenant_id, record_id)
        if user.role != "admin" and rule.created_by != user.id:
            raise ToolError("The workflow is outside your scope.")
        if tool == "workflow_delete":
            from models import WorkflowRuleRun
            WorkflowRuleRun.query.filter_by(tenant_id=tenant_id, rule_id=rule.id).delete()
            db.session.delete(rule); return None
        if tool == "workflow_enable": rule.is_active = 1
        elif tool == "workflow_disable": rule.is_active = 0
        else:
            from routes.workflows import normalize
            normalize(rule, changes)
        return rule

    if tool == "employee_create":
        email = str(changes["email"]).strip().lower()
        if User.query.filter_by(tenant_id=tenant_id, email=email).first(): raise ToolError("An employee with that email already exists.")
        role_key = str(changes.get("role") or "staff").lower()
        if role_key not in {"admin", "staff"} and not Role.query.filter_by(tenant_id=tenant_id, key=role_key, is_active=1).first(): raise ToolError("Choose an active CRM role.")
        from services.account_capacity_service import require_employee_slot, require_role_assignment
        from services.entitlement_service import EntitlementError
        try:
            require_role_assignment(tenant_id, role_key)
            require_employee_slot(tenant_id)
        except EntitlementError as exc:
            raise ToolError(f"{exc.code}: {exc}") from exc
        employee = User(tenant_id=tenant_id, name=changes["name"], email=email, phone=changes.get("phone"), branch=changes.get("branch"), department=changes.get("department"), role=changes.get("role") or "staff", avatar_initials="".join(x[0] for x in changes["name"].split()[:2]).upper())
        temporary_password = secrets.token_urlsafe(12)
        employee.login_id = email.split("@")[0]; employee.set_password(temporary_password); db.session.add(employee); db.session.flush()
        employee._ai_temporary_password = temporary_password
        return employee
    if tool.startswith("employee_"):
        employee = _record(User, tenant_id, record_id)
        deactivates_employee = tool == "employee_deactivate" or _normalize_employee_active_flag(changes)
        if employee.is_primary_admin and (deactivates_employee or changes.get("role", "admin") != "admin"):
            raise ToolError("The primary Admin cannot be deactivated or assigned another role.")
        if employee.id == user.id and (deactivates_employee or ("role" in changes and changes["role"] != employee.role)):
            raise ToolError("You cannot deactivate or change your own role.")
        removes_admin = employee.role == "admin" and (deactivates_employee or changes.get("role", "admin") != "admin")
        if removes_admin and User.query.filter_by(tenant_id=tenant_id, role="admin", is_active=1).count() <= 1:
            raise ToolError("At least one active administrator is required.")
        from services.account_capacity_service import require_employee_slot, require_role_assignment
        from services.entitlement_service import EntitlementError
        try:
            if not employee.is_active and changes.get("is_active") == 1:
                require_employee_slot(tenant_id, exclude_user_id=employee.id)
            if "role" in changes:
                require_role_assignment(tenant_id, changes["role"], user=employee)
        except EntitlementError as exc:
            raise ToolError(f"{exc.code}: {exc}") from exc
        if tool == "employee_deactivate": employee.is_active = 0
        else: _apply(employee, changes)
        if not employee.is_active:
            from models import AuthSession
            AuthSession.query.filter_by(user_id=employee.id, revoked_at=None).update(
                {"revoked_at": datetime.utcnow(), "revoke_reason": "employee_deactivated"}, synchronize_session=False,
            )
        return employee
    if tool == "settings_update":
        settings = CompanySettings.query.filter_by(tenant_id=tenant_id).first()
        if not settings: settings = CompanySettings(tenant_id=tenant_id); db.session.add(settings)
        _apply(settings, changes); db.session.flush(); return settings
    if tool == "whatsapp_send":
        lead = _record(Lead, tenant_id, record_id); _staff_scope(lead, user)
        if lead.opted_out or not (lead.whatsapp_opt_in or lead.marketing_opt_in):
            raise ToolError("WhatsApp consent is missing or this contact opted out.")
        from services.whatsapp_service import send_whatsapp
        from services.communication_email_service import send_communication_email_copy
        message = str(changes["message"]).strip()
        result = send_whatsapp(lead.phone, message, tenant_id=tenant_id)
        status = "sent" if result.get("ok") else "skipped" if result.get("skipped") else "failed"
        db.session.add(MessageLog(tenant_id=tenant_id, recipient_type="lead", recipient_id=lead.id, recipient_name=lead.name, channel="WhatsApp", message_body=message, template_used="AI assistant", status=status))
        send_communication_email_copy(
            recipient_email=lead.email,
            subject="Message from Digidara Technologies",
            body=message,
            tenant_id=tenant_id,
            recipient_type="lead",
            recipient_id=lead.id,
            recipient_name=lead.name,
            template_used="AI assistant email copy",
        )
        if not result.get("ok"): raise ToolError(result.get("error") or "WhatsApp delivery failed.")
        return lead
    raise ToolError("This CRM action is not implemented.")


def _apply(row, changes):
    for key, value in changes.items():
        if key not in {"password", "custom_fields"}: setattr(row, key, value)


def _task_dates(task, changes):
    if "due_date" in changes: task.due_date = parse_date(changes["due_date"]) if changes["due_date"] else None
    for key in ("reminder_at", "meeting_start", "meeting_end"):
        if key in changes: setattr(task, key, parse_datetime(changes[key]) if changes[key] else None)


def _validate_task_relations(task, tenant_id):
    if not task.related_id:
        return
    model = {"lead": Lead, "customer": Customer}.get(str(task.related_type or "").lower())
    if not model or not model.query.filter_by(id=task.related_id, tenant_id=tenant_id).first():
        raise ToolError("The linked lead or customer is unavailable in this tenant.")


def _ensure_user(user_id, tenant_id):
    employee = User.query.filter_by(id=user_id, tenant_id=tenant_id, is_active=1).first()
    if not employee: raise ToolError("Choose an active employee in this tenant.")
    return employee


def _json(value):
    return json.dumps(value) if isinstance(value, (dict, list)) else value
