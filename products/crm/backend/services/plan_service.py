"""Legacy plan adapter and coarse endpoint compatibility checks.

Basic / Pro / Premium, priced per active user license; prices exclude GST.
New catalogue workspaces get a 7-day Growth trial. Legacy workspaces retain
their existing access until an authorized catalogue assignment is made. The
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

TRIAL_DAYS = 7  # legacy_v1 and catalogue v2 both use seven days.
INTERNAL_COMPANY_EMAIL = os.getenv("CRM_INTERNAL_BILLING_EMAIL", "digidaratechnologies@gmail.com").strip().lower()

PLAN_CATALOG: list[dict[str, Any]] = [
    {"code": "starter", "name": "Basic", "price_paise": 79_900, "users": 1, "extra_user_paise": 79_900,
     "workflows": 0, "sources": 1, "campaigns": False, "ai_scoring": False, "ai_followups": False, "ai_chat": False,
     "voice_webhooks": False, "custom_roles": False, "support": "Email", "sort_order": 1},
    {"code": "pro", "name": "Pro", "price_paise": 249_900, "users": 1, "extra_user_paise": 249_900,
     "workflows": 10, "sources": 3, "campaigns": True, "ai_scoring": True, "ai_followups": True, "ai_chat": False,
     "voice_webhooks": True, "custom_roles": False, "support": "Email + chat", "sort_order": 2},
    {"code": "premium", "name": "Premium", "price_paise": 499_900, "users": 1, "extra_user_paise": 499_900,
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
    "ai_chat": ("AI Chat", "Premium"),
    "custom_roles": ("Custom roles", "Premium"),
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
READ_ONLY_ALLOWED_PREFIXES = ("/api/auth", "/api/account", "/api/billing", "/api/razorpay", "/api/settings", "/api/health")
# Still allowed once a workspace is locked: sign-in/out, billing and webhooks,
# plus read-only company settings so the billing page can render its shell.
LOCKED_ALLOWED_PREFIXES = ("/api/auth", "/api/account", "/api/billing", "/api/razorpay", "/api/health")
LOCKED_ALLOWED_GET_PREFIXES = ("/api/settings",)


class PlanLimitError(Exception):
    def __init__(self, message: str, code: str = "plan_limit"):
        super().__init__(message)
        self.code = code


def state(tenant: Any, now: Optional[datetime] = None) -> dict[str, Any]:
    """The workspace's billing state and the limits that apply right now."""
    now = now or datetime.utcnow()
    from services.subscription_catalog import CATALOGUE_VERSION, PLANS as V2_PLANS
    if getattr(tenant, "entitlement_version", None) == CATALOGUE_VERSION:
        from services.entitlement_service import get_active_subscription

        current = get_active_subscription(tenant, now=now)
        plan = V2_PLANS.get(current["plan_code"], V2_PLANS["starter"])
        features = plan["features"]
        return {
            "status": current["status"],
            "plan_code": current["plan_code"],
            "read_only": current["read_only"],
            "locked": current["locked"],
            "access": current["access"],
            "period_end": current["period_end"],
            "limits": {
                "users": plan["limits"]["active_users"],
                "workflows": plan["limits"]["workflows"],
                "sources": None,
                "campaigns": "campaigns.manage" in features,
                "ai_scoring": "ai.lead_scoring" in features,
                "ai_followups": "ai.followups" in features,
                "ai_chat": "ai.assistant" in features,
                "voice_webhooks": "integrations.voice_ai" in features,
                "custom_roles": "employees.custom_roles" in features,
            },
        }
    status = getattr(tenant, "subscription_status", None) or "trialing"
    code = getattr(tenant, "plan_code", None) or "premium"
    period_end = getattr(tenant, "current_period_end", None)
    if status == "testing":
        # Test entitlements disappear automatically when real billing is
        # configured; a verified checkout/webhook must then grant Premium.
        from services import razorpay_service
        if razorpay_service.configured():
            status, code = "trialing", "premium"
    from services.billing_access import evaluate, is_read_only

    if bool(getattr(tenant, "billing_exempt", False)):
        return {"status": "exempt", "plan_code": "premium", "read_only": False, "locked": False,
                "access": evaluate(tenant, now, status="exempt"),
                "limits": dict(UNLIMITED), "period_end": None}
    if status == "legacy":
        status, code = "trialing", "premium"
    if status == "trialing" and period_end is None:
        created_at = getattr(tenant, "created_at", None) or now
        period_end = created_at + timedelta(days=TRIAL_DAYS)
    access = evaluate(tenant, now, status=status, period_end=period_end)
    expired = is_read_only(access)
    if status == "trialing":
        limits = {key: PLANS["premium"][key] for key in UNLIMITED}
    else:
        plan = PLANS.get(code, PLANS["starter"])
        limits = {key: plan[key] for key in UNLIMITED}
        if limits["users"] is not None:
            limits["users"] += max(0, int(getattr(tenant, "extra_user_count", 0) or 0))
    return {
        "status": "expired" if expired and status not in {"cancelled", "halted", "suspended"} else status,
        "plan_code": code,
        "read_only": expired,
        "locked": access["phase"] == "locked",
        "access": access,
        "limits": limits,
        "period_end": period_end,
    }


def start_trial(tenant: Any, now: Optional[datetime] = None) -> None:
    now = now or datetime.utcnow()
    from services.subscription_catalog import CATALOGUE_VERSION, TRIAL_DAYS as V2_TRIAL_DAYS, TRIAL_PLAN_CODE

    tenant.entitlement_version = CATALOGUE_VERSION
    tenant.plan_code = TRIAL_PLAN_CODE
    tenant.subscription_status = "trialing"
    tenant.subscription_started_at = now
    tenant.current_period_end = now + timedelta(days=V2_TRIAL_DAYS)
    tenant.trial_ends_at = tenant.current_period_end
    tenant.extra_user_count = 0


def apply_verified_company_exemption(tenant: Any, email: str, verified: bool, is_admin: bool = True) -> bool:
    """Grant the approved internal exception only to its verified admin account."""
    if not verified or not is_admin or str(email or "").strip().lower() != INTERNAL_COMPANY_EMAIL:
        return False
    tenant.billing_exempt = True
    tenant.billing_exemption_reason = "Verified DigiDARA company workspace"
    from services.subscription_catalog import CATALOGUE_VERSION

    tenant.plan_code = "business" if getattr(tenant, "entitlement_version", None) == CATALOGUE_VERSION else "premium"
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
    from services.subscription_catalog import CATALOGUE_VERSION
    if getattr(tenant, "entitlement_version", None) == CATALOGUE_VERSION:
        from services.entitlement_service import EntitlementError, check_limit, require_active_subscription, require_feature_access

        feature_aliases = {
            "campaigns": "campaigns.manage",
            "ai_scoring": "ai.lead_scoring",
            "ai_followups": "ai.followups",
            "ai_chat": "ai.assistant",
            "voice_webhooks": "integrations.voice_ai",
            "custom_roles": "employees.custom_roles",
            "workflows": "workflows.basic",
        }
        try:
            require_active_subscription(tenant)
            if kind in {"feature", "available"}:
                require_feature_access(tenant, feature_aliases[name])
            elif kind == "limit":
                resource = {"users": "active_users", "workflows": "workflows"}.get(name)
                if resource:
                    check_limit(tenant, resource, 1)
            return
        except EntitlementError as exc:
            raise PlanLimitError(str(exc), exc.code) from exc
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
            "workflows": "Workflow automation is available on Pro (10 rules) and Premium (50 rules)." if limit == 0
            else f"Your plan includes {limit} workflow rules. Upgrade for a higher limit.",
            "sources": f"Your plan connects {limit} lead source. Upgrade to Pro to connect all of them.",
        }
        raise PlanLimitError(messages[name], "upgrade_required")


def enforce_request(request: Any, tenant: Any) -> Optional[PlanLimitError]:
    """Before-request check: read-only workspaces and per-endpoint limits."""
    if tenant is None:
        return None
    current = state(tenant)
    if current.get("locked") and request.method != "OPTIONS" \
            and not request.path.startswith(LOCKED_ALLOWED_PREFIXES) \
            and not (request.method in {"GET", "HEAD"} and request.path.startswith(LOCKED_ALLOWED_GET_PREFIXES)):
        return PlanLimitError(
            "This workspace subscription is inactive. An administrator can restore access from Plan & Billing.",
            "SUBSCRIPTION_LOCKED",
        )
    if current["read_only"] and request.method not in {"GET", "HEAD", "OPTIONS"} \
            and not request.path.startswith(READ_ONLY_ALLOWED_PREFIXES):
        if getattr(tenant, "entitlement_version", None) == "catalog_v2":
            code = "SUBSCRIPTION_EXPIRED" if current["status"] == "expired" else "SUBSCRIPTION_REQUIRED"
            return PlanLimitError("This workspace subscription is not active. Contact an administrator to restore access.", code)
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
