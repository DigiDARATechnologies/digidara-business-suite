"""Monthly Automation plans and their limits (revised pricing, Oct 2026).

Plans sell capacity: AI replies per month (billing_service), knowledge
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


def check_channel(db: Session, tenant_id: str, channel: str) -> None:
    if channel == "website":
        return  # website chat is included on every plan
    tenant = db.get(Tenant, tenant_id)
    slots = channel_slots(tenant)
    if slots is None:
        return
    if social_channels_used(db, tenant_id, excluding=channel) + 1 > slots:
        rupees = EXTRA_CHANNEL_PAISE // 100
        raise _deny(
            f"Your plan includes {slots} channel{'s' if slots != 1 else ''} besides website chat. "
            f"Add {channel.title()} as an extra channel for Rs {rupees}/month (contact DigiDARA) or upgrade your plan."
        )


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
