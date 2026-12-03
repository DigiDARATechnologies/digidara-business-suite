"""Approved CRM subscription catalogue and stable entitlement identifiers.

This module is deliberately free of Flask and database imports.  It is the
single commercial default used by migrations, seeders, API serialization and
tests.  Runtime tenant access is resolved by ``entitlement_service``; legacy
tenants are never interpreted directly from this catalogue.
"""
from __future__ import annotations

import os
from typing import Any


CATALOGUE_VERSION = "catalog_v2"
LEGACY_CATALOGUE_VERSION = "legacy_v1"
TRIAL_PLAN_CODE = "growth"
TRIAL_DAYS = 7


def _positive_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a positive integer") from exc
    if value <= 0:
        raise RuntimeError(f"{name} must be a positive integer")
    return value


# Business values described commercially as configurable/unlimited use an
# explicit fair-use default. Deployments may tune these without a code change.
BUSINESS_CUSTOM_FIELDS = _positive_int("CRM_BUSINESS_CUSTOM_FIELDS_LIMIT", 500)
BUSINESS_CUSTOM_FORMS = _positive_int("CRM_BUSINESS_CUSTOM_FORMS_LIMIT", 50)
BUSINESS_BRANCHES = _positive_int("CRM_BUSINESS_BRANCHES_LIMIT", 25)


FEATURES: dict[str, dict[str, str]] = {
    "dashboard.view": {"name": "CRM dashboard", "area": "dashboard"},
    "leads.manage": {"name": "Lead management", "area": "leads"},
    "leads.pipeline": {"name": "Lead pipeline", "area": "leads"},
    "leads.custom_fields": {"name": "Custom lead fields", "area": "leads"},
    "leads.custom_forms": {"name": "Custom lead forms", "area": "leads"},
    "leads.page_customization": {"name": "Lead page customization", "area": "leads"},
    "leads.export": {"name": "Lead export", "area": "leads"},
    "customers.manage": {"name": "Customer management", "area": "customers"},
    "customers.communication_history": {"name": "Customer communication history", "area": "customers"},
    "customers.customer_360": {"name": "Customer 360", "area": "customers"},
    "tasks.manage": {"name": "Task management", "area": "tasks"},
    "communication.whatsapp_individual": {"name": "Individual WhatsApp messaging", "area": "communication"},
    "communication.email_individual": {"name": "Individual email messaging", "area": "communication"},
    "communication.whatsapp_bulk": {"name": "Bulk WhatsApp messaging", "area": "communication"},
    "communication.whatsapp_inbox": {"name": "WhatsApp inbox", "area": "communication"},
    "communication.history": {"name": "Message history", "area": "communication"},
    "campaigns.manage": {"name": "WhatsApp campaigns", "area": "campaigns"},
    "campaigns.export": {"name": "Campaign and audience export", "area": "campaigns"},
    "ai.lead_scoring": {"name": "AI lead scoring", "area": "ai"},
    "ai.message_generation": {"name": "AI message generation", "area": "ai"},
    "ai.summaries": {"name": "AI summaries", "area": "ai"},
    "ai.rescoring": {"name": "AI lead rescoring", "area": "ai"},
    "ai.assistant": {"name": "AI assistant", "area": "ai"},
    "ai.followups": {"name": "AI follow-ups", "area": "ai"},
    "ai.confirmed_actions": {"name": "Confirmed CRM actions", "area": "ai"},
    "workflows.basic": {"name": "Basic workflows", "area": "workflows"},
    "workflows.advanced": {"name": "Advanced workflows", "area": "workflows"},
    "reports.basic": {"name": "CRM reports", "area": "reports"},
    "reports.advanced": {"name": "Advanced reports", "area": "reports"},
    "reports.pro_insights": {"name": "Service, loss and performer insights", "area": "reports"},
    "reports.export": {"name": "Report export", "area": "reports"},
    "employees.manage": {"name": "Employee management", "area": "employees"},
    "employees.custom_roles": {"name": "Custom roles and permissions", "area": "employees"},
    "branches.manage": {"name": "Branch and department management", "area": "organization"},
    "integrations.whatsapp": {"name": "WhatsApp Business integration", "area": "integrations"},
    "integrations.gmail": {"name": "Gmail integration", "area": "integrations"},
    "integrations.webhooks": {"name": "Inbound webhooks", "area": "integrations"},
    "integrations.connected_sources": {"name": "Connected product sources", "area": "integrations"},
    "integrations.voice_ai": {"name": "Voice AI integration", "area": "integrations"},
}


STARTER_FEATURES = {
    "dashboard.view", "leads.manage", "leads.pipeline", "leads.custom_fields",
    "leads.custom_forms", "leads.export", "customers.manage", "tasks.manage",
    "communication.whatsapp_individual", "communication.email_individual",
    "communication.history", "workflows.basic", "reports.basic", "employees.manage",
    "integrations.whatsapp", "integrations.webhooks",
}
GROWTH_FEATURES = STARTER_FEATURES | {
    "leads.page_customization", "customers.communication_history",
    "communication.whatsapp_bulk", "communication.whatsapp_inbox", "campaigns.manage",
    "ai.lead_scoring", "ai.message_generation", "ai.summaries", "workflows.advanced",
    "reports.advanced", "reports.export",
    "integrations.gmail",
}
PRO_FEATURES = GROWTH_FEATURES | {
    "customers.customer_360", "campaigns.export", "ai.rescoring", "ai.assistant",
    "ai.followups", "employees.custom_roles", "branches.manage",
    "reports.pro_insights",
    "integrations.connected_sources", "integrations.voice_ai",
}
BUSINESS_FEATURES = PRO_FEATURES | {"ai.confirmed_actions"}


PLAN_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "code": "starter", "name": "Starter", "monthly_price_paise": 99_900,
        "annual_price_paise": 999_000, "sort_order": 1, "features": STARTER_FEATURES,
        "limits": {"admins": 1, "employees": 1, "active_users": 2, "records": 5_000,
                   "storage_bytes": 2 * 1024**3, "custom_fields": 10, "custom_forms": 1,
                   "workflows": 2, "ai_credits": 100, "campaign_contacts": 0, "branches": 1},
    },
    {
        "code": "growth", "name": "Growth", "monthly_price_paise": 299_900,
        "annual_price_paise": 2_999_000, "sort_order": 2, "features": GROWTH_FEATURES,
        "limits": {"admins": 1, "employees": 1, "active_users": 2, "records": 25_000,
                   "storage_bytes": 10 * 1024**3, "custom_fields": 50, "custom_forms": 5,
                   "workflows": 15, "ai_credits": 500, "campaign_contacts": 2_500, "branches": 1},
    },
    {
        "code": "pro", "name": "Pro", "monthly_price_paise": 699_900,
        "annual_price_paise": 6_999_000, "sort_order": 3, "features": PRO_FEATURES,
        "limits": {"admins": 1, "employees": 1, "active_users": 2, "records": 100_000,
                   "storage_bytes": 50 * 1024**3, "custom_fields": 200, "custom_forms": 20,
                   "workflows": 50, "ai_credits": 3_000, "campaign_contacts": 15_000, "branches": 5},
    },
    {
        "code": "business", "name": "Business", "monthly_price_paise": 1_499_900,
        "annual_price_paise": 14_999_000, "sort_order": 4, "features": BUSINESS_FEATURES,
        "limits": {"admins": 1, "employees": 1, "active_users": 2, "records": 300_000,
                   "storage_bytes": 150 * 1024**3, "custom_fields": BUSINESS_CUSTOM_FIELDS,
                   "custom_forms": BUSINESS_CUSTOM_FORMS, "workflows": 200,
                   "ai_credits": 10_000, "campaign_contacts": 50_000,
                   "branches": BUSINESS_BRANCHES},
    },
)

PLANS = {plan["code"]: plan for plan in PLAN_DEFINITIONS}


AI_CREDIT_COSTS = {
    "lead_scoring": 1,
    "lead_classification": 1,
    "lead_rescoring": 1,
    "message_generation": 2,
    "summary": 2,
    "conversation_summary": 2,
    "followup_draft": 2,
    "assistant_question": 5,
    "crm_data_question": 5,
    "next_action_suggestion": 5,
    "confirmed_crm_action": 10,
}


def public_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-safe plan definition without mutable shared sets."""
    return {
        "code": plan["code"],
        "name": plan["name"],
        "monthly_price_paise": plan["monthly_price_paise"],
        "annual_price_paise": plan["annual_price_paise"],
        "sort_order": plan["sort_order"],
        "features": sorted(plan["features"]),
        "limits": dict(plan["limits"]),
    }
