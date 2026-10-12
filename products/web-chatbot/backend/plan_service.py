"""Monthly Automation plans (approved launch pricing, Oct 2026) and their limits.

Starter / Pro / Premium are Razorpay subscriptions; every paid month credits the
plan's AI tokens to tenants.token_balance once (subscription_service). Token
packs stay available as top-ups. Tenants on the original prepaid model
("free") get Starter limits for anything NEW they create; what they already
have keeps working.
"""
from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from billing_plans import PLANS
from models import KnowledgeSource, Tenant

PRO_CHANNELS = {"instagram", "messenger"}


def plan_for(tenant: Tenant | None) -> dict:
    code = tenant.plan if tenant and tenant.subscription_status == "active" else "starter"
    return next((plan for plan in PLANS if plan["code"] == code), PLANS[0])


def _deny(message: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=message)


def check_channel(db: Session, tenant_id: str, channel: str) -> None:
    plan = plan_for(db.get(Tenant, tenant_id))
    if channel in PRO_CHANNELS and channel not in plan["channels"]:
        raise _deny(f"{channel.title()} is available on the Pro and Premium plans. Upgrade in Billing.")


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
