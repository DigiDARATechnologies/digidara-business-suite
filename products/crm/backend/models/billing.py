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
    extra_user_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CrmPaymentEvent(db.Model):
    """Razorpay webhook events already processed (idempotency)."""

    __tablename__ = "crm_payment_events"

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String(80), nullable=False, unique=True)
    event_type = db.Column(db.String(80), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CrmPaymentPageIntent(db.Model):
    """A workspace plan choice awaiting a Razorpay Payment Page payment."""

    __tablename__ = "crm_payment_page_intents"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    email = db.Column(db.String(190), nullable=False)
    plan_code = db.Column(db.String(40), nullable=False)
    extra_user_count = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(30), nullable=False, default="pending")
    razorpay_payment_id = db.Column(db.String(80), nullable=True, unique=True)
    amount_paise = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        db.Index("idx_crm_payment_page_intent_email", "email", "status", "created_at"),
        db.Index("idx_crm_payment_page_intent_tenant", "tenant_id", "created_at"),
    )


class CrmPlanVariant(db.Model):
    """Cached Razorpay plan for a base plan plus recurring extra seats."""

    __tablename__ = "crm_plan_variants"

    id = db.Column(db.Integer, primary_key=True)
    plan_code = db.Column(db.String(40), nullable=False)
    extra_user_count = db.Column(db.Integer, nullable=False)
    price_paise = db.Column(db.Integer, nullable=False)
    razorpay_plan_id = db.Column(db.String(64), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("plan_code", "extra_user_count", "price_paise", name="uq_crm_plan_variant"),
    )


class CrmUsageEvent(db.Model):
    """Auditable provider usage that is billed separately from the CRM plan."""

    __tablename__ = "crm_usage_events"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    service = db.Column(db.String(30), nullable=False)
    usage_type = db.Column(db.String(50), nullable=False)
    units = db.Column(db.Numeric(12, 4), nullable=False, default=1)
    provider_cost_paise = db.Column(db.Integer, nullable=False, default=0)
    customer_charge_paise = db.Column(db.Integer, nullable=False, default=0)
    external_id = db.Column(db.String(190), nullable=True)
    metadata_json = db.Column(db.Text, nullable=True)
    occurred_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("tenant_id", "service", "external_id", name="uq_crm_usage_external"),
        db.Index("idx_crm_usage_tenant_date", "tenant_id", "occurred_at"),
    )
