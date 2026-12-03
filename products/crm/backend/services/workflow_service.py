import json
from extensions import db
from models import MessageLog, Tenant, User, WorkflowRule, WorkflowRuleRun
from routes.utils import log_activity
from services.email_service import send_email
from services.notification_service import notify_user_and_admins
from services import plan_service
from services.whatsapp_service import send_whatsapp
from services.communication_email_service import send_communication_email_copy


def load_json(value, fallback):
    if not value:
        return fallback
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


def message_status(result):
    if result.get("ok"):
        return "sent"
    if result.get("skipped"):
        return "skipped"
    return "failed"


def render_template(template, lead):
    values = lead.to_dict()
    text = template or ""
    for key, value in values.items():
        text = text.replace("{" + key + "}", "" if value is None else str(value))
    return text


def trigger_matches(rule, old_status, new_status):
    config = load_json(rule.trigger_config, {})
    to_status = config.get("to_status", "any")
    return old_status != new_status and (to_status in ("", "any", None) or to_status == new_status)


def conditions_match(lead, conditions):
    for field, expected in (conditions or {}).items():
        actual = lead.to_dict().get(field)
        if isinstance(expected, str) and expected.startswith("contains:"):
            needle = expected.split(":", 1)[1].lower()
            if needle not in str(actual or "").lower():
                return False
        elif isinstance(actual, list) and expected not in actual:
            return False
        elif not isinstance(actual, list) and str(actual if actual is not None else "") != str(expected):
            return False
    return True


def notification_user(action, lead):
    target = action.get("target", "assignee")
    if target == "specific_user":
        return User.query.filter_by(id=action.get("user_id"), tenant_id=lead.tenant_id).first()
    if lead.assigned_to:
        return User.query.filter_by(id=lead.assigned_to, tenant_id=lead.tenant_id).first()
    return None


def execute_action(action, lead, actor_user):
    action_type = action.get("type")
    if action_type == "set_custom_field":
        from services.lead_customization_service import apply_custom_values, config_for_tenant, validate_manual_lead
        data = {"custom_fields": {action.get("field"): action.get("value")}}
        validate_manual_lead(data, config_for_tenant(lead.tenant_id), existing=lead)
        apply_custom_values(lead, data)
        return "Custom field updated"
    if action_type == "assign_to_user":
        user = User.query.filter_by(id=action.get("user_id"), tenant_id=lead.tenant_id).first()
        if not user or not user.is_active:
            raise ValueError("Assign action user_id is invalid")
        lead.assigned_to = user.id
        return f"Assigned to {user.name}"

    if action_type == "create_notification":
        user = notification_user(action, lead)
        if not user:
            raise ValueError("Notification target user is invalid")
        title = render_template(action.get("title") or "Workflow notification", lead)
        body = render_template(action.get("body") or f"Lead {lead.name} matched a workflow rule.", lead)
        notify_user_and_admins(user.id, lead.tenant_id, "workflow", title, body)
        return f"Notification created for {user.name}"

    if action_type == "send_whatsapp":
        body = render_template(action.get("template") or "", lead)
        if not body.strip():
            raise ValueError("WhatsApp message is required")
        target = action.get("target") or "lead"
        if target == "assignee":
            recipient = notification_user({"target": "assignee"}, lead)
            if not recipient or not recipient.is_active:
                raise ValueError("Assigned employee is unavailable")
            recipient_type, recipient_id = "employee", recipient.id
            recipient_name, recipient_phone, recipient_email = recipient.name, recipient.phone, recipient.email
        else:
            recipient_type, recipient_id = "lead", lead.id
            recipient_name, recipient_phone, recipient_email = lead.name, lead.phone, lead.email
        result = send_whatsapp(recipient_phone, body, tenant_id=lead.tenant_id)
        db.session.add(MessageLog(
            recipient_type=recipient_type,
            recipient_id=recipient_id,
            recipient_name=recipient_name,
            recipient_phone=result.get("recipient_phone"),
            channel="WhatsApp",
            message_body=body,
            template_used="Workflow automation",
            status=message_status(result),
            tenant_id=lead.tenant_id,
        ))
        send_communication_email_copy(
            recipient_email=recipient_email,
            subject="Workflow update from Digidara Technologies",
            body=body,
            tenant_id=lead.tenant_id,
            recipient_type=recipient_type,
            recipient_id=recipient_id,
            recipient_name=recipient_name,
            template_used="Workflow automation email copy",
        )
        if not result.get("ok"):
            raise ValueError(result.get("error") or "WhatsApp send failed")
        return f"WhatsApp sent to {recipient_name}"

    if action_type == "send_email":
        subject = render_template(action.get("subject") or "DigiDARA AI Powered CRM update", lead)
        body = render_template(action.get("template") or "", lead)
        result = send_email(lead.email, subject, f"<p>{body}</p>")
        db.session.add(MessageLog(
            recipient_type="lead",
            recipient_id=lead.id,
            recipient_name=lead.name,
            channel="Email",
            message_body=body,
            template_used="Workflow automation",
            status=message_status(result),
            tenant_id=lead.tenant_id,
        ))
        if not result.get("ok") and not result.get("skipped"):
            raise ValueError(result.get("error") or "Email send failed")
        return f"Email {message_status(result)}"

    raise ValueError(f"Unsupported workflow action: {action_type}")


def record_run(rule, lead, status, detail):
    db.session.add(WorkflowRuleRun(
        rule_id=rule.id,
        entity_type="lead",
        entity_id=lead.id,
        status=status,
        detail=detail,
        tenant_id=rule.tenant_id,
    ))


def run_lead_workflows(lead, old_status, new_status, actor_user):
    tenant = db.session.get(Tenant, lead.tenant_id)
    if tenant is None or not plan_service.available(tenant, "workflows"):
        return
    rules = WorkflowRule.query.filter_by(
        tenant_id=lead.tenant_id,
        entity_type="lead",
        trigger_type="status_changed",
        is_active=1,
    ).all()
    matching = [rule for rule in rules if trigger_matches(rule, old_status, new_status)]
    if not matching:
        return

    for rule in matching:
        try:
            conditions = load_json(rule.conditions, {})
            if not conditions_match(lead, conditions):
                record_run(rule, lead, "skipped", "Conditions did not match")
                continue
            details = []
            for action in load_json(rule.actions, []):
                details.append(execute_action(action, lead, actor_user))
            detail = "; ".join(details) or "No actions configured"
            record_run(rule, lead, "success", detail)
            log_activity(
                actor_user.id if actor_user else None,
                "workflow_rule_executed",
                "lead",
                lead.id,
                lead.name,
                json.dumps({"rule_id": rule.id, "rule_name": rule.name, "detail": detail}),
            )
        except Exception as exc:
            record_run(rule, lead, "error", str(exc))
