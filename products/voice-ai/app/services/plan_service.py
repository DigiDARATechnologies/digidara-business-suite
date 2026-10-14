"""Voice AI plan catalogue and plan limits (approved launch pricing, Oct 2026).

Starter / Pro / Premium, metered in AI call minutes. Prices exclude GST.
`plans` rows are kept in step with PLAN_CATALOG at startup (app/database/db.py);
a workspace's limits come from its tenants.plan_code. Workspaces on a code that
is not in the catalogue (trials, the retired 'growth'/'scale' plans, legacy
'professional') are not limited by seats/campaigns/numbers here -- only by the
minute/call allowance on the tenant row, exactly as before.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

PLAN_CATALOG: list[dict[str, Any]] = [
    {"code": "starter", "name": "Starter", "price_inr_paise": 249_900, "monthly_minute_limit": 500,
     "overage_paise_per_min": 600, "seat_limit": 2, "campaign_limit": 1, "phone_number_limit": 0, "sort_order": 1},
    {"code": "pro", "name": "Pro", "price_inr_paise": 799_900, "monthly_minute_limit": 2_000,
     "overage_paise_per_min": 500, "seat_limit": 5, "campaign_limit": None, "phone_number_limit": 1, "sort_order": 2},
    {"code": "premium", "name": "Premium", "price_inr_paise": 1_999_900, "monthly_minute_limit": 6_000,
     "overage_paise_per_min": 400, "seat_limit": 20, "campaign_limit": None, "phone_number_limit": 3, "sort_order": 3},
]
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
    limit = _limit(plan_for_tenant(db, tenant_id), "seat_limit")
    if limit is None:
        return
    cursor = db.cursor()
    cursor.execute("SELECT COUNT(*) AS total FROM app_users WHERE tenant_id=%s AND is_active=1", (tenant_id,))
    if int((cursor.fetchone() or {}).get("total") or 0) >= limit:
        raise PlanLimitError(f"Your plan includes {limit} team users. Upgrade your plan to add more.")


def check_campaign_available(db: Any, tenant_id: int) -> None:
    limit = _limit(plan_for_tenant(db, tenant_id), "campaign_limit")
    if limit is None:
        return
    cursor = db.cursor()
    cursor.execute("SELECT COUNT(*) AS total FROM campaigns WHERE tenant_id=%s", (tenant_id,))
    if int((cursor.fetchone() or {}).get("total") or 0) >= limit:
        raise PlanLimitError(f"Your plan includes {limit} campaign{'s' if limit != 1 else ''}. Upgrade to Pro for unlimited campaigns.")


def check_phone_number_available(db: Any, tenant_id: int) -> None:
    plan = plan_for_tenant(db, tenant_id)
    limit = _limit(plan, "phone_number_limit")
    if limit is None:
        return
    if limit == 0:
        raise PlanLimitError("Starter uses the shared calling number. Upgrade to Pro to get your own number.")
    cursor = db.cursor()
    cursor.execute(
        "SELECT COUNT(*) AS total FROM plivo_compliance_applications "
        "WHERE tenant_id=%s AND provisioned_number IS NOT NULL",
        (tenant_id,),
    )
    if int((cursor.fetchone() or {}).get("total") or 0) >= limit:
        raise PlanLimitError(f"Your plan includes {limit} calling number{'s' if limit != 1 else ''}. Upgrade to add more.")
