"""Concurrency-safe primary-admin and employee capacity enforcement."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import distinct

from extensions import db
from models import AccountToken, Tenant, User
from services.entitlement_service import EntitlementError, get_active_subscription, get_plan_limit
from services.subscription_catalog import CATALOGUE_VERSION


CAPACITY_MESSAGE = "Your current subscription supports one Admin and one Employee."


def lock_tenant(tenant_id: int) -> Tenant:
    tenant = Tenant.query.filter_by(id=tenant_id).with_for_update().first()
    if tenant is None:
        raise EntitlementError("Tenant access was not found.", "TENANT_ACCESS_DENIED", 403)
    return tenant


def pending_employee_invites(tenant_id: int, exclude_user_id: int | None = None) -> int:
    query = (
        db.session.query(distinct(User.id))
        .join(AccountToken, AccountToken.user_id == User.id)
        .filter(
            User.tenant_id == tenant_id,
            User.role != "admin",
            User.is_active == 0,
            User.signup_method == "invite",
            AccountToken.tenant_id == tenant_id,
            AccountToken.purpose == "invite",
            AccountToken.consumed_at.is_(None),
            AccountToken.expires_at > datetime.utcnow(),
        )
    )
    if exclude_user_id is not None:
        query = query.filter(User.id != exclude_user_id)
    return query.count()


def capacity_snapshot(tenant_id: int) -> dict[str, int | bool]:
    tenant = Tenant.query.filter_by(id=tenant_id).first()
    if tenant is None:
        raise EntitlementError("Tenant access was not found.", "TENANT_ACCESS_DENIED", 403)
    admins = User.query.filter_by(tenant_id=tenant_id, role="admin", is_active=1).count()
    employees = User.query.filter(User.tenant_id == tenant_id, User.role != "admin", User.is_active == 1).count()
    pending = pending_employee_invites(tenant_id)
    employee_limit = get_plan_limit(tenant, "employees")
    admin_limit = get_plan_limit(tenant, "admins")
    return {
        "admin_capacity": admin_limit,
        "employee_capacity": employee_limit,
        "total_capacity": get_plan_limit(tenant, "active_users"),
        "active_admins": admins,
        "active_employees": employees,
        "pending_employee_invitations": pending,
        "available_employee_slots": 0 if employee_limit is not None and employees + pending >= employee_limit
        else 1 if employee_limit is not None else -1,
        "can_add_employee": employee_limit is None or employees + pending < employee_limit,
    }


def require_employee_slot(tenant_id: int, exclude_user_id: int | None = None) -> Tenant:
    """Lock the tenant row and reserve capacity through the caller transaction."""
    tenant = lock_tenant(tenant_id)
    state = get_active_subscription(tenant)
    if state["catalogue_version"] != CATALOGUE_VERSION:
        # Existing commercial access remains governed by the legacy user limit
        # until the tenant is explicitly assigned to catalogue v2.
        from services import plan_service

        try:
            plan_service.check(tenant, "limit", "users")
        except plan_service.PlanLimitError as exc:
            raise EntitlementError(str(exc), "EMPLOYEE_LIMIT_REACHED", 409) from exc
        return tenant

    limit = get_plan_limit(tenant, "employees")
    active = User.query.filter(
        User.tenant_id == tenant_id,
        User.role != "admin",
        User.is_active == 1,
        User.id != exclude_user_id if exclude_user_id is not None else True,
    ).count()
    pending = pending_employee_invites(tenant_id, exclude_user_id=exclude_user_id)
    if limit is not None and active + pending >= limit:
        raise EntitlementError(
            CAPACITY_MESSAGE,
            "EMPLOYEE_LIMIT_REACHED",
            409,
            limit=limit,
            active_employees=active,
            pending_invitations=pending,
        )
    return tenant


def require_role_assignment(tenant_id: int, role_key: str, user: User | None = None) -> None:
    tenant = lock_tenant(tenant_id)
    if get_active_subscription(tenant)["catalogue_version"] != CATALOGUE_VERSION:
        return
    if str(role_key).strip().lower() == "admin" and not (user and user.is_primary_admin):
        raise EntitlementError(
            "This workspace already has its primary Admin. Assign an employee role instead.",
            "EMPLOYEE_LIMIT_REACHED",
            409,
        )


def can_add_employee(tenant_id: int) -> bool:
    return bool(capacity_snapshot(tenant_id)["can_add_employee"])
