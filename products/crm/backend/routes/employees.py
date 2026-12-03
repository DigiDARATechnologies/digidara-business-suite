import re
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import (
    AIActionLog, AIFollowUpHistory, AIFollowUpTemplate, AIInteraction, ActivityLog, AuthSession,
    Batch, Campaign, CommunicationSummary, CrmPaymentPageIntent, Customer, CustomerDocument,
    CustomerNote, InboundWebhook, IntegrationConnectCode, Lead, LoginOtpChallenge, MeetingInvite,
    MessageLog, Notification, Role, RolePermission, SavedView, Task, Tenant, User, UserIdentity,
    WhatsAppTemplate, WhatsAppTemplateAudit, WhatsAppTemplateMedia, WorkflowRule,
)
from permissions import PERMISSION_PAGES, default_allowed, permission_role, serialize_permissions
from services.notification_service import notify_user_and_admins
from services import plan_service
from services.account_capacity_service import capacity_snapshot, require_employee_slot, require_role_assignment
from services.entitlement_service import EntitlementError
from services.password_policy import password_policy_error
from schemas import EmployeeCreateRequest
from security import validate_json
from .utils import admin_required, current_tenant_id, current_user, permission_required, tenant_get_or_404, update_model, validate_profile_image

bp = Blueprint("employees", __name__, url_prefix="/api/employees")


def make_login_id(name, email):
    base = (email or "").split("@")[0] or (name or "")
    base = "".join(ch.lower() for ch in base if ch.isalnum())[:24] or "employee"
    candidate, suffix = base, 2
    while User.query.filter_by(tenant_id=current_tenant_id(), login_id=candidate).first():
        candidate, suffix = f"{base}{suffix}", suffix + 1
    return candidate


def normalize_active_flag(data):
    """Normalize the JSON active flag before applying security checks."""
    if "is_active" not in data:
        return None
    value = data["is_active"]
    if type(value) not in (bool, int) or value not in (0, 1):
        return jsonify({"message": "is_active must be true or false."}), 400
    data["is_active"] = 1 if value else 0
    return None


def role_key(label):
    key = re.sub(r"[^a-z0-9]+", "_", (label or "").strip().lower()).strip("_")[:30]
    return key


def role_for(value, active_only=True):
    key = permission_role(value)
    query = Role.query.filter_by(tenant_id=current_tenant_id(), key=key)
    if active_only:
        query = query.filter_by(is_active=1)
    return query.first()


def employee_dict(user):
    data = user.to_dict()
    role = role_for(user.role, active_only=False)
    data["role_key"] = role.key if role else permission_role(user.role)
    data["role_label"] = role.label if role else ("Administrator" if user.role == "admin" else "Staff")
    return data


def role_dict(role):
    data = role.to_dict()
    aliases = [role.key] + (["employee"] if role.key == "staff" else [])
    data["user_count"] = User.query.filter(User.tenant_id == current_tenant_id(), User.role.in_(aliases)).count()
    data["active_user_count"] = User.query.filter(User.tenant_id == current_tenant_id(), User.role.in_(aliases), User.is_active == 1).count()
    data["permissions"] = serialize_permissions(role.key, current_tenant_id())
    return data


def save_role_permissions(key, permissions=None, template="staff"):
    template_permissions = serialize_permissions(template if role_for(template) else "staff")
    incoming = permissions if isinstance(permissions, dict) else template_permissions
    actor = current_user()
    for page in PERMISSION_PAGES:
        page_key = page["key"]
        page_actions = incoming.get(page_key) or {}
        view_allowed = key == "admin" or bool(page_actions.get("view", default_allowed(key, page_key, "view")))
        for action in page["actions"]:
            row = RolePermission.query.filter_by(tenant_id=current_tenant_id(), role=key, page_key=page_key, action=action).first()
            if not row:
                row = RolePermission(tenant_id=current_tenant_id(), role=key, page_key=page_key, action=action)
                db.session.add(row)
            requested = bool(page_actions.get(action, default_allowed(key, page_key, action)))
            row.allowed = 1 if key == "admin" or (view_allowed and requested) else 0
            row.updated_by = actor.id if actor else row.updated_by


def valid_role_or_error(value):
    role = role_for(value)
    return role, None if role else (jsonify({"message": "Select an active CRM role."}), 400)


def custom_role_plan_error(role):
    if role.is_system:
        return None
    tenant = db.session.get(Tenant, current_tenant_id())
    try:
        plan_service.check(tenant, "feature", "custom_roles")
    except plan_service.PlanLimitError as exc:
        return jsonify({"message": str(exc), "code": exc.code}), 402
    return None


def delete_employee_records(user_id, tenant_id):
    """Physically remove a user while preserving non-personal CRM business records."""
    Lead.query.filter_by(tenant_id=tenant_id, assigned_to=user_id).update({Lead.assigned_to: None}, synchronize_session=False)
    Customer.query.filter_by(tenant_id=tenant_id, assigned_to=user_id).update({Customer.assigned_to: None}, synchronize_session=False)
    Task.query.filter_by(tenant_id=tenant_id, assigned_to=user_id).update({Task.assigned_to: None}, synchronize_session=False)
    Task.query.filter_by(tenant_id=tenant_id, created_by=user_id).update({Task.created_by: None}, synchronize_session=False)
    Task.query.filter_by(tenant_id=tenant_id, related_type="employee", related_id=user_id).update(
        {Task.related_id: None, Task.related_name: "Deleted employee"}, synchronize_session=False,
    )
    Campaign.query.filter_by(tenant_id=tenant_id, created_by=user_id).update({Campaign.created_by: None}, synchronize_session=False)
    WorkflowRule.query.filter_by(tenant_id=tenant_id, created_by=user_id).update({WorkflowRule.created_by: None}, synchronize_session=False)
    CommunicationSummary.query.filter_by(tenant_id=tenant_id, created_by=user_id).update({CommunicationSummary.created_by: None}, synchronize_session=False)
    Batch.query.filter_by(tenant_id=tenant_id, mentor_id=user_id).update({Batch.mentor_id: None}, synchronize_session=False)
    AIFollowUpHistory.query.filter_by(tenant_id=tenant_id, user_id=user_id).update({AIFollowUpHistory.user_id: None}, synchronize_session=False)
    CustomerNote.query.filter_by(tenant_id=tenant_id, user_id=user_id).update({CustomerNote.user_id: None}, synchronize_session=False)
    CustomerDocument.query.filter_by(tenant_id=tenant_id, user_id=user_id).update({CustomerDocument.user_id: None}, synchronize_session=False)
    MeetingInvite.query.filter_by(tenant_id=tenant_id, user_id=user_id).update({MeetingInvite.user_id: None}, synchronize_session=False)
    ActivityLog.query.filter_by(tenant_id=tenant_id, user_id=user_id).update({ActivityLog.user_id: None}, synchronize_session=False)
    ActivityLog.query.filter_by(tenant_id=tenant_id, entity_type="employee", entity_id=user_id).update(
        {ActivityLog.entity_id: None, ActivityLog.entity_name: "Deleted employee", ActivityLog.meta: None},
        synchronize_session=False,
    )
    from models import AccountToken
    AccountToken.query.filter_by(tenant_id=tenant_id, user_id=user_id).delete(synchronize_session=False)
    RolePermission.query.filter_by(tenant_id=tenant_id, updated_by=user_id).update({RolePermission.updated_by: None}, synchronize_session=False)
    CrmPaymentPageIntent.query.filter_by(tenant_id=tenant_id, user_id=user_id).update({CrmPaymentPageIntent.user_id: None}, synchronize_session=False)
    InboundWebhook.query.filter_by(crm_tenant_id=tenant_id, created_by=user_id).update({InboundWebhook.created_by: None}, synchronize_session=False)
    IntegrationConnectCode.query.filter_by(crm_tenant_id=tenant_id, created_by=user_id).update({IntegrationConnectCode.created_by: None}, synchronize_session=False)
    WhatsAppTemplate.query.filter_by(tenant_id=tenant_id, created_by=user_id).update({WhatsAppTemplate.created_by: None}, synchronize_session=False)
    WhatsAppTemplateAudit.query.filter_by(tenant_id=tenant_id, created_by=user_id).update({WhatsAppTemplateAudit.created_by: None}, synchronize_session=False)
    WhatsAppTemplateMedia.query.filter_by(tenant_id=tenant_id, created_by=user_id).update({WhatsAppTemplateMedia.created_by: None}, synchronize_session=False)
    AIFollowUpTemplate.query.filter_by(tenant_id=tenant_id, created_by=user_id).update({AIFollowUpTemplate.created_by: None}, synchronize_session=False)
    AIFollowUpTemplate.query.filter_by(tenant_id=tenant_id, updated_by=user_id).update({AIFollowUpTemplate.updated_by: None}, synchronize_session=False)
    AIActionLog.query.filter_by(tenant_id=tenant_id, requested_by=user_id).update({AIActionLog.requested_by: None}, synchronize_session=False)
    AIActionLog.query.filter_by(tenant_id=tenant_id, confirmed_by=user_id).update({AIActionLog.confirmed_by: None}, synchronize_session=False)

    MessageLog.query.filter_by(tenant_id=tenant_id, recipient_type="employee", recipient_id=user_id).delete(synchronize_session=False)
    CommunicationSummary.query.filter_by(tenant_id=tenant_id, recipient_type="employee", recipient_id=user_id).delete(synchronize_session=False)
    Notification.query.filter_by(tenant_id=tenant_id, user_id=user_id).delete(synchronize_session=False)
    SavedView.query.filter_by(tenant_id=tenant_id, user_id=user_id).delete(synchronize_session=False)
    interaction_ids = [row[0] for row in db.session.query(AIInteraction.id).filter_by(tenant_id=tenant_id, user_id=user_id).all()]
    if interaction_ids:
        AIActionLog.query.filter(AIActionLog.tenant_id == tenant_id, AIActionLog.interaction_id.in_(interaction_ids)).update(
            {AIActionLog.interaction_id: None}, synchronize_session=False,
        )
        AIInteraction.query.filter(AIInteraction.id.in_(interaction_ids)).delete(synchronize_session=False)
    LoginOtpChallenge.query.filter_by(tenant_id=tenant_id, user_id=user_id).delete(synchronize_session=False)
    AuthSession.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    UserIdentity.query.filter_by(tenant_id=tenant_id, user_id=user_id).delete(synchronize_session=False)


@bp.get("/")
@permission_required("employees", "view")
def list_employees():
    rows = User.query.filter(User.tenant_id == current_tenant_id()).order_by(User.is_active.desc(), User.name).all()
    return jsonify([employee_dict(user) for user in rows])


@bp.get("/capacity")
@permission_required("employees", "view")
def employee_capacity():
    return jsonify(capacity_snapshot(current_tenant_id()))


@bp.get("/roles")
@permission_required("employees", "view")
def list_roles():
    roles = Role.query.filter_by(tenant_id=current_tenant_id()).order_by(Role.is_system.desc(), Role.is_active.desc(), Role.label).all()
    unique_roles = []
    seen_keys = set()
    for role in roles:
        normalized_key = str(role.key or "").strip().lower()
        if not normalized_key or normalized_key in seen_keys:
            continue
        seen_keys.add(normalized_key)
        unique_roles.append(role_dict(role))
    return jsonify({"roles": unique_roles, "pages": PERMISSION_PAGES})


@bp.post("/roles")
@admin_required
def create_role():
    data = request.get_json() or {}
    label = str(data.get("label") or "").strip()
    key = role_key(label)
    if len(label) < 2 or not key:
        return jsonify({"message": "Enter a role name with at least two characters."}), 400
    if key in {"admin", "staff", "employee"} or Role.query.filter_by(tenant_id=current_tenant_id(), key=key).first():
        return jsonify({"message": "A role with this name already exists."}), 409
    role = Role(tenant_id=current_tenant_id(), key=key, label=label[:80], description=str(data.get("description") or "").strip()[:255], is_system=0, is_active=1)
    db.session.add(role)
    db.session.flush()
    save_role_permissions(key, data.get("permissions"), data.get("template") or "staff")
    db.session.commit()
    return jsonify(role_dict(role)), 201


@bp.put("/roles/<string:key>")
@admin_required
def update_role(key):
    role = Role.query.filter_by(tenant_id=current_tenant_id(), key=key).first_or_404()
    plan_error = custom_role_plan_error(role)
    if plan_error:
        return plan_error
    data = request.get_json() or {}
    if role.is_system and any(field in data for field in ("label", "description", "is_active")):
        return jsonify({"message": "System role identity cannot be changed."}), 400
    if "is_active" in data and not data["is_active"] and User.query.filter_by(tenant_id=current_tenant_id(), role=key, is_active=1).count():
        return jsonify({"message": "Move active employees to another role before deactivating this role."}), 400
    if not role.is_system:
        if "label" in data and str(data["label"]).strip():
            role.label = str(data["label"]).strip()[:80]
        if "description" in data:
            role.description = str(data["description"] or "").strip()[:255]
        if "is_active" in data:
            role.is_active = 1 if data["is_active"] else 0
    if "permissions" in data:
        save_role_permissions(key, data["permissions"])
    db.session.commit()
    return jsonify(role_dict(role))


@bp.delete("/roles/<string:key>")
@admin_required
def delete_role(key):
    normalized_key = role_key(key)
    roles = Role.query.filter_by(tenant_id=current_tenant_id(), key=normalized_key).all()
    if not roles:
        return jsonify({"message": "Role not found."}), 404
    if normalized_key in {"admin", "staff", "employee"} or any(role.is_system for role in roles):
        return jsonify({"message": "Administrator and Staff are protected system roles and cannot be deleted."}), 400

    role_label = roles[0].label
    reassigned_users = User.query.filter_by(tenant_id=current_tenant_id(), role=normalized_key).update(
        {User.role: "staff"}, synchronize_session=False,
    )
    RolePermission.query.filter_by(tenant_id=current_tenant_id(), role=normalized_key).delete(synchronize_session=False)
    for role in roles:
        db.session.delete(role)
    db.session.commit()
    return jsonify({
        "message": f"{role_label} was permanently deleted from the database.",
        "reassigned_users": reassigned_users,
    })


@bp.post("/")
@permission_required("employees", "create")
@validate_json(EmployeeCreateRequest)
def create_employee():
    data = request.get_json() or {}
    password = data.get("password", "")
    required_fields = ("name", "phone", "email", "branch", "department", "role")
    if any(not str(data.get(field, "")).strip() for field in required_fields) or not password:
        return jsonify({"message": "Please complete all employee fields."}), 400
    if password != data.get("confirm_password", ""):
        return jsonify({"message": "Passwords do not match."}), 400
    policy_error = password_policy_error(password, email=data.get("email"), name=data.get("name"))
    if policy_error:
        return jsonify({"message": policy_error, "code": "weak_password"}), 400
    role, error = valid_role_or_error(data.get("role"))
    if error:
        return error
    plan_error = custom_role_plan_error(role)
    if plan_error:
        return plan_error
    if current_user().role != "admin" and role.key != "staff":
        return jsonify({"message": "Only an administrator can assign elevated or custom roles."}), 403
    try:
        require_role_assignment(current_tenant_id(), role.key)
        require_employee_slot(current_tenant_id())
    except EntitlementError as exc:
        db.session.rollback()
        return exc.response()
    email = data.get("email", "").strip().lower()
    if User.query.filter_by(email=email).first():
        return jsonify({"message": "This email already has a CRM account. Change the existing user's role instead."}), 409
    user = update_model(User(tenant_id=current_tenant_id()), data, ["name", "phone", "branch", "department", "avatar_color"])
    user.role = role.key
    user.email = email
    user.login_id = make_login_id(user.name, user.email)
    user.avatar_initials = "".join(part[0] for part in user.name.split()[:2]).upper()
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.flush()
        notify_user_and_admins(
            user.id,
            user.tenant_id,
            "employee_created",
            "CRM access created",
            f"{user.name} was added with the {role.label} role.",
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "This email already has a CRM account. Change the existing user's role instead."}), 409
    return jsonify(employee_dict(user)), 201


@bp.put("/<int:id>")
@permission_required("employees", "update")
def update(id):
    user = tenant_get_or_404(User, id)
    data = request.get_json() or {}
    actor = current_user()
    if "name" in data and not str(data.get("name") or "").strip():
        return jsonify({"message": "Employee name is required."}), 400
    if "email" in data:
        email = str(data.get("email") or "").strip().lower()
        if len(email) > 190 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            return jsonify({"message": "Enter a valid employee email address."}), 400
        if User.query.filter(User.email == email, User.id != user.id).first():
            return jsonify({"message": "This email already has a CRM account."}), 409
        data["email"] = email
    if "login_id" in data:
        login_id = str(data.get("login_id") or "").strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,49}", login_id):
            return jsonify({"message": "Login ID must be 3-50 characters using letters, numbers, dots, underscores or hyphens."}), 400
        if User.query.filter(User.tenant_id == current_tenant_id(), User.login_id == login_id, User.id != user.id).first():
            return jsonify({"message": "This login ID is already used in this workspace."}), 409
        data["login_id"] = login_id
    password = str(data.get("password") or "")
    password_confirmation = str(data.get("confirm_password") or "")
    if password or password_confirmation:
        policy_error = password_policy_error(
            password,
            email=data.get("email") or user.email,
            login_id=data.get("login_id") or user.login_id,
            name=data.get("name") or user.name,
        )
        if policy_error:
            return jsonify({"message": policy_error, "code": "weak_password"}), 400
        if password != password_confirmation:
            return jsonify({"message": "Passwords do not match."}), 400
    active_flag_error = normalize_active_flag(data)
    if active_flag_error:
        return active_flag_error
    if not user.is_active and data.get("is_active") == 1:
        try:
            require_employee_slot(user.tenant_id, exclude_user_id=user.id)
        except EntitlementError as exc:
            db.session.rollback()
            return exc.response()
    deactivates_user = data.get("is_active") == 0
    if user.id == actor.id and (deactivates_user or ("role" in data and permission_role(data["role"]) != permission_role(user.role))):
        return jsonify({"message": "You cannot deactivate or change your own role."}), 400
    if "role" in data:
        role, error = valid_role_or_error(data["role"])
        if error:
            return error
        plan_error = custom_role_plan_error(role)
        if plan_error:
            return plan_error
        if actor.role != "admin" and permission_role(role.key) != permission_role(user.role):
            return jsonify({"message": "Only an administrator can change CRM roles."}), 403
        try:
            require_role_assignment(user.tenant_id, role.key, user=user)
        except EntitlementError as exc:
            db.session.rollback()
            return exc.response()
        data["role"] = role.key
    if user.is_primary_admin and (deactivates_user or data.get("role", "admin") != "admin"):
        return jsonify({"message": "The primary Admin cannot be deactivated or assigned another role.", "code": "PRIMARY_ADMIN_PROTECTED"}), 400
    if user.role == "admin" and (deactivates_user or data.get("role", "admin") != "admin"):
        if User.query.filter_by(tenant_id=current_tenant_id(), role="admin", is_active=1).count() <= 1:
            return jsonify({"message": "At least one active administrator is required."}), 400
    if "avatar_url" in data:
        try:
            data["avatar_url"] = validate_profile_image(data["avatar_url"])
        except ValueError as error:
            return jsonify({"message": str(error)}), 400
    update_model(user, data, ["name", "email", "login_id", "phone", "role", "branch", "department", "avatar_color", "avatar_url", "is_active"])
    if password:
        user.set_password(password)
        LoginOtpChallenge.query.filter_by(user_id=user.id, consumed_at=None).update(
            {LoginOtpChallenge.consumed_at: db.func.now()}, synchronize_session=False,
        )
        AuthSession.query.filter_by(user_id=user.id).delete(synchronize_session=False)
    user.avatar_initials = "".join(part[0] for part in user.name.split()[:2]).upper()
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "The email or login ID is already used by another CRM account."}), 409
    return jsonify(employee_dict(user))


@bp.delete("/<int:id>")
@permission_required("employees", "delete")
def delete_employee(id):
    user = tenant_get_or_404(User, id)
    if user.is_primary_admin:
        return jsonify({"message": "The primary Admin cannot be deleted or deactivated.", "code": "PRIMARY_ADMIN_PROTECTED"}), 400
    if user.id == current_user().id:
        return jsonify({"message": "You cannot delete your own account."}), 400
    if user.role == "admin" and user.is_active and User.query.filter_by(tenant_id=current_tenant_id(), role="admin", is_active=1).count() <= 1:
        return jsonify({"message": "At least one active administrator is required."}), 400
    employee_name = user.name
    user.is_active = 0
    AuthSession.query.filter_by(user_id=user.id, revoked_at=None).update(
        {"revoked_at": datetime.utcnow(), "revoke_reason": "employee_deactivated"}, synchronize_session=False,
    )
    from models import AccountToken
    AccountToken.query.filter_by(tenant_id=user.tenant_id, user_id=user.id, purpose="invite", consumed_at=None).update(
        {"consumed_at": datetime.utcnow()}, synchronize_session=False,
    )
    db.session.commit()
    return jsonify({"message": f"{employee_name} was deactivated. Historical CRM activity was preserved."})
