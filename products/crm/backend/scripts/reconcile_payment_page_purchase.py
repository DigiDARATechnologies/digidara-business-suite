"""Verify and attach one captured Razorpay Payment Page payment to a CRM tenant.

Run inside the deployed backend container. The command is deliberately strict:
payment ID, payer email, captured status, currency and configured plan amount
must all match before workspace access changes.
"""
import argparse
import os
import sys
from datetime import datetime, timedelta

from sqlalchemy import func

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from extensions import db  # noqa: E402
from models import Tenant, User  # noqa: E402
from models.billing import CrmPaymentPageIntent, CrmSubscription  # noqa: E402
from services import plan_service, razorpay_service  # noqa: E402


def reconcile(payment_id: str, payer_email: str, plan_code: str) -> None:
    if plan_code not in plan_service.PLANS:
        raise RuntimeError("Unknown CRM plan.")
    normalized_email = payer_email.strip().lower()
    payment = razorpay_service.fetch_payment(payment_id)
    expected_amount = razorpay_service.checkout_amount_paise(
        plan_service.PLANS[plan_code]["price_paise"], plan_code,
    )
    if payment.get("id") != payment_id:
        raise RuntimeError("Razorpay returned a different payment ID.")
    if payment.get("status") != "captured" or not payment.get("captured"):
        raise RuntimeError("The Razorpay payment is not captured.")
    if str(payment.get("currency") or "").upper() != "INR":
        raise RuntimeError("The Razorpay payment currency is not INR.")
    if int(payment.get("amount") or 0) != expected_amount:
        raise RuntimeError("The Razorpay payment amount does not match the configured checkout amount.")
    if str(payment.get("email") or "").strip().lower() != normalized_email:
        raise RuntimeError("The Razorpay payer email does not match the requested CRM account.")

    existing = CrmPaymentPageIntent.query.filter_by(razorpay_payment_id=payment_id).first()
    if existing:
        tenant = db.session.get(Tenant, existing.tenant_id)
        if existing.email != normalized_email or existing.plan_code != plan_code:
            raise RuntimeError("This payment is already attached to a different purchase.")
        print(f"already_reconciled tenant_id={tenant.id} plan={tenant.plan_code} status={tenant.subscription_status}")
        return

    user = User.query.filter(func.lower(User.email) == normalized_email).one_or_none()
    if not user or not user.tenant_id:
        raise RuntimeError("No CRM user was found for the verified Razorpay payer email.")
    tenant = db.session.get(Tenant, user.tenant_id)
    if not tenant:
        raise RuntimeError("The CRM tenant for this user does not exist.")

    now = datetime.utcnow()
    period_end = now + timedelta(days=30)
    CrmPaymentPageIntent.query.filter_by(tenant_id=tenant.id, status="pending").update(
        {"status": "superseded"}, synchronize_session=False,
    )
    intent = CrmPaymentPageIntent(
        tenant_id=tenant.id,
        user_id=user.id,
        email=normalized_email,
        plan_code=plan_code,
        status="paid",
        razorpay_payment_id=payment_id,
        amount_paise=int(payment["amount"]),
        paid_at=now,
    )
    subscription = CrmSubscription(
        tenant_id=tenant.id,
        plan_code=plan_code,
        status="active",
        current_period_end=period_end,
        extra_user_count=0,
    )
    tenant.plan_code = plan_code
    tenant.subscription_status = "active"
    tenant.current_period_end = period_end
    tenant.extra_user_count = 0
    db.session.add_all([intent, subscription, tenant])
    db.session.commit()
    print(f"reconciled tenant_id={tenant.id} plan={tenant.plan_code} status={tenant.subscription_status}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--payment-id", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--plan", required=True, choices=sorted(plan_service.PLANS))
    args = parser.parse_args()
    app = create_app()
    with app.app_context():
        reconcile(args.payment_id.strip(), args.email, args.plan)


if __name__ == "__main__":
    main()
