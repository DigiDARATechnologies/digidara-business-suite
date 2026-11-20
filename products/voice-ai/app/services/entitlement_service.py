"""Per-tenant subscription/quota enforcement for outbound calling.

Reads the denormalized subscription_status/current_period_* columns on
tenants directly (kept in sync by app/api/billing.py's webhook
handler) so the check on every call-placement is a single-row lookup, no
join, matching the existing is_suppressed check it sits next to in
app/services/telephony_service.start_outbound_call.

BUG-017: nothing used to enforce a time limit. A self-service workspace was a
perpetual 10,000-calls-a-month free trial (status 'trialing' and a limit both
column defaults, current_period_end never read), and a lapsed subscription kept
dialing unless a webhook happened to arrive. Now:

* a workspace created by signup gets a real trial (TRIAL_DAYS, default 14) and a
  trial-sized allowance (TRIAL_CALL_LIMIT, default 100) -- see trial_terms();
* an active/trialing tenant whose current_period_end has passed is blocked as
  "subscription_inactive", with or without a webhook;
* the monthly allowance is counted from the start of the *current* month (or the
  period start if that is later), so a stale period start can no longer make a
  paying tenant's count accumulate across months;
* workspaces that predate this have no period end and are grandfathered
  (unchanged) until an operator sets one. ENTITLEMENT_STRICT_PERIOD=1 turns a
  missing period end on a 'trialing' tenant into "subscription_inactive" too.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Optional

ACTIVE_STATUSES = {"active", "trialing"}
DEFAULT_TRIAL_DAYS = 14
DEFAULT_TRIAL_CALL_LIMIT = 100
DEFAULT_TRIAL_MINUTE_LIMIT = 30


def _env_int(name: str, default: int) -> int:
    try:
        return max(0, int(os.getenv(name, "").strip()))
    except ValueError:
        return default


def trial_terms() -> tuple:
    """(days, call_limit) granted to a newly created self-service workspace."""
    return _env_int("TRIAL_DAYS", DEFAULT_TRIAL_DAYS), _env_int("TRIAL_CALL_LIMIT", DEFAULT_TRIAL_CALL_LIMIT)


def trial_minutes() -> int:
    """AI call minutes in a new workspace's free trial (30 since the 2026-10-17 pricing review)."""
    return _env_int("TRIAL_MINUTE_LIMIT", DEFAULT_TRIAL_MINUTE_LIMIT)


PENDING_APPROVAL = "pending_approval"


def signup_approval_required() -> bool:
    """While SIGNUP_APPROVAL_REQUIRED is on, new self-service workspaces cannot
    place calls until a DigiDARA admin approves them (pre-launch promotion)."""
    return os.getenv("SIGNUP_APPROVAL_REQUIRED", "").strip().lower() in {"1", "true", "yes", "on"}


def new_workspace_status() -> str:
    """subscription_status for a newly created self-service workspace."""
    return PENDING_APPROVAL if signup_approval_required() else "trialing"


def _strict_period() -> bool:
    return os.getenv("ENTITLEMENT_STRICT_PERIOD", "").strip().lower() in {"1", "true", "yes", "on"}


def _current_period_start(org: dict, now: datetime) -> datetime:
    """Start of the window the monthly allowance is counted over.

    The allowance is per calendar month, so the window never starts before the
    first of this month, even when a (possibly stale) billing period began
    earlier -- otherwise the count would accumulate across months."""
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    period_start = org.get("current_period_start")
    if period_start and period_start > month_start:
        return period_start
    return month_start


def check_call_quota(db, tenant_id: int) -> Optional[str]:
    """Return None if the org may place another call, else a reason string.

    Reasons: "subscription_inactive" (status isn't active/trialing, or the paid /
    trial period has ended) or "quota_exceeded" (calls already placed this period
    meet the plan limit).
    """
    cursor = db.cursor()
    cursor.execute(
        "SELECT status, plan_code, subscription_status, monthly_call_limit, monthly_minute_limit, current_period_start, current_period_end "
        "FROM tenants WHERE id=%s",
        (tenant_id,),
    )
    org = cursor.fetchone()
    if not org:
        return "subscription_inactive"
    if (org.get("status") or "active") != "active":
        return "subscription_inactive"  # deleted/suspended workspace: no plan dials, legacy included
    status = org.get("subscription_status")
    if org.get("plan_code") == "legacy":
        return None  # workspaces from before billing keep unlimited calling
    if status == PENDING_APPROVAL:
        return "approval_pending"
    if status not in ACTIVE_STATUSES:
        return "subscription_inactive"

    now = datetime.utcnow()
    period_end = org.get("current_period_end")
    if period_end is not None:
        if now >= period_end:
            return "subscription_inactive"
    elif status == "trialing" and _strict_period():
        return "subscription_inactive"

    period_start = _current_period_start(org, now)
    minute_limit = org.get("monthly_minute_limit")
    if minute_limit and minute_limit > 0:
        from app.services.plan_service import minutes_used

        from app.services.plan_service import topup_minutes

        allowance = minute_limit + topup_minutes(db, tenant_id, period_start)
        return "quota_exceeded" if minutes_used(db, tenant_id, period_start) >= allowance else None

    limit = org.get("monthly_call_limit")
    if not limit or limit <= 0:
        return None

    cursor.execute(
        "SELECT COUNT(*) AS total FROM call_logs "
        "WHERE tenant_id=%s AND created_at>=%s",
        (tenant_id, period_start),
    )
    count = (cursor.fetchone() or {}).get("total", 0)
    if count >= limit:
        return "quota_exceeded"
    return None
