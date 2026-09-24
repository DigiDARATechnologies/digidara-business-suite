from flask import g, has_app_context
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Role, RolePermission

# Same value as routes.utils.LEGACY_TENANT_ID (not imported: routes.utils
# imports this module). Only used when no request tenant is resolved.
LEGACY_TENANT_ID = 1
SYSTEM_ROLES = (
    ("admin", "Administrator", "Full CRM access"),
    ("staff", "Staff", "Standard employee access"),
)


PERMISSION_ROLES = [
    {"key": "admin", "label": "Admin"},
    {"key": "staff", "label": "Staff"},
]

PERMISSION_PAGES = [
    {"key": "dashboard", "label": "Dashboard", "actions": ["view"]},
    {"key": "leads", "label": "Leads", "actions": ["view", "create", "update", "delete", "assign", "convert", "classify"]},
    {"key": "customers", "label": "Customers", "actions": ["view", "create", "update", "delete", "send_review", "sync_review"]},
    {"key": "tasks", "label": "Tasks", "actions": ["view", "create", "update", "delete", "assign", "complete"]},
    {"key": "notifications", "label": "Bell Notifications", "actions": ["view", "update"]},
    {"key": "calendar", "label": "Calendar", "actions": ["view", "schedule"]},
    {"key": "ai_chat", "label": "AI Chat", "actions": ["view", "ask"]},
    {"key": "ai_followups", "label": "AI Follow-ups", "actions": ["view", "generate", "send", "run"]},
    {"key": "workflows", "label": "Workflow Automation", "actions": ["view", "manage"]},
    {"key": "campaigns", "label": "Campaigns", "actions": ["view", "create", "update", "send", "schedule", "pause", "cancel", "export", "manage_templates"]},
    {"key": "communication", "label": "Communication", "actions": ["view", "send"]},
    {"key": "whatsapp_messages", "label": "WhatsApp Message", "actions": ["view"]},
    {"key": "reports", "label": "Reports", "actions": ["view", "export"]},
    {"key": "employees", "label": "Employees", "actions": ["view", "create", "update", "delete"]},
    {"key": "settings", "label": "Settings", "actions": ["view", "update", "manage"]},
]

PAGE_LOOKUP = {page["key"]: page for page in PERMISSION_PAGES}
ROLE_ALIASES = {"employee": "staff", "staff": "staff", "admin": "admin"}

STAFF_DEFAULTS = {
    "dashboard": {"view"},
    "leads": {"view", "create", "update", "classify", "convert"},
    "customers": {"view", "update", "send_review", "sync_review"},
    "tasks": {"view", "create", "update", "complete"},
    "notifications": {"view", "update"},
    "calendar": {"view", "schedule"},
    "ai_chat": {"view", "ask"},
    "ai_followups": {"view", "generate", "send"},
    "communication": {"view", "send"},
    "whatsapp_messages": {"view"},
}


def resolve_tenant_id(tenant_id=None):
    """Roles and permissions belong to one tenant. Callers that hold a user
    pass user.tenant_id; everything else falls back to the request's
    resolved tenant (g.tenant_id), never to another tenant's data."""
    if tenant_id:
        return tenant_id
    if has_app_context():
        return getattr(g, "tenant_id", None) or LEGACY_TENANT_ID
    return LEGACY_TENANT_ID


def ensure_tenant_roles(tenant_id=None):
    """Idempotently give a tenant its own admin/staff role rows. Call when a
    tenant is created; also self-heals a tenant that predates this.

    Safe when several processes start at once (gunicorn workers, follow-up and
    campaign workers all boot together): the loser of the race hits the unique
    key, rolls back and simply finds the rows the winner created. The conflict
    can surface at the query's autoflush as well as at commit, so the whole
    body is guarded."""
    tenant_id = resolve_tenant_id(tenant_id)
    try:
        created = False
        for key, label, description in SYSTEM_ROLES:
            if not Role.query.filter_by(tenant_id=tenant_id, key=key).first():
                db.session.add(Role(tenant_id=tenant_id, key=key, label=label, description=description, is_system=1, is_active=1))
                created = True
        if created:
            db.session.commit()
        return created
    except IntegrityError:
        db.session.rollback()
        return False


def permission_role(role, tenant_id=None):
    value = ROLE_ALIASES.get(role or "staff", role or "staff")
    if value in {item["key"] for item in PERMISSION_ROLES}:
        return value
    active = Role.query.filter_by(tenant_id=resolve_tenant_id(tenant_id), key=value, is_active=1).first()
    return value if active else "staff"


def role_definitions(include_inactive=False, tenant_id=None):
    tenant_id = resolve_tenant_id(tenant_id)
    ensure_tenant_roles(tenant_id)
    query = Role.query.filter(Role.tenant_id == tenant_id)
    if not include_inactive:
        query = query.filter(Role.is_active == 1)
    return [role.to_dict() for role in query.order_by(Role.is_system.desc(), Role.label).all()]


def default_allowed(role, page_key, action, tenant_id=None):
    role = permission_role(role, tenant_id)
    if role == "admin":
        return True
    if role == "staff":
        return action in STAFF_DEFAULTS.get(page_key, set())
    return False


def serialize_permissions(role, tenant_id=None):
    tenant_id = resolve_tenant_id(tenant_id)
    role = permission_role(role, tenant_id)
    if role == "admin":
        return {
            page["key"]: {action: True for action in page["actions"]}
            for page in PERMISSION_PAGES
        }
    rows = RolePermission.query.filter_by(tenant_id=tenant_id, role=role).all()
    configured = {(row.page_key, row.action): bool(row.allowed) for row in rows}
    result = {}
    for page in PERMISSION_PAGES:
        page_key = page["key"]
        result[page_key] = {}
        for action in page["actions"]:
            result[page_key][action] = configured.get((page_key, action), default_allowed(role, page_key, action, tenant_id))
    return result


def has_permission(user, page_key, action="view"):
    if not user or not user.is_active:
        return False
    if page_key not in PAGE_LOOKUP or action not in PAGE_LOOKUP[page_key]["actions"]:
        return False
    return bool(serialize_permissions(user.role, user.tenant_id).get(page_key, {}).get(action))
