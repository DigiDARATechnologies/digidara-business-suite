"""Razorpay autopay configuration: prices, GST and plan IDs in one place.

Every amount here is an integer number of paise. The browser only ever sends
a plan code; the server derives the Razorpay plan ID and the amount from this
module. Plan IDs come from server environment variables only -- this app never
creates Razorpay plans.

Cycles: only "monthly" is offered today. A yearly cycle can be added later by
adding its suffix to ``CYCLE_ENV_SUFFIX`` and the matching env plan IDs; every
caller already passes ``cycle`` explicitly.
"""
from __future__ import annotations

import logging
import os
from typing import Any

from services.subscription_catalog import PLANS as CATALOGUE

log = logging.getLogger(__name__)

GST_PERCENT = 18
PLAN_ORDER = ("starter", "growth", "pro", "business")
DEFAULT_CYCLE = "monthly"
CYCLE_ENV_SUFFIX = {"monthly": "M"}  # later: {"yearly": "Y"}
OFFERED_CYCLES = ("monthly",)  # the UI shows only these

SUBSCRIPTION_TOTAL_COUNT = 36  # 3 years of monthly charges per mandate
DUPLICATE_REUSE_MINUTES = 30
# Razorpay may ask the bank for approval on every debit above this amount
# (UPI AutoPay / e-mandate additional-factor limit).
HIGH_VALUE_MANDATE_PAISE = 1_500_000

# The old account-level plan that the two pre-autopay Pro subscriptions use.
LEGACY_RAZORPAY_PLAN_IDS = frozenset({"plan_TynyXfHvl6KA6d"})


def _env(*names: str) -> str:
    for name in names:
        value = (os.getenv(name) or "").strip()
        if value:
            return value
    return ""


def key_id() -> str:
    return _env("RZP_KEY_ID", "BILLING_RAZORPAY_KEY_ID", "RAZORPAY_KEY_ID", "RAZORPAY_KEY")


def key_secret() -> str:
    return _env("RZP_KEY_SECRET", "BILLING_RAZORPAY_KEY_SECRET", "RAZORPAY_KEY_SECRET", "RAZORPAY_SECRET")


def webhook_secret() -> str:
    return _env("RZP_CRM_WEBHOOK_SECRET", "RAZORPAY_WEBHOOK_SECRET")


def charge_prorated_upgrade() -> bool:
    # TODO: when enabled, charge a pro-rated upfront add-on for UPI/e-mandate
    # upgrades instead of unlocking the higher plan for free until the next
    # cycle. Not implemented in v1; the flag only documents the decision.
    return os.getenv("CHARGE_PRORATED_UPGRADE", "").strip().lower() in {"1", "true", "yes", "on"}


def plan_env_name(plan: str, cycle: str = DEFAULT_CYCLE) -> str:
    return f"RZP_CRM_PLAN_{plan.upper()}_{CYCLE_ENV_SUFFIX[cycle]}"


def plan_id(plan: str, cycle: str = DEFAULT_CYCLE) -> str:
    if plan not in PLAN_ORDER or cycle not in CYCLE_ENV_SUFFIX:
        return ""
    return _env(plan_env_name(plan, cycle))


def plan_for_razorpay_id(razorpay_plan_id: str | None) -> tuple[str, str] | None:
    """(plan, cycle) for a configured Razorpay plan ID, else None (e.g. legacy)."""
    if not razorpay_plan_id:
        return None
    for cycle in CYCLE_ENV_SUFFIX:
        for plan in PLAN_ORDER:
            if plan_id(plan, cycle) == razorpay_plan_id:
                return plan, cycle
    return None


def base_paise(plan: str, cycle: str = DEFAULT_CYCLE) -> int:
    if cycle != "monthly":
        raise ValueError(f"Unsupported billing cycle: {cycle}")
    return int(CATALOGUE[plan]["monthly_price_paise"])


def gst_paise(amount_paise: int) -> int:
    return (int(amount_paise) * GST_PERCENT + 50) // 100


def total_paise(plan: str, cycle: str = DEFAULT_CYCLE) -> int:
    base = base_paise(plan, cycle)
    return base + gst_paise(base)


def rank(plan: str) -> int:
    return PLAN_ORDER.index(plan) if plan in PLAN_ORDER else -1


def rupees(paise: int) -> str:
    value = int(paise)
    whole, fraction = divmod(value, 100)
    text = f"{whole:,}"
    # Indian digit grouping (12,34,567).
    if whole >= 1000:
        head, tail = str(whole)[:-3], str(whole)[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        text = ",".join(groups + [tail])
    return f"₹{text}" if fraction == 0 else f"₹{text}.{fraction:02d}"


def price_card(plan: str, cycle: str = DEFAULT_CYCLE) -> dict[str, Any]:
    base = base_paise(plan, cycle)
    gst = gst_paise(base)
    return {
        "plan": plan,
        "name": CATALOGUE[plan]["name"],
        "cycle": cycle,
        "base_paise": base,
        "gst_paise": gst,
        "total_paise": base + gst,
        "base_display": rupees(base),
        "total_display": rupees(base + gst),
        "high_value_mandate": base + gst > HIGH_VALUE_MANDATE_PAISE,
    }


def missing_settings() -> list[str]:
    missing = []
    if not key_id():
        missing.append("RZP_KEY_ID")
    if not key_secret():
        missing.append("RZP_KEY_SECRET")
    if not webhook_secret():
        missing.append("RZP_CRM_WEBHOOK_SECRET")
    missing.extend(plan_env_name(plan) for plan in PLAN_ORDER if not plan_id(plan))
    return missing


def configured() -> bool:
    return not missing_settings()


def log_configuration_problems(logger: logging.Logger | None = None) -> None:
    """Loud, secret-free startup log. Never raises: billing simply stays off."""
    missing = missing_settings()
    if missing:
        (logger or log).error(
            "BILLING NOT CONFIGURED: Razorpay autopay is disabled until these "
            "server settings are present: %s", ", ".join(missing),
        )
