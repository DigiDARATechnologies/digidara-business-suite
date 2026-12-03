"""Central tenant subscription and feature entitlement resolution.

RBAC remains the responsibility of the existing route permission decorators.
Callers must satisfy both RBAC and this service; an administrator is never an
entitlement bypass.
"""
from __future__ import annotations

from datetime import datetime, timezone
from functools import wraps
from typing import Any

from flask import jsonify

from extensions import db
from models import Customer, CustomerDocument, Lead, Tenant, User, WorkflowRule
from services.subscription_catalog import (
    CATALOGUE_VERSION,
    LEGACY_CATALOGUE_VERSION,
    PLANS,
    public_plan,
)


ACTIVE_STATUSES = {"active", "trialing", "authenticated", "exempt", "testing"}
ENDED_STATUSES = {"cancelled", "expired", "halted", "suspended", "unpaid"}


class EntitlementError(Exception):
    def __init__(self, message: str, code: str, status_code: int = 403, **details: Any):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.details = details

    def response(self):
        payload = {"message": str(self), "code": self.code}
        payload.update(self.details)
        return jsonify(payload), self.status_code


def _tenant(tenant_or_id: Tenant | int) -> Tenant:
    if isinstance(tenant_or_id, Tenant):
        return tenant_or_id
    tenant = Tenant.query.filter_by(id=int(tenant_or_id)).first()
    if tenant is None:
        raise EntitlementError("Tenant access was not found.", "TENANT_ACCESS_DENIED", 403)
    return tenant


def _utc_now(now: datetime | None = None) -> datetime:
    value = now or datetime.utcnow()
    return value.replace(tzinfo=None) if value.tzinfo else value


def get_active_subscription(tenant_or_id: Tenant | int, now: datetime | None = None) -> dict[str, Any]:
    tenant = _tenant(tenant_or_id)
    now = _utc_now(now)
    version = getattr(tenant, "entitlement_version", None) or LEGACY_CATALOGUE_VERSION
    status = getattr(tenant, "subscription_status", None) or "legacy"
    plan_code = getattr(tenant, "plan_code", None) or "premium"
    period_end = getattr(tenant, "current_period_end", None)

    if bool(getattr(tenant, "billing_exempt", False)):
        status = "exempt"
        if version == CATALOGUE_VERSION:
            plan_code = "business"

    from services.billing_access import evaluate, is_read_only

    access = evaluate(tenant, now, status=status, period_end=period_end)
    read_only = is_read_only(access)
    effective_status = status
    if read_only and status not in ENDED_STATUSES and status != "suspended":
        effective_status = "expired"
    return {
        "tenant_id": tenant.id,
        "catalogue_version": version,
        "plan_code": plan_code,
        "status": effective_status,
        "period_start": getattr(tenant, "subscription_started_at", None),
        "period_end": period_end,
        "read_only": read_only,
        "locked": access["phase"] == "locked",
        "access": access,
        "is_legacy": version != CATALOGUE_VERSION,
    }


def require_active_subscription(tenant_or_id: Tenant | int) -> dict[str, Any]:
    state = get_active_subscription(tenant_or_id)
    if state["read_only"]:
        code = "SUBSCRIPTION_EXPIRED" if state["status"] == "expired" else "SUBSCRIPTION_REQUIRED"
        raise EntitlementError(
            "This workspace subscription is not active. Contact an administrator to restore access.",
            code,
            403,
            subscription_status=state["status"],
        )
    return state


def _legacy_has_feature(tenant: Tenant, feature_key: str) -> bool:
    """Compatibility adapter: preserve all access that legacy checks allowed."""
    from services import plan_service

    aliases = {
        "campaigns.manage": "campaigns",
        "campaigns.export": "campaigns",
        "communication.whatsapp_bulk": "campaigns",
        "communication.whatsapp_inbox": "campaigns",
        "ai.lead_scoring": "ai_scoring",
        "ai.rescoring": "ai_scoring",
        "ai.followups": "ai_followups",
        "ai.assistant": "ai_chat",
        "ai.confirmed_actions": "ai_chat",
        "employees.custom_roles": "custom_roles",
        "branches.manage": "custom_roles",
        "integrations.connected_sources": "voice_webhooks",
        "integrations.voice_ai": "voice_webhooks",
    }
    if feature_key in {"workflows.basic", "workflows.advanced"}:
        return plan_service.available(tenant, "workflows")
    legacy_key = aliases.get(feature_key)
    return plan_service.available(tenant, legacy_key) if legacy_key else True


def has_feature(tenant_or_id: Tenant | int, feature_key: str) -> bool:
    tenant = _tenant(tenant_or_id)
    state = get_active_subscription(tenant)
    if state["read_only"]:
        return False
    if state["is_legacy"]:
        return _legacy_has_feature(tenant, feature_key)
    plan = PLANS.get(state["plan_code"])
    return bool(plan and feature_key in plan["features"])


def require_feature_access(tenant_or_id: Tenant | int, feature_key: str) -> None:
    tenant = _tenant(tenant_or_id)
    require_active_subscription(tenant)
    if not has_feature(tenant, feature_key):
        raise EntitlementError(
            "This feature is not included in the current subscription plan.",
            "FEATURE_NOT_INCLUDED",
            403,
            feature=feature_key,
        )


def get_plan_limit(tenant_or_id: Tenant | int, resource_key: str) -> int | None:
    tenant = _tenant(tenant_or_id)
    state = get_active_subscription(tenant)
    if state["is_legacy"]:
        from services import plan_service

        legacy_name = {"active_users": "users", "workflows": "workflows"}.get(resource_key)
        if legacy_name is None:
            return None
        return plan_service.state(tenant)["limits"].get(legacy_name)
    plan = PLANS.get(state["plan_code"])
    return int(plan["limits"][resource_key]) if plan and resource_key in plan["limits"] else None


def get_usage(tenant_or_id: Tenant | int, resource_key: str) -> int:
    tenant = _tenant(tenant_or_id)
    if resource_key == "records":
        return Lead.query.filter_by(tenant_id=tenant.id).count() + Customer.query.filter_by(tenant_id=tenant.id).count()
    if resource_key == "active_users":
        return User.query.filter_by(tenant_id=tenant.id, is_active=1).count()
    if resource_key == "admins":
        return User.query.filter_by(tenant_id=tenant.id, role="admin", is_active=1).count()
    if resource_key == "employees":
        return User.query.filter(User.tenant_id == tenant.id, User.role != "admin", User.is_active == 1).count()
    if resource_key == "workflows":
        return WorkflowRule.query.filter_by(tenant_id=tenant.id).count()
    if resource_key == "branches":
        rows = User.query.with_entities(User.branch).filter(
            User.tenant_id == tenant.id, User.is_active == 1, User.branch.isnot(None), User.branch != "",
        ).distinct().all()
        return len(rows)
    if resource_key == "storage_bytes":
        return int(CustomerDocument.query.with_entities(
            db.func.coalesce(db.func.sum(CustomerDocument.file_size), 0)
        ).filter(CustomerDocument.tenant_id == tenant.id).scalar() or 0)
    return 0


def check_limit(tenant_or_id: Tenant | int, resource_key: str, quantity: int = 1) -> dict[str, int | None]:
    tenant = _tenant(tenant_or_id)
    require_active_subscription(tenant)
    quantity = int(quantity)
    if quantity < 0:
        raise ValueError("quantity must not be negative")
    limit = get_plan_limit(tenant, resource_key)
    used = get_usage(tenant, resource_key)
    if limit is not None and used + quantity > limit:
        code = "EMPLOYEE_LIMIT_REACHED" if resource_key in {"admins", "employees", "active_users"} else "RESOURCE_LIMIT_REACHED"
        raise EntitlementError(
            "Your current subscription has reached this resource limit.",
            code,
            409,
            resource=resource_key,
            limit=limit,
            used=used,
            requested=quantity,
        )
    return {"limit": limit, "used": used, "remaining": None if limit is None else max(0, limit - used)}


def get_effective_entitlements(tenant_or_id: Tenant | int) -> dict[str, Any]:
    tenant = _tenant(tenant_or_id)
    state = get_active_subscription(tenant)
    if state["is_legacy"]:
        return {**state, "features": None, "limits": None, "compatibility_mode": True}
    plan = PLANS.get(state["plan_code"])
    if plan is None:
        raise EntitlementError("No subscription plan is assigned.", "SUBSCRIPTION_REQUIRED", 403)
    return {**state, **public_plan(plan), "compatibility_mode": False}


def require_feature(feature_key: str):
    """Flask decorator for entitlement checks after authentication/RBAC."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            from flask import g

            try:
                require_feature_access(g.tenant, feature_key)
            except EntitlementError as exc:
                return exc.response()
            return fn(*args, **kwargs)
        return wrapper
    return decorator
