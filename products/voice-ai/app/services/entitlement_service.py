"""Per-organization subscription/quota enforcement for outbound calling.

Reads the denormalized subscription_status/current_period_start columns on
organizations directly (kept in sync by app/api/billing.py's webhook
handler) so the check on every call-placement is a single-row lookup, no
join, matching the existing is_suppressed check it sits next to in
app/services/telephony_service.start_outbound_call.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

ACTIVE_STATUSES = {"active", "trialing"}


def _current_period_start(org: dict, now: datetime) -> datetime:
    """The paid billing period start if one exists, else calendar-month-to-date."""
    period_start = org.get("current_period_start")
    if period_start:
        return period_start
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def check_call_quota(db, organization_id: int) -> Optional[str]:
    """Return None if the org may place another call, else a reason string.

    Reasons: "subscription_inactive" (status isn't active/trialing) or
    "quota_exceeded" (calls already placed this period meet the plan limit).
    """
    cursor = db.cursor()
    cursor.execute(
        "SELECT subscription_status, monthly_call_limit, current_period_start "
        "FROM organizations WHERE id=%s",
        (organization_id,),
    )
    org = cursor.fetchone()
    if not org:
        return "subscription_inactive"
    if org.get("subscription_status") not in ACTIVE_STATUSES:
        return "subscription_inactive"

    limit = org.get("monthly_call_limit")
    if not limit or limit <= 0:
        return None

    period_start = _current_period_start(org, datetime.utcnow())
    cursor.execute(
        "SELECT COUNT(*) AS total FROM call_logs "
        "WHERE organization_id=%s AND created_at>=%s",
        (organization_id, period_start),
    )
    count = (cursor.fetchone() or {}).get("total", 0)
    if count >= limit:
        return "quota_exceeded"
    return None
