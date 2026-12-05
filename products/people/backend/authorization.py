from functools import wraps

from flask import g, jsonify


ROLE_PERMISSIONS = {
    "PLATFORM_SUPER_ADMIN": {"*"},
    "COMPANY_ADMIN": {
        "employee.read", "employee.create", "employee.update", "employee.delete",
        "employee.self.read", "employee.self.update",
        "documents.read", "documents.upload", "documents.delete",
        "tenant.settings.read", "tenant.settings.update",
        "payroll.read", "payroll.manage", "payroll.finalize", "leave.approve", "notifications.read", "reports.read", "integrations.manage",
        "department.read", "department.manage", "announcements.manage", "policies.read", "policies.manage",
    },
    "HR_ADMIN": {
        "employee.read", "employee.create", "employee.update",
        "employee.self.read", "employee.self.update",
        "documents.read", "documents.upload", "documents.delete",
        "tenant.settings.read",
        "payroll.read", "leave.approve", "notifications.read", "reports.read",
        "department.read", "department.manage", "announcements.manage", "policies.read", "policies.manage",
    },
    "EMPLOYEE": {
        "employee.self.read", "employee.self.update",
        "documents.read", "documents.upload", "documents.delete",
        "tenant.settings.read",
        "payroll.self.read", "notifications.read",
        "department.read", "policies.read",
    },
}


def has_permission(permission):
    permissions = getattr(g, "permissions", frozenset())
    return "*" in permissions or permission in permissions


def require_permission(permission):
    def decorator(func):
        @wraps(func)
        def wrapped(*args, **kwargs):
            if not has_permission(permission):
                return jsonify({"success": False, "error": "Forbidden", "code": "FORBIDDEN"}), 403
            return func(*args, **kwargs)
        return wrapped
    return decorator


ADMIN_ROLES = frozenset({"PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "HR_ADMIN", "ADMIN", "ADMINISTRATOR"})


def is_admin_user():
    return str(getattr(g, "user_role", "")).upper() in ADMIN_ROLES


def require_admin(func):
    """Restrict an endpoint (e.g. the AI chatbot) to admin-level roles only."""
    @wraps(func)
    def wrapped(*args, **kwargs):
        if not is_admin_user():
            return jsonify({"success": False, "error": "The assistant is available to administrators only.",
                            "code": "FORBIDDEN"}), 403
        return func(*args, **kwargs)
    return wrapped


def can_access_employee(employee_id, self_permission="employee.self.read", admin_permission="employee.read"):
    if has_permission(admin_permission):
        return True
    return has_permission(self_permission) and str(getattr(g, "employee_id", "")) == str(employee_id)
