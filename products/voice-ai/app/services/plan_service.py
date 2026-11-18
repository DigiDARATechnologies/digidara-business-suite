"""Voice AI plan catalogue and plan limits (approved launch pricing, Oct 2026).

Starter / Pro / Growth / Premium, metered in AI call minutes. Prices exclude GST.
`plans` rows are kept in step with PLAN_CATALOG at startup (app/database/db.py);
a workspace's limits come from its tenants.plan_code. Workspaces on a code that
is not in the catalogue (trials, the retired 'growth'/'scale' plans (new Growth uses growth_2026), legacy
'professional') are not limited by seats/campaigns/numbers here -- only by the
minute/call allowance on the tenant row, exactly as before.
"""
from __future__ import annotations

from datetime import datetime
import os
from typing import Any, Optional

PLAN_CATALOG: list[dict[str, Any]] = [
    {"code": "starter", "name": "Starter", "price_inr_paise": 149_900, "monthly_minute_limit": 200,
     "overage_paise_per_min": 900, "seat_limit": 1, "campaign_limit": 2, "bulk_calling": False, "phone_number_limit": 0, "sort_order": 1},
    {"code": "pro", "name": "Pro", "price_inr_paise": 499_900, "monthly_minute_limit": 700,
     "overage_paise_per_min": 800, "seat_limit": 2, "campaign_limit": 10, "bulk_calling": True, "phone_number_limit": 0, "sort_order": 2},
    {"code": "growth_2026", "name": "Growth", "price_inr_paise": 799_900, "monthly_minute_limit": 1_150,
     "overage_paise_per_min": 800, "seat_limit": 3, "campaign_limit": None, "bulk_calling": True, "phone_number_limit": 0, "sort_order": 3},
    {"code": "premium", "name": "Premium", "price_inr_paise": 1_299_900, "monthly_minute_limit": 1_900,
     "overage_paise_per_min": 750, "seat_limit": 3, "campaign_limit": None, "bulk_calling": True, "phone_number_limit": 0, "sort_order": 4},
]
PLANS = {plan["code"]: plan for plan in PLAN_CATALOG}
RETIRED_CODES = ("growth", "scale")


class PlanLimitError(Exception):
    """A plan limit blocks the action; the message is shown to the user."""


def plan_for_tenant(db: Any, tenant_id: int) -> Optional[dict]:
    cursor = db.cursor()
    # Two lookups instead of a JOIN: tenants and plans use different column
    # collations on the server, and comparing them raises MySQL error 1267.
    cursor.execute(
        "SELECT plan_code FROM tenants WHERE id=%s AND subscription_status='active'",
        (tenant_id,),
    )
    tenant = cursor.fetchone()
    if not isinstance(tenant, dict) or not tenant.get("plan_code"):
        return None
    cursor.execute("SELECT * FROM plans WHERE code=%s", (tenant["plan_code"],))
    row = cursor.fetchone()
    return row if isinstance(row, dict) else None


LEGACY_PLAN_CODE = "legacy"
TRIAL_STATUSES = {"trialing", "pending_approval"}


def limits_for_tenant(db: Any, tenant_id: int) -> Optional[dict]:
    """The plan whose limits apply to this workspace, or None for unlimited.

    - plan_code 'legacy' (workspaces from before billing): unlimited.
    - an active subscription: that plan.
    - a trial (or a trial awaiting approval): Pro features; its minutes are
      capped separately by the trial minute limit.
    - anything else (ended trial, cancelled, unpaid): Starter limits.
    """
    cursor = db.cursor()
    cursor.execute("SELECT plan_code, subscription_status, pricing_snapshot FROM tenants WHERE id=%s", (tenant_id,))
    tenant = cursor.fetchone()
    if not isinstance(tenant, dict):
        return None
    code, status = tenant.get("plan_code"), tenant.get("subscription_status")
    if code == LEGACY_PLAN_CODE:
        return None
    if status == "active" and code in PLANS:
        import json
        snapshot = tenant.get("pricing_snapshot")
        if isinstance(snapshot, str):
            snapshot = json.loads(snapshot)
        if isinstance(snapshot, dict) and snapshot.get("code") == code:
            return snapshot
        return PLANS[code]
    if status in TRIAL_STATUSES:
        return PLANS["pro"]
    return PLANS["starter"]


# Pricing review 2026-10-17 (option A): plans keep their prices with fewer
# minutes, and packs have one price list for every plan -- the old packs at
# the plan's Rs 5-7/min rate cost more to serve than they earned.
MINUTE_PACKS = ((100, 90_000), (500, 400_000), (1000, 750_000))  # (minutes, price in paise)
MINUTE_PACK_SIZES = tuple(minutes for minutes, _ in MINUTE_PACKS)


def minute_packs(db: Any, tenant_id: int) -> list[dict]:
    """Extra-minute packs for this workspace. Empty for unlimited (legacy)
    workspaces, which never run out."""
    plan = limits_for_tenant(db, tenant_id)
    if plan is None or not plan.get("overage_paise_per_min"):
        return []
    return [
        {"minutes": m, "price_paise": price, "rate_paise": price // m}
        for m, price in MINUTE_PACKS
    ]


def topup_minutes(db: Any, tenant_id: int, since: datetime) -> int:
    """Minutes from paid packs bought in the current period (they expire with it)."""
    cursor = db.cursor()
    cursor.execute(
        "SELECT COALESCE(SUM(minutes),0) AS total FROM minute_topups "
        "WHERE tenant_id=%s AND status='paid' AND paid_at>=%s",
        (tenant_id, since),
    )
    return int((cursor.fetchone() or {}).get("total") or 0)


def minutes_used(db: Any, tenant_id: int, since: datetime) -> int:
    """Billable minutes: each call rounded up to the next whole minute."""
    cursor = db.cursor()
    cursor.execute(
        "SELECT COALESCE(SUM(CEIL(GREATEST(COALESCE(duration,0),0)/60)),0) AS minutes "
        "FROM call_logs WHERE tenant_id=%s AND created_at>=%s",
        (tenant_id, since),
    )
    return int((cursor.fetchone() or {}).get("minutes") or 0)


def _limit(plan: Optional[dict], key: str) -> Optional[int]:
    if not plan:
        return None
    value = plan.get(key)
    return None if value is None else int(value)


def check_seat_available(db: Any, tenant_id: int) -> None:
    limit = _limit(limits_for_tenant(db, tenant_id), "seat_limit")
    if limit is None:
        return
    cursor = db.cursor()
    cursor.execute("SELECT COUNT(*) AS total FROM app_users WHERE tenant_id=%s AND is_active=1 AND role_code<>'platform_admin'", (tenant_id,))
    if int((cursor.fetchone() or {}).get("total") or 0) >= limit:
        raise PlanLimitError(f"Your plan includes {limit} team users. Upgrade your plan to add more.")


def check_campaign_available(db: Any, tenant_id: int) -> None:
    limit = _limit(limits_for_tenant(db, tenant_id), "campaign_limit")
    if limit is None:
        return
    cursor = db.cursor()
    cursor.execute("SELECT COUNT(*) AS total FROM campaigns WHERE tenant_id=%s", (tenant_id,))
    if int((cursor.fetchone() or {}).get("total") or 0) >= limit:
        raise PlanLimitError(f"Your plan includes {limit} campaign{'s' if limit != 1 else ''}. Upgrade your plan for more campaigns.")


def check_bulk_calling_available(db: Any, tenant_id: int) -> None:
    plan = limits_for_tenant(db, tenant_id)
    if plan is not None and not plan.get("bulk_calling"):
        raise PlanLimitError("Bulk calling is available on the Pro, Growth and Premium plans. Upgrade your plan to use it.")


def phone_number_price_paise() -> int:
    """Monthly price of one dedicated calling number (Plivo charges us ~Rs 200)."""
    try:
        return max(0, int(os.getenv("PHONE_NUMBER_PRICE_PAISE", "").strip() or 29_900))
    except ValueError:
        return 29_900


def phone_number_slots(db: Any, tenant_id: int) -> int:
    """Live paid number slots (number_slot_service)."""
    from app.services.number_slot_service import live_slot_count

    return live_slot_count(db, tenant_id)


def check_phone_number_available(db: Any, tenant_id: int) -> None:
    """Dedicated numbers are a paid monthly add-on on every plan, trials included:
    a workspace may hold only as many numbers as it has paid slots."""
    slots = phone_number_slots(db, tenant_id)
    cursor = db.cursor()
    cursor.execute(
        "SELECT COUNT(*) AS total FROM plivo_compliance_applications "
        "WHERE tenant_id=%s AND provisioned_number IS NOT NULL",
        (tenant_id,),
    )
    if int((cursor.fetchone() or {}).get("total") or 0) >= slots:
        rupees = phone_number_price_paise() // 100
        raise PlanLimitError(
            f"A dedicated calling number is an add-on at Rs {rupees}/month. "
            "Add one in Usage & Billing (or contact DigiDARA) first."
        )
