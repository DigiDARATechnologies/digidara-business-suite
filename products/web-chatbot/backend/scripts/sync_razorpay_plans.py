"""Create Razorpay plans for the monthly Automation plans (test keys = test mode).

Re-run after a price change: a plan whose stored amount no longer matches gets
a new Razorpay plan.

    python scripts/sync_razorpay_plans.py [--dry-run]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from billing_plans import PLANS  # noqa: E402
from billing_service import razorpay_key_id  # noqa: E402
from database import SessionLocal  # noqa: E402
from models import RazorpayPlan  # noqa: E402
from subscription_service import create_razorpay_plan  # noqa: E402


def main(dry_run: bool) -> None:
    mode = "test" if (razorpay_key_id() or "").startswith("rzp_test_") else "LIVE"
    with SessionLocal() as db:
        for plan in PLANS:
            row = db.get(RazorpayPlan, plan["code"])
            if row is not None and row.amount_paise == plan["amount_paise"]:
                continue
            label = f"{plan['code']} (Rs {plan['amount_paise'] / 100:,.0f}/month)"
            if dry_run:
                print(f"would create {mode}-mode Razorpay plan for {label}")
                continue
            plan_id = create_razorpay_plan(plan["code"])
            if row is None:
                db.add(RazorpayPlan(code=plan["code"], amount_paise=plan["amount_paise"], razorpay_plan_id=plan_id))
            else:
                row.amount_paise, row.razorpay_plan_id = plan["amount_paise"], plan_id
            db.commit()
            print(f"created {mode}-mode Razorpay plan {plan_id} for {label}")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
