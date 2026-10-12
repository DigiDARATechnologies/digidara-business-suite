from datetime import datetime

from extensions import db


class CrmPlan(db.Model):
    """Sellable plans. Rows mirror services/plan_service.PLAN_CATALOG; only
    razorpay_plan_id is account-specific (scripts/sync_razorpay_plans.py)."""

    __tablename__ = "crm_plans"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), nullable=False, unique=True)
    name = db.Column(db.String(80), nullable=False)
    price_paise = db.Column(db.Integer, nullable=False)
    razorpay_plan_id = db.Column(db.String(64), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CrmSubscription(db.Model):
    __tablename__ = "crm_subscriptions"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    plan_code = db.Column(db.String(40), nullable=False)
    razorpay_subscription_id = db.Column(db.String(64), nullable=True, unique=True)
    razorpay_customer_id = db.Column(db.String(64), nullable=True)
    status = db.Column(db.String(30), nullable=False, default="created")
    current_period_end = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CrmPaymentEvent(db.Model):
    """Razorpay webhook events already processed (idempotency)."""

    __tablename__ = "crm_payment_events"

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String(80), nullable=False, unique=True)
    event_type = db.Column(db.String(80), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
