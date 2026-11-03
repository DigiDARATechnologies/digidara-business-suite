"""Monthly Automation plans and their limits (revised pricing, Oct 2026).

Plans sell capacity: AI tokens per month (billing_service), knowledge
documents, and how many social channels (WhatsApp / Instagram / Messenger) a
workspace may run on top of website chat. Extra channels are a paid add-on
(tenants.extra_channel_slots), so nobody has to upgrade just for one channel.

Which limits apply:
- plan 'legacy' (our own workspaces): unlimited
- an active subscription: that plan
- a running 14-day trial: Pro limits
- anything else (no plan, ended trial, cancelled): Starter limits for anything
  NEW they create; what they already have keeps working.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from billing_plans import EXTRA_CHANNEL_PAISE, LEGACY_PLAN, PLANS, get_plan
from models import Agent, KnowledgeSource, Tenant


def trial_active(tenant: Tenant | None) -> bool:
    ends = getattr(tenant, "trial_ends_at", None) if tenant else None
    return bool(ends and ends > datetime.utcnow())


def plan_for(tenant: Tenant | None) -> dict:
    if tenant is not None and tenant.plan == "legacy":
        return LEGACY_PLAN
    if tenant is not None and tenant.subscription_status == "active":
        snapshot = getattr(tenant, "pricing_snapshot", None)
        if isinstance(snapshot, dict) and snapshot.get("code") == tenant.plan:
            return snapshot
        return get_plan(tenant.plan) or PLANS[0]
    if trial_active(tenant):
        return get_plan("pro")
    return PLANS[0]


def channel_slots(tenant: Tenant | None) -> int | None:
    """Social channels this workspace may run (None = unlimited)."""
    included = plan_for(tenant)["social_channels"]
    if included is None:
        return None
    return included + int(getattr(tenant, "extra_channel_slots", 0) or 0)


def social_channels_used(db: Session, tenant_id: str, excluding: str | None = None) -> int:
    query = select(func.count()).select_from(Agent).where(Agent.tenant_id == tenant_id, Agent.channel != "website")
    if excluding:
        query = query.where(Agent.channel != excluding)
    return int(db.scalar(query) or 0)


def _deny(message: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=message)


def channel_policy(tenant: Tenant | None) -> dict:
    plan = plan_for(tenant)
    # Older paid catalogue included website in addition to social slots.
    old = "channel_limit" not in plan
    return {"allowed": plan.get("allowed_channels", ["website", "whatsapp", "instagram", "messenger"]),
            "limit": channel_slots(tenant) if not old else (None if channel_slots(tenant) is None else channel_slots(tenant) + 1)}


def selected_channels(db: Session, tenant: Tenant) -> list[str]:
    policy = channel_policy(tenant)
    choices = getattr(tenant, "enabled_channels", None)
    if choices is None:
        choices = list(db.scalars(select(Agent.channel).where(Agent.tenant_id == tenant.id).order_by(Agent.id)))
    choices = [c for c in choices if c in policy["allowed"]]
    return choices if policy["limit"] is None else choices[:policy["limit"]]


def check_channel(db: Session, tenant_id: str, channel: str) -> None:
    tenant = db.get(Tenant, tenant_id)
    policy = channel_policy(tenant)
    if channel not in policy["allowed"]:
        raise _deny("This plan does not include this platform. Choose another plan in Billing.")
    plan = plan_for(tenant)
    old = "channel_limit" not in plan
    if old and channel == "website":
        return
    if not old and getattr(tenant, "enabled_channels", None) is not None and channel in selected_channels(db, tenant):
        return  # Disabled older agents need not be deleted to use a selected platform.
    query = select(func.count()).select_from(Agent).where(Agent.tenant_id == tenant_id, Agent.channel != channel)
    if old:
        query = query.where(Agent.channel != "website")
    limit = channel_slots(tenant)
    if limit is not None and int(db.scalar(query) or 0) + 1 > limit:
        raise _deny(f"Your plan includes {limit} selectable platforms. Remove a platform, add an extra channel or upgrade your plan.")


def check_document(db: Session, tenant_id: str, agent_id: str, source_name: str) -> None:
    limit = plan_for(db.get(Tenant, tenant_id))["documents"]
    if limit is None:
        return
    replacing = db.scalar(
        select(KnowledgeSource.id).where(KnowledgeSource.agent_id == agent_id, KnowledgeSource.source_name == source_name)
    )
    if replacing:
        return  # re-uploading the same name replaces it
    used = db.scalar(select(func.count()).select_from(KnowledgeSource).where(KnowledgeSource.tenant_id == tenant_id)) or 0
    if used >= limit:
        raise _deny(f"Your plan includes {limit} knowledge documents. Upgrade in Billing to add more.")
