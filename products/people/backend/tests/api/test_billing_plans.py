"""People plans: catalogue, legacy/trial state, feature and employee limits, read-only."""
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from services import plan_service
from services.plan_service import PlanLimitError


def _cursor(count=0):
    cursor = MagicMock()
    cursor.fetchone.return_value = {"total": count}
    return cursor


def _tenant(code="starter", status="active", days=20):
    return {"id": 7, "plan_code": code, "subscription_status": status,
            "current_period_end": datetime.utcnow() + timedelta(days=days)}


def test_catalogue_matches_the_approved_prices():
    table = {p["code"]: (p["price_paise"] // 100, p["employees"]) for p in plan_service.PLAN_CATALOG}
    assert table == {"starter": (999, 25), "pro": (2499, 50), "premium": (5999, 100)}


def test_existing_tenants_are_legacy_and_unlimited():
    current = plan_service.state({"id": 7})
    assert current["status"] == "legacy" and current["limits"]["employees"] is None


def test_new_tenant_trial_is_pro_for_14_days():
    code, status, end = plan_service.trial_values()
    assert (code, status) == ("pro", "trialing")
    assert 13 <= (end - datetime.utcnow()).days <= 14
    assert plan_service.state({"id": 7, "plan_code": code, "subscription_status": status, "current_period_end": end})["limits"]["payroll"]


def test_starter_cannot_change_payroll_or_exit_but_can_read():
    with pytest.raises(PlanLimitError):
        plan_service.check(_cursor(), _tenant("starter"), "POST", "/api/payroll/run", "payroll.run")
    with pytest.raises(PlanLimitError):
        plan_service.check(_cursor(), _tenant("starter"), "POST", "/api/resignation/", "resignation.create")
    plan_service.check(_cursor(), _tenant("starter"), "GET", "/api/payroll/", "payroll.list")


def test_integrations_need_premium():
    with pytest.raises(PlanLimitError):
        plan_service.check(_cursor(), _tenant("pro"), "POST", "/api/integrations/x", "integrations.save")
    plan_service.check(_cursor(), _tenant("premium"), "POST", "/api/integrations/x", "integrations.save")


def test_employee_limit():
    with pytest.raises(PlanLimitError):
        plan_service.check(_cursor(25), _tenant("starter"), "POST", "/api/employees", "employees.create_employee")
    plan_service.check(_cursor(24), _tenant("starter"), "POST", "/api/employees", "employees.create_employee")


def test_ended_trial_is_read_only_except_billing():
    tenant = _tenant("pro", "trialing", days=-1)
    with pytest.raises(PlanLimitError) as exc:
        plan_service.check(_cursor(), tenant, "POST", "/api/leave/apply", "leave.apply")
    assert exc.value.code == "plan_expired"
    plan_service.check(_cursor(), tenant, "POST", "/api/billing/checkout", "billing.checkout")
    plan_service.check(_cursor(), tenant, "GET", "/api/leave/", "leave.list")


def test_gated_blueprints_exist():
    from app import app
    blueprints = set(app.blueprints)
    assert {"payroll", "admin_payroll", "resignation", "integrations", "sync", "employees", "billing"} <= blueprints
    assert "employees.create_employee" in {rule.endpoint for rule in app.url_map.iter_rules()}
