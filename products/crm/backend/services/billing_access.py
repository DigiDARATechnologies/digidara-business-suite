"""Workspace access phases for every tenant (catalogue v2 and legacy).

    full       -> active trial, active/authenticated subscription, exempt
    grace      -> autopay payment failed: full access for 3 days (red banner)
    read_only  -> then 7 days: view data, only Settings/billing editable
    locked     -> then: Admin is sent to billing, Employees see "inactive"

The same sequence applies when a trial, a paid period (including old
payment-page purchases) or a cancelled subscription ends: full access until
the end date, then 7 days read-only, then locked.

Locking is a new behaviour. It only starts once BILLING_LOCK_START is set
(an ISO date). Workspaces whose access ended before that date still get the
full 7-day read-only window counted from BILLING_LOCK_START, so a deploy
never locks anyone without warning. Without the setting nobody is locked
(today's read-only behaviour is kept).
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any

PAYMENT_GRACE = timedelta(days=3)
READ_ONLY_WINDOW = timedelta(days=7)
RENEWAL_LEEWAY = timedelta(days=1)  # a renewal webhook can arrive a little late
FIRST_CHARGE_WINDOW = timedelta(days=3)  # mandate authorised, first debit pending
EXPIRY_WARNING = timedelta(days=7)
DEFAULT_TRIAL = timedelta(days=7)

FAILED_STATUSES = {"past_due", "pending", "halted"}
ENDED_STATUSES = {"cancelled", "completed", "expired", "unpaid"}


def lock_start() -> datetime | None:
    raw = os.getenv("BILLING_LOCK_START", "").strip()
    if not raw:
        return None
    try:
        value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return value.replace(tzinfo=None) if value.tzinfo else value


def _naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=None) if value.tzinfo else value


def trial_end(tenant: Any) -> datetime | None:
    created = _naive(getattr(tenant, "created_at", None))
    return (_naive(getattr(tenant, "trial_ends_at", None))
            or _naive(getattr(tenant, "current_period_end", None))
            or (created + DEFAULT_TRIAL if created else None))


def _ended(access_ended_at: datetime, now: datetime, reason: str) -> dict[str, Any]:
    start = lock_start()
    lock_at = max(access_ended_at, start) + READ_ONLY_WINDOW if start else None
    phase = "locked" if lock_at and now >= lock_at else "read_only"
    return {"phase": phase, "reason": reason, "access_ends_at": access_ended_at,
            "lock_at": lock_at, "grace_ends_at": None}


def evaluate(tenant: Any, now: datetime | None = None, *, status: str | None = None,
             period_end: datetime | None = None) -> dict[str, Any]:
    """Return {phase, reason, access_ends_at, lock_at, grace_ends_at}.

    ``status``/``period_end`` let callers pass values they already normalised
    (e.g. the legacy adapter); by default they are read from the tenant.
    """
    now = _naive(now) or datetime.utcnow()
    status = (status or getattr(tenant, "subscription_status", None) or "trialing").lower()
    period_end = _naive(period_end if period_end is not None else getattr(tenant, "current_period_end", None))

    def full(reason: str, ends: datetime | None = None, grace_ends: datetime | None = None):
        return {"phase": "grace" if grace_ends else "full", "reason": reason,
                "access_ends_at": ends, "lock_at": None, "grace_ends_at": grace_ends}

    if bool(getattr(tenant, "billing_exempt", False)) or status == "exempt":
        return full("exempt")
    if status == "testing":
        return full("testing")
    if status == "suspended":
        # Administrative suspension keeps the historical read-only behaviour.
        return {"phase": "read_only", "reason": "suspended", "access_ends_at": None,
                "lock_at": None, "grace_ends_at": None}

    if status in FAILED_STATUSES:
        since = _naive(getattr(tenant, "billing_issue_since", None)) or period_end or now
        grace_ends = since + PAYMENT_GRACE
        if now < grace_ends:
            return full("payment_failed", grace_ends, grace_ends)
        return _ended(grace_ends, now, "payment_failed")

    if status in {"trialing", "legacy"}:
        ends = (_naive(getattr(tenant, "trial_ends_at", None)) or period_end
                or trial_end(tenant) or now)
        if now < ends:
            return full("trial", ends)
        return _ended(ends, now, "trial_ended")

    if status == "authenticated":
        first_charge = period_end or _naive(getattr(tenant, "trial_ends_at", None)) or now
        ends = first_charge + FIRST_CHARGE_WINDOW
        if now < first_charge:
            return full("trial" if getattr(tenant, "trial_ends_at", None) else "awaiting_first_charge", first_charge)
        if now < ends:
            return full("awaiting_first_charge", ends)
        return _ended(ends, now, "first_charge_missing")

    if status == "active":
        if period_end is None:
            return full("active")
        ends = period_end + RENEWAL_LEEWAY
        if now < ends:
            return full("active", period_end)
        return _ended(ends, now, "period_ended")

    # cancelled / completed / expired / unpaid / anything unknown
    ends = period_end or _naive(getattr(tenant, "updated_at", None)) or now
    if now < ends:
        return full("cancelled_until_period_end", ends)
    return _ended(ends, now, "subscription_ended")


def is_read_only(access: dict[str, Any]) -> bool:
    return access["phase"] in {"read_only", "locked"}
