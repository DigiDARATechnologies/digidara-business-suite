import json
import uuid
from flask import Blueprint, jsonify, request
from extensions import db
from models import User, WorkflowRule, WorkflowRuleRun
from services.entitlement_service import EntitlementError
from services.usage_meter_service import commit as commit_usage, reserve as reserve_usage
from .utils import current_tenant_id, current_user, log_activity, permission_required, tenant_get_or_404, update_model

bp = Blueprint("workflows", __name__, url_prefix="/api/workflows")
ALLOWED = ["name", "description", "entity_type", "trigger_type", "trigger_config", "conditions", "actions", "is_active"]


def encode_json(value, fallback):
    if value in (None, ""):
        value = fallback
    return json.dumps(value) if isinstance(value, (dict, list)) else value


def normalize(rule, data):
    from services.lead_customization_service import all_entity_fields, config_for_tenant, is_custom_key
    config = config_for_tenant(rule.tenant_id)
    fields = {field["key"]: field for field in all_entity_fields(config)}
    conditions = data.get("conditions", rule.conditions) or {}
    if isinstance(conditions, str):
        conditions = json.loads(conditions)
    for key, value in conditions.items():
        if is_custom_key(key) and (key not in fields or not fields[key].get("active", True)):
            raise ValueError("Workflow condition refers to an unavailable tenant field")
        if key in fields and fields[key]["type"] in {"select", "multiselect"} and is_custom_key(key) and value not in {option["key"] for option in fields[key]["options"] if option["active"]}:
            raise ValueError("Workflow condition requires an active dropdown option")
    actions = data.get("actions", rule.actions) or []
    if isinstance(actions, str):
        actions = json.loads(actions)
    for action in actions:
        if action.get("type") == "set_custom_field":
            field = fields.get(action.get("field"))
            if not field or not is_custom_key(field["key"]) or not field.get("active", True):
                raise ValueError("Workflow action refers to an unavailable tenant field")
            from services.lead_customization_service import validate_custom_values
            definitions = [{**field, "required": False, "condition": None, "visible": True}]
            validate_custom_values({"custom_fields": {field["key"]: action.get("value")}}, {"forms": [{"enabled": True, "fields": definitions}]})
    update_model(rule, data, ALLOWED)
    rule.entity_type = rule.entity_type or "lead"
    rule.trigger_type = rule.trigger_type or "status_changed"
    rule.trigger_config = encode_json(data.get("trigger_config", rule.trigger_config), {"to_status": "any"})
    rule.conditions = encode_json(data.get("conditions", rule.conditions), {})
    rule.actions = encode_json(data.get("actions", rule.actions), [])
    rule.is_active = 1 if data.get("is_active", rule.is_active if rule.id else 1) else 0
    return rule


@bp.get("/")
@permission_required("workflows", "view")
def list_rules():
    rows = WorkflowRule.query.filter(WorkflowRule.tenant_id == current_tenant_id()).order_by(WorkflowRule.created_at.desc()).all()
    return jsonify([row.to_dict() for row in rows])


@bp.post("/")
@permission_required("workflows", "manage")
def create_rule():
    data = request.get_json() or {}
    if not data.get("name"):
        return jsonify({"message": "Rule name is required"}), 400
    try:
        rule = normalize(WorkflowRule(created_by=current_user().id, tenant_id=current_tenant_id()), data)
    except (ValueError, TypeError, AttributeError) as exc:
        return jsonify({"message": str(exc)}), 400
    try:
        usage_transaction = reserve_usage(
            current_tenant_id(), "workflows", 1, "workflow_create",
            f"workflow_create:{request.headers.get('Idempotency-Key') or uuid.uuid4().hex}",
            created_by=current_user().id,
        )
    except EntitlementError as exc:
        db.session.rollback()
        return exc.response()
    db.session.add(rule)
    db.session.flush()
    log_activity(current_user().id, "workflow_rule_created", "workflow_rule", rule.id, rule.name)
    commit_usage(usage_transaction, count_usage=False)
    db.session.commit()
    return jsonify(rule.to_dict()), 201


@bp.put("/<int:id>")
@permission_required("workflows", "manage")
def update_rule(id):
    rule = tenant_get_or_404(WorkflowRule, id)
    data = request.get_json() or {}
    try:
        normalize(rule, data)
    except (ValueError, TypeError, AttributeError) as exc:
        return jsonify({"message": str(exc)}), 400
    log_activity(current_user().id, "workflow_rule_updated", "workflow_rule", rule.id, rule.name)
    db.session.commit()
    return jsonify(rule.to_dict())


@bp.delete("/<int:id>")
@permission_required("workflows", "manage")
def delete_rule(id):
    rule = tenant_get_or_404(WorkflowRule, id)
    name = rule.name
    WorkflowRuleRun.query.filter_by(tenant_id=rule.tenant_id, rule_id=id).delete()
    db.session.delete(rule)
    log_activity(current_user().id, "workflow_rule_deleted", "workflow_rule", id, name)
    db.session.commit()
    return jsonify({"message": "Workflow rule deleted"})


@bp.post("/<int:id>/toggle")
@permission_required("workflows", "manage")
def toggle_rule(id):
    rule = tenant_get_or_404(WorkflowRule, id)
    rule.is_active = 0 if rule.is_active else 1
    log_activity(current_user().id, "workflow_rule_toggled", "workflow_rule", rule.id, rule.name)
    db.session.commit()
    return jsonify(rule.to_dict())


@bp.get("/<int:id>/runs")
@permission_required("workflows", "view")
def rule_runs(id):
    rule = tenant_get_or_404(WorkflowRule, id)
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))
    rows = WorkflowRuleRun.query.filter_by(tenant_id=rule.tenant_id, rule_id=id).order_by(WorkflowRuleRun.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({"items": [row.to_dict() for row in rows.items], "total": rows.total, "page": page})


@bp.get("/assignable-users")
@permission_required("workflows", "view")
def assignable_users():
    users = User.query.filter_by(tenant_id=current_tenant_id(), is_active=1).order_by(User.name).all()
    return jsonify([u.to_dict() for u in users])
