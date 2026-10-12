"""People plans and plan limits (approved launch pricing, Oct 2026).

Starter / Pro / Premium priced per workspace with employees included; prices
exclude GST. Tenants that existed before billing are "legacy" (unlimited) until
an admin chooses a plan. New tenants get a 14-day trial with Pro limits. An
ended trial or a cancelled/unpaid plan makes the workspace read-only until a
plan is chosen (billing, login and settings still work).

Enforced once per request from the auth middleware (enforce()), right after
the tenant is resolved.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

TRIAL_DAYS = 14

PLAN_CATALOG: list[dict[str, Any]] = [
    {"code": "starter", "name": "Starter", "price_paise": 99_900, "employees": 25, "extra_employee_paise": 4_000,
     "payroll": False, "exit": False, "integrations": False, "sort_order": 1},
    {"code": "pro", "name": "Pro", "price_paise": 249_900, "employees": 50, "extra_employee_paise": 5_000,
     "payroll": True, "exit": True, "integrations": False, "sort_order": 2},
    {"code": "premium", "name": "Premium", "price_paise": 599_900, "employees": 100, "extra_employee_paise": 6_000,
     "payroll": True, "exit": True, "integrations": True, "sort_order": 3},
]
PLANS = {plan["code"]: plan for plan in PLAN_CATALOG}
UNLIMITED = {"employees": None, "payroll": True, "exit": True, "integrations": True}

FEATURE_LABELS = {
    "payroll": ("Payroll with PF / ESI / PT / TDS", "Pro"),
    "exit": ("Resignation & exit workflow", "Pro"),
    "integrations": ("Integrations & data sync (API)", "Premium"),
}
# Blueprint -> feature, applied to changes (POST/PUT/PATCH/DELETE).
BLUEPRINT_FEATURES = {
    "payroll": "payroll",
    "admin_payroll": "payroll",
    "resignation": "exit",
    "integrations": "integrations",
    "sync": "integrations",
}
EMPLOYEE_CREATE_ENDPOINT = "employees.create_employee"
READ_ONLY_ALLOWED_PREFIXES = ("/api/billing", "/api/login", "/api/logout", "/api/refresh-token", "/api/settings", "/api/me")
CHANGING = {"POST", "PUT", "PATCH", "DELETE"}


class PlanLimitError(Exception):
    def __init__(self, message: str, code: str = "upgrade_required"):
        super().__init__(message)
        self.code = code


def state(tenant: dict, now: Optional[datetime] = None) -> dict[str, Any]:
    now = now or datetime.utcnow()
    status = tenant.get("subscription_status") or "legacy"
    code = tenant.get("plan_code") or "legacy"
    period_end = tenant.get("current_period_end")
    if status == "legacy":
        return {"status": "legacy", "plan_code": "legacy", "read_only": False, "limits": dict(UNLIMITED), "period_end": None}
    expired = status in {"cancelled", "halted", "expired"} or (period_end is not None and now >= period_end)
    plan = PLANS["pro"] if status == "trialing" else PLANS.get(code, PLANS["starter"])
    return {
        "status": "expired" if expired else status,
        "plan_code": code,
        "read_only": expired,
        "limits": {key: plan[key] for key in UNLIMITED},
        "period_end": period_end,
    }


def trial_values(now: Optional[datetime] = None) -> tuple[str, str, datetime]:
    """(plan_code, subscription_status, current_period_end) for a new tenant."""
    return "pro", "trialing", (now or datetime.utcnow()) + timedelta(days=TRIAL_DAYS)


def load_tenant(cursor, tenant_id: int) -> dict:
    cursor.execute("SELECT id, plan_code, subscription_status, current_period_end FROM tenants WHERE id=%s", (tenant_id,))
    return cursor.fetchone() or {}


def employee_count(cursor, tenant_id: int) -> int:
    cursor.execute("SELECT COUNT(*) AS total FROM employees WHERE tenant_id=%s AND status<>'Inactive'", (tenant_id,))
    row = cursor.fetchone() or {}
    return int(row.get("total") or 0)


def check(cursor, tenant: dict, method: str, path: str, endpoint: str) -> None:
    current = state(tenant)
    if method not in CHANGING:
        return
    if current["read_only"] and not path.startswith(READ_ONLY_ALLOWED_PREFIXES):
        raise PlanLimitError("Your trial or plan has ended. Choose a plan in Settings > Plan & Billing to continue.", "plan_expired")
    limits = current["limits"]
    feature = BLUEPRINT_FEATURES.get((endpoint or "").split(".", 1)[0])
    if feature and not limits.get(feature):
        label, plan = FEATURE_LABELS[feature]
        raise PlanLimitError(f"{label} is available on the {plan} plan. Upgrade in Settings > Plan & Billing.")
    if endpoint == EMPLOYEE_CREATE_ENDPOINT and limits["employees"] is not None:
        if employee_count(cursor, tenant["id"]) >= limits["employees"]:
            raise PlanLimitError(f"Your plan includes {limits['employees']} employees. Upgrade in Settings > Plan & Billing to add more.")


def enforce(request: Any, tenant_id: int) -> Optional[PlanLimitError]:
    """Called by the auth middleware once the tenant is known."""
    if request.method not in CHANGING:
        return None
    from db import get_db_connection

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        tenant = load_tenant(cursor, tenant_id)
        if not tenant:
            return None
        check(cursor, tenant, request.method, request.path, request.endpoint or "")
        return None
    except PlanLimitError as exc:
        return exc
    finally:
        cursor.close()
        conn.close()
