"""Create Razorpay plans for any active Voice AI plan that has none.

Run after a price change (startup clears razorpay_plan_id when the price no
longer matches). Uses the RAZORPAY_KEY_ID/SECRET of this server, so test keys
create test-mode plans and live keys create live plans.

    python scripts/sync_razorpay_plans.py           # create missing plans
    python scripts/sync_razorpay_plans.py --dry-run # only list what it would do
"""
import sys

from app.database.db import get_db_connection
from app.services import razorpay_service


def main(dry_run: bool) -> None:
    db = get_db_connection()
    try:
        cursor = db.cursor()
        cursor.execute(
            "SELECT code, name, price_inr_paise FROM plans "
            "WHERE is_active=TRUE AND (razorpay_plan_id IS NULL OR razorpay_plan_id='') ORDER BY sort_order"
        )
        missing = cursor.fetchall()
        if not missing:
            print("All active plans already have a Razorpay plan.")
            return
        mode = "test" if razorpay_service.key_id().startswith("rzp_test_") else "LIVE"
        for plan in missing:
            label = f"{plan['code']} ({plan['name']}, Rs {plan['price_inr_paise'] / 100:,.0f}/month)"
            if dry_run:
                print(f"would create {mode}-mode Razorpay plan for {label}")
                continue
            created = razorpay_service.create_plan(plan["code"], plan["name"], int(plan["price_inr_paise"]))
            cursor.execute("UPDATE plans SET razorpay_plan_id=%s WHERE code=%s", (created["id"], plan["code"]))
            db.commit()
            print(f"created {mode}-mode Razorpay plan {created['id']} for {label}")
    finally:
        db.close()


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
