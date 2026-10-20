"""Create Razorpay plans for CRM plans that have none (test keys = test mode).

    python scripts/sync_razorpay_plans.py [--dry-run] [--replace]

Use --replace after changing between validation and catalogue pricing. Existing
Razorpay subscriptions retain their old price; this only changes which plan ID
new subscriptions use.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from extensions import db  # noqa: E402
from models.billing import CrmPlan  # noqa: E402
from services import razorpay_service  # noqa: E402


def main(dry_run: bool) -> None:
    app = create_app()
    with app.app_context():
        replace = "--replace" in sys.argv
        missing = (CrmPlan.query.filter_by(is_active=True).all() if replace else
                   CrmPlan.query.filter(CrmPlan.is_active.is_(True), (CrmPlan.razorpay_plan_id.is_(None)) | (CrmPlan.razorpay_plan_id == "")).all())
        if not missing:
            print("All active CRM plans already have a Razorpay plan.")
            return
        mode = "test" if razorpay_service.test_mode() else "LIVE validation" if razorpay_service.live_validation_mode() else "LIVE"
        for plan in missing:
            label = f"{plan.code} ({plan.name}, Rs {plan.price_paise / 100:,.0f}/month)"
            provider_amount = razorpay_service.checkout_amount_paise(plan.price_paise, plan.code)
            if provider_amount != plan.price_paise:
                label += f" -> VALIDATION Rs {provider_amount / 100:,.0f}"
            if dry_run:
                print(f"would create {mode}-mode Razorpay plan for {label}")
                continue
            created = razorpay_service.create_plan(plan.code, plan.name, plan.price_paise)
            plan.razorpay_plan_id = created["id"]
            db.session.commit()
            print(f"created {mode}-mode Razorpay plan {created['id']} for {label}")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
