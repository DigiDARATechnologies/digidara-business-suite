"""CRM plans and plan limits (approved per-license pricing, Oct 2026).

Basic / Pro / Platinum, priced per active user license; prices exclude GST.
New and transitioned workspaces get a 7-day trial with Platinum limits. The
verified DigiDARA company workspace is explicitly exempt. A trial that has
ended, or a cancelled/unpaid plan, makes the workspace read-only until a plan
is chosen (billing, login and settings still work).

Every limit is enforced in one place, `enforce_request()` (registered as a
before-request hook in routes/billing.py), keyed by Flask endpoint.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any, Optional

TRIAL_DAYS = 7
INTERNAL_COMPANY_EMAIL = os.getenv("CRM_INTERNAL_BILLING_EMAIL", "digidaratechnologies@gmail.com").strip().lower()

PLAN_CATALOG: list[dict[str, Any]] = [
    {"code": "starter", "name": "Basic", "price_paise": 79_900, "users": 1, "extra_user_paise": 79_900,
     "workflows": 0, "sources": 1, "campaigns": False, "ai_scoring": False, "ai_followups": False, "ai_chat": False,
     "voice_webhooks": False, "custom_roles": False, "support": "Email", "sort_order": 1},
    {"code": "pro", "name": "Pro", "price_paise": 159_900, "users": 1, "extra_user_paise": 159_900,
     "workflows": 10, "sources": 3, "campaigns": True, "ai_scoring": True, "ai_followups": True, "ai_chat": False,
     "voice_webhooks": True, "custom_roles": False, "support": "Email + chat", "sort_order": 2},
    {"code": "premium", "name": "Platinum", "price_paise": 279_900, "users": 1, "extra_user_paise": 279_900,
     "workflows": 50, "sources": 10, "campaigns": True, "ai_scoring": True, "ai_followups": True, "ai_chat": True,
     "voice_webhooks": True, "custom_roles": True, "support": "Priority + onboarding call", "sort_order": 3},
]
PLANS = {plan["code"]: plan for plan in PLAN_CATALOG}
UNLIMITED = {"users": None, "workflows": None, "sources": None, "campaigns": True, "ai_scoring": True, "ai_followups": True,
             "voice_webhooks": True,
             "ai_chat": True, "custom_roles": True}

FEATURE_LABELS = {
    "campaigns": ("WhatsApp & email campaigns", "Pro"),
    "ai_scoring": ("AI lead classification and scoring", "Pro"),
    "ai_followups": ("AI follow-ups", "Pro"),
    "voice_webhooks": ("Voice AI and webhook integrations", "Pro"),
    "ai_chat": ("AI Chat", "Platinum"),
    "custom_roles": ("Custom roles", "Platinum"),
}

# endpoint -> what it needs. ("feature", name) | ("limit", name)
ENDPOINT_RULES: dict[str, tuple[str, str]] = {
    "employees.create_employee": ("limit", "users"),
    "account.invite": ("limit", "users"),
    "employees.create_role": ("feature", "custom_roles"),
    # Deleting a custom role is downgrade cleanup, not a paid capability.
    # Keeping this endpoint available also lets protected system roles return
    # their proper validation error instead of an unrelated plan error.
    "workflows.create_rule": ("limit", "workflows"),
    "workflows.update_rule": ("available", "workflows"),
    "workflows.toggle_rule": ("available", "workflows"),
    "campaigns.create_campaign": ("feature", "campaigns"),
    "campaigns.update_campaign": ("feature", "campaigns"),
    "campaigns.preview_campaign": ("feature", "campaigns"),
    "campaigns.validate": ("feature", "campaigns"),
    "campaigns.upload_media": ("feature", "campaigns"),
    "campaigns.test_campaign": ("feature", "campaigns"),
    "campaigns.launch": ("feature", "campaigns"),
    "campaigns.backward_compatible_send": ("feature", "campaigns"),
    "campaigns.schedule": ("feature", "campaigns"),
    "campaigns.resume": ("feature", "campaigns"),
    "campaigns.retry_failed": ("feature", "campaigns"),
    "campaigns.refresh_templates": ("feature", "campaigns"),
    "leads.classify": ("feature", "ai_scoring"),
    "leads.classify_type": ("feature", "ai_scoring"),
    "leads.score_all": ("feature", "ai_scoring"),
    "ai_followups.generate": ("feature", "ai_followups"),
    "ai_followups.preview": ("feature", "ai_followups"),
    "ai_followups.send": ("feature", "ai_followups"),
    "ai_followups.resume": ("feature", "ai_followups"),
    "ai_followups.manual": ("feature", "ai_followups"),
    "ai_followups.update_template": ("feature", "ai_followups"),
    "ai_followups.restore_template": ("feature", "ai_followups"),
    "ai_followups.run_scheduler": ("feature", "ai_followups"),
    "ai_chat.ask": ("feature", "ai_chat"),
    "ai_chat.confirm_action": ("feature", "ai_chat"),
    "integrations.call_lead_via_voice_ai": ("feature", "voice_webhooks"),
    "integrations.create_connect_code": ("limit", "sources"),
    "integrations.generate_inbound_webhook": ("feature", "voice_webhooks"),
}

# Whole feature areas are unavailable when the tenant's plan does not include
# them. This also protects read/list endpoints, not only create/update actions.
BLUEPRINT_RULES: dict[str, tuple[str, str]] = {
    "ai_chat": ("feature", "ai_chat"),
    "ai_followups": ("feature", "ai_followups"),
    "workflows": ("available", "workflows"),
    "campaigns": ("feature", "campaigns"),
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
    status = getattr(tenant, "subscription_status", None) or "trialing"
    code = getattr(tenant, "plan_code", None) or "premium"
    period_end = getattr(tenant, "current_period_end", None)
    if status == "testing":
        # Test entitlements disappear automatically when real billing is
        # configured; a verified checkout/webhook must then grant Platinum.
        from services import razorpay_service
        if razorpay_service.configured():
            status, code = "trialing", "premium"
    if bool(getattr(tenant, "billing_exempt", False)):
        return {"status": "exempt", "plan_code": "premium", "read_only": False,
                "limits": dict(UNLIMITED), "period_end": None}
    if status == "legacy":
        status, code = "trialing", "premium"
    if status == "trialing" and period_end is None:
        created_at = getattr(tenant, "created_at", None) or now
        period_end = created_at + timedelta(days=TRIAL_DAYS)
    expired = status in {"cancelled", "halted", "expired"} or (period_end is not None and now >= period_end)
    if status == "trialing":
        limits = {key: PLANS["premium"][key] for key in UNLIMITED}
    else:
        plan = PLANS.get(code, PLANS["starter"])
        limits = {key: plan[key] for key in UNLIMITED}
        if limits["users"] is not None:
            limits["users"] += max(0, int(getattr(tenant, "extra_user_count", 0) or 0))
    return {
        "status": "expired" if expired else status,
        "plan_code": code,
        "read_only": expired,
        "limits": limits,
        "period_end": period_end,
    }


def start_trial(tenant: Any, now: Optional[datetime] = None) -> None:
    now = now or datetime.utcnow()
    tenant.plan_code = "premium"
    tenant.subscription_status = "trialing"
    tenant.current_period_end = now + timedelta(days=TRIAL_DAYS)


def apply_verified_company_exemption(tenant: Any, email: str, verified: bool, is_admin: bool = True) -> bool:
    """Grant the approved internal exception only to its verified admin account."""
    if not verified or not is_admin or str(email or "").strip().lower() != INTERNAL_COMPANY_EMAIL:
        return False
    tenant.billing_exempt = True
    tenant.billing_exemption_reason = "Verified DigiDARA company workspace"
    tenant.plan_code = "premium"
    tenant.subscription_status = "exempt"
    tenant.current_period_end = None
    tenant.extra_user_count = 0
    return True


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


def available(tenant: Any, name: str, now: Optional[datetime] = None) -> bool:
    """Return whether a tenant may use an entitlement, including workers.

    Numeric entitlements are available when their configured limit is above
    zero. Expired tenants are never eligible, even when old rows remain active.
    """
    current = state(tenant, now=now)
    if current["read_only"]:
        return False
    value = current["limits"].get(name)
    return value is None or value is True or (isinstance(value, int) and value > 0)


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
    if kind == "available":
        if not available(tenant, name):
            if name == "workflows":
                raise PlanLimitError("Workflow automation is available on the Pro plan.", "upgrade_required")
            raise PlanLimitError(f"{name.replace('_', ' ').title()} is not available on your plan.", "upgrade_required")
        return
    limit = limits.get(name)
    if limit is None:
        return
    used = usage(tenant.id)[name]
    if used >= limit:
        messages = {
            "users": f"Your subscription includes {limit} active CRM license{'s' if limit != 1 else ''}. Contact your administrator to add another license.",
            "workflows": "Workflow automation is available on Pro (10 rules) and Platinum (50 rules)." if limit == 0
            else f"Your plan includes {limit} workflow rules. Upgrade for a higher limit.",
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
    if request.method not in {"OPTIONS"}:
        area_rule = BLUEPRINT_RULES.get(request.blueprint or "")
        if area_rule:
            try:
                check(tenant, *area_rule)
            except PlanLimitError as exc:
                return exc
    rule = ENDPOINT_RULES.get(request.endpoint or "")
    if rule and request.method not in {"GET", "HEAD", "OPTIONS"}:
        try:
            check(tenant, *rule)
        except PlanLimitError as exc:
            return exc
    return None
