"""CRM plans and plan limits (approved launch pricing, Oct 2026).

Starter / Pro / Premium, flat per workspace with users included; prices exclude
GST. Workspaces that existed before billing are "legacy" (unlimited) until an
admin picks a plan, so nobody is locked out. New signups get a 14-day trial
with Pro limits. A trial that has ended, or a cancelled/unpaid plan, makes the
workspace read-only until a plan is chosen (billing, login and settings still
work).

Every limit is enforced in one place, `enforce_request()` (registered as a
before-request hook in routes/billing.py), keyed by Flask endpoint.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

TRIAL_DAYS = 14

PLAN_CATALOG: list[dict[str, Any]] = [
    {"code": "starter", "name": "Starter", "price_paise": 149_900, "users": 3, "extra_user_paise": 29_900,
     "workflows": 0, "sources": 1, "campaigns": False, "ai_followups": False, "ai_chat": False,
     "custom_roles": False, "support": "Email", "sort_order": 1},
    {"code": "pro", "name": "Pro", "price_paise": 399_900, "users": 10, "extra_user_paise": 29_900,
     "workflows": 10, "sources": None, "campaigns": True, "ai_followups": True, "ai_chat": False,
     "custom_roles": False, "support": "Email + chat", "sort_order": 2},
    {"code": "premium", "name": "Premium", "price_paise": 899_900, "users": 25, "extra_user_paise": 24_900,
     "workflows": None, "sources": None, "campaigns": True, "ai_followups": True, "ai_chat": True,
     "custom_roles": True, "support": "Priority + onboarding call", "sort_order": 3},
]
PLANS = {plan["code"]: plan for plan in PLAN_CATALOG}
UNLIMITED = {"users": None, "workflows": None, "sources": None, "campaigns": True, "ai_followups": True,
             "ai_chat": True, "custom_roles": True}

FEATURE_LABELS = {
    "campaigns": ("WhatsApp & email campaigns", "Pro"),
    "ai_followups": ("AI follow-ups", "Pro"),
    "ai_chat": ("AI Chat", "Premium"),
    "custom_roles": ("Custom roles", "Premium"),
}

# endpoint -> what it needs. ("feature", name) | ("limit", name)
ENDPOINT_RULES: dict[str, tuple[str, str]] = {
    "employees.create_employee": ("limit", "users"),
    "employees.create_role": ("feature", "custom_roles"),
    "workflows.create_rule": ("limit", "workflows"),
    "campaigns.create_campaign": ("feature", "campaigns"),
    "campaigns.update_campaign": ("feature", "campaigns"),
    "campaigns.preview_campaign": ("feature", "campaigns"),
    "ai_followups.generate": ("feature", "ai_followups"),
    "ai_followups.preview": ("feature", "ai_followups"),
    "ai_followups.send": ("feature", "ai_followups"),
    "ai_chat.ask": ("feature", "ai_chat"),
    "integrations.create_connect_code": ("limit", "sources"),
    "integrations.generate_inbound_webhook": ("limit", "sources"),
}

# Still allowed while a workspace is read-only (ended trial / no paid plan).
READ_ONLY_ALLOWED_PREFIXES = ("/api/auth", "/api/account", "/api/billing", "/api/settings", "/api/health")


class PlanLimitError(Exception):
    def __init__(self, message: str, code: str = "plan_limit"):
        super().__init__(message)
        self.code = code


def state(tenant: Any, now: Optional[datetime] = None) -> dict[str, Any]:
    """The workspace's billing state and the limits that apply right now."""
    now = now or datetime.utcnow()
    status = getattr(tenant, "subscription_status", None) or "legacy"
    code = getattr(tenant, "plan_code", None) or "legacy"
    period_end = getattr(tenant, "current_period_end", None)
    if status == "legacy":
        return {"status": "legacy", "plan_code": "legacy", "read_only": False, "limits": dict(UNLIMITED), "period_end": None}
    expired = status in {"cancelled", "halted", "expired"} or (period_end is not None and now >= period_end)
    if status == "trialing":
        limits = {key: PLANS["pro"][key] for key in UNLIMITED}
    else:
        plan = PLANS.get(code, PLANS["starter"])
        limits = {key: plan[key] for key in UNLIMITED}
    return {
        "status": "expired" if expired else status,
        "plan_code": code,
        "read_only": expired,
        "limits": limits,
        "period_end": period_end,
    }


def start_trial(tenant: Any, now: Optional[datetime] = None) -> None:
    now = now or datetime.utcnow()
    tenant.plan_code = "pro"
    tenant.subscription_status = "trialing"
    tenant.current_period_end = now + timedelta(days=TRIAL_DAYS)


def _count(model: Any, tenant_id: int, **filters) -> int:
    return model.query.filter_by(tenant_id=tenant_id, **filters).count()


def usage(tenant_id: int) -> dict[str, int]:
    from models import TenantSyncSource, User, WorkflowRule
    from models.inbound_webhook import InboundWebhook

    sources = TenantSyncSource.query.filter_by(crm_tenant_id=tenant_id).count()
    sources += InboundWebhook.query.filter_by(crm_tenant_id=tenant_id).count()
    return {
        "users": _count(User, tenant_id, is_active=1),
        "workflows": _count(WorkflowRule, tenant_id),
        "sources": sources,
    }


def check(tenant: Any, kind: str, name: str) -> None:
    current = state(tenant)
    if current["read_only"]:
        raise PlanLimitError("Your trial or plan has ended. Choose a plan in Settings > Plan & Billing to continue.", "plan_expired")
    limits = current["limits"]
    if kind == "feature":
        if not limits.get(name):
            label, plan = FEATURE_LABELS[name]
            raise PlanLimitError(f"{label} is available on the {plan} plan. Upgrade in Settings > Plan & Billing.", "upgrade_required")
        return
    limit = limits.get(name)
    if limit is None:
        return
    used = usage(tenant.id)[name]
    if used >= limit:
        messages = {
            "users": f"Your plan includes {limit} users. Upgrade in Settings > Plan & Billing to add more.",
            "workflows": "Workflow automation is available on Pro (10 rules) and Premium (unlimited)." if limit == 0
            else f"Your plan includes {limit} workflow rules. Upgrade to Premium for unlimited.",
            "sources": f"Your plan connects {limit} lead source. Upgrade to Pro to connect all of them.",
        }
        raise PlanLimitError(messages[name], "upgrade_required")


def enforce_request(request: Any, tenant: Any) -> Optional[PlanLimitError]:
    """Before-request check: read-only workspaces and per-endpoint limits."""
    if tenant is None:
        return None
    current = state(tenant)
    if current["read_only"] and request.method not in {"GET", "HEAD", "OPTIONS"} \
            and not request.path.startswith(READ_ONLY_ALLOWED_PREFIXES):
        return PlanLimitError("Your trial or plan has ended. Choose a plan in Settings > Plan & Billing to continue.", "plan_expired")
    rule = ENDPOINT_RULES.get(request.endpoint or "")
    if rule and request.method not in {"GET", "HEAD", "OPTIONS"}:
        try:
            check(tenant, *rule)
        except PlanLimitError as exc:
            return exc
    return None
