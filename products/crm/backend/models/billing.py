from datetime import datetime

from extensions import db


class CrmPlan(db.Model):
    """Sellable plans. Rows mirror services/plan_service.PLAN_CATALOG.
    razorpay_plan_id is historical only: autopay plan IDs now come from the
    RZP_CRM_PLAN_* server settings and this app never creates Razorpay plans."""

    __tablename__ = "crm_plans"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), nullable=False, unique=True)
    name = db.Column(db.String(80), nullable=False)
    price_paise = db.Column(db.Integer, nullable=False)
    monthly_price_paise = db.Column(db.Integer, nullable=True)
    annual_price_paise = db.Column(db.Integer, nullable=True)
    catalogue_version = db.Column(db.String(30), nullable=False, default="legacy_v1")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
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
    # Razorpay autopay (migrations/20261125_razorpay_autopay.sql). Legacy rows
    # (everything created before autopay) are priced from their own stored
    # values and are never patched or repriced by this application.
    razorpay_plan_id = db.Column(db.String(64), nullable=True)
    cycle = db.Column(db.String(20), nullable=False, default="monthly")
    payment_method = db.Column(db.String(20), nullable=True)
    amount_paise = db.Column(db.Integer, nullable=True)
    current_start = db.Column(db.DateTime, nullable=True)
    start_at = db.Column(db.DateTime, nullable=True)
    cancel_at_cycle_end = db.Column(db.Boolean, nullable=False, default=False)
    replaces_subscription_id = db.Column(db.String(64), nullable=True)
    pending_since = db.Column(db.DateTime, nullable=True)
    is_legacy = db.Column(db.Boolean, nullable=False, default=False)
    scheduled_plan_code = db.Column(db.String(40), nullable=True)
    scheduled_change_at = db.Column(db.DateTime, nullable=True)
    last_payment_error = db.Column(db.String(255), nullable=True)
    last_payment_failed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.Index("idx_crm_subscriptions_tenant_status", "tenant_id", "status"),
    )


class CrmBillingPayment(db.Model):
    """One captured autopay charge (subscription.charged), unique per payment."""

    __tablename__ = "crm_billing_payments"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    razorpay_subscription_id = db.Column(db.String(64), nullable=True)
    razorpay_payment_id = db.Column(db.String(80), nullable=False, unique=True)
    razorpay_invoice_id = db.Column(db.String(80), nullable=True)
    amount_paise = db.Column(db.Integer, nullable=False)
    plan_code = db.Column(db.String(40), nullable=True)
    period_start = db.Column(db.DateTime, nullable=True)
    period_end = db.Column(db.DateTime, nullable=True)
    invoice_url = db.Column(db.String(500), nullable=True)
    paid_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        db.Index("idx_crm_billing_payments_tenant", "tenant_id", "paid_at"),
        db.Index("idx_crm_billing_payments_invoice", "razorpay_invoice_id"),
    )


class CrmFeature(db.Model):
    """Stable, centrally registered CRM capability."""

    __tablename__ = "crm_features"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), nullable=False, unique=True)
    name = db.Column(db.String(120), nullable=False)
    area = db.Column(db.String(50), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class CrmPlanFeature(db.Model):
    __tablename__ = "crm_plan_features"

    id = db.Column(db.Integer, primary_key=True)
    plan_code = db.Column(db.String(40), db.ForeignKey("crm_plans.code"), nullable=False)
    feature_key = db.Column(db.String(100), db.ForeignKey("crm_features.key"), nullable=False)
    included = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("plan_code", "feature_key", name="uq_crm_plan_feature"),
        db.Index("idx_crm_plan_features_plan", "plan_code", "included"),
    )


class CrmPlanLimit(db.Model):
    __tablename__ = "crm_plan_limits"

    id = db.Column(db.Integer, primary_key=True)
    plan_code = db.Column(db.String(40), db.ForeignKey("crm_plans.code"), nullable=False)
    resource_key = db.Column(db.String(80), nullable=False)
    limit_value = db.Column(db.BigInteger, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("plan_code", "resource_key", name="uq_crm_plan_limit"),
    )


class CrmTenantUsage(db.Model):
    """A tenant/resource/period counter, including in-flight reservations."""

    __tablename__ = "crm_tenant_usage"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    resource_key = db.Column(db.String(80), nullable=False)
    period_start = db.Column(db.DateTime, nullable=False)
    period_end = db.Column(db.DateTime, nullable=False)
    used_quantity = db.Column(db.BigInteger, nullable=False, default=0)
    reserved_quantity = db.Column(db.BigInteger, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("tenant_id", "resource_key", "period_start", name="uq_crm_tenant_usage_period"),
        db.Index("idx_crm_tenant_usage_lookup", "tenant_id", "resource_key", "period_end"),
    )


class CrmUsageTransaction(db.Model):
    """Idempotent reserve/commit/release ledger for metered operations."""

    __tablename__ = "crm_usage_transactions"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    resource_key = db.Column(db.String(80), nullable=False)
    operation = db.Column(db.String(80), nullable=False)
    idempotency_key = db.Column(db.String(190), nullable=False)
    quantity = db.Column(db.BigInteger, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="reserved")
    period_start = db.Column(db.DateTime, nullable=False)
    period_end = db.Column(db.DateTime, nullable=False)
    metadata_json = db.Column(db.Text, nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("tenant_id", "resource_key", "idempotency_key", name="uq_crm_usage_transaction_key"),
        db.Index("idx_crm_usage_transactions_period", "tenant_id", "resource_key", "period_start", "status"),
    )


class CrmSubscriptionHistory(db.Model):
    """Immutable audit history for administrative subscription lifecycle changes."""

    __tablename__ = "crm_subscription_history"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    from_plan_code = db.Column(db.String(40), nullable=True)
    to_plan_code = db.Column(db.String(40), nullable=True)
    from_status = db.Column(db.String(30), nullable=True)
    to_status = db.Column(db.String(30), nullable=False)
    reason = db.Column(db.String(255), nullable=True)
    metadata_json = db.Column(db.Text, nullable=True)
    changed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    changed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        db.Index("idx_crm_subscription_history_tenant", "tenant_id", "changed_at"),
    )


class CrmPaymentEvent(db.Model):
    """Razorpay webhook events already processed (idempotency)."""

    __tablename__ = "crm_payment_events"

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String(80), nullable=False, unique=True)
    event_type = db.Column(db.String(80), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    payload = db.Column(db.Text().with_variant(db.Text(length=4294967295), "mysql"), nullable=True)
    processed_at = db.Column(db.DateTime, nullable=True)
    error = db.Column(db.String(255), nullable=True)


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
    """Historical: Razorpay plans once created for base plan + extra seats.
    The extra-seat add-on is retired; rows are kept for reconciliation."""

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
