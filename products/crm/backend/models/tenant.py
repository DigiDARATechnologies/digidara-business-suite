from datetime import datetime
from extensions import db


class Tenant(db.Model):
    __tablename__ = "tenants"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.Text, nullable=False)
    slug = db.Column(db.String(190), nullable=False, unique=True)
    status = db.Column(db.String(20), nullable=False, default="active")
    # Signup persists the exact trial end; these defaults also protect tenants
    # created by trusted imports/tests that bypass the normal signup service.
    plan_code = db.Column(db.String(40), nullable=False, default="premium")
    subscription_status = db.Column(db.String(30), nullable=False, default="trialing")
    current_period_end = db.Column(db.DateTime, nullable=True)
    billing_exempt = db.Column(db.Boolean, nullable=False, default=False)
    billing_exemption_reason = db.Column(db.String(190), nullable=True)
    extra_user_count = db.Column(db.Integer, nullable=False, default=0)
    entitlement_version = db.Column(db.String(30), nullable=False, default="legacy_v1")
    subscription_started_at = db.Column(db.DateTime, nullable=True)
    trial_ends_at = db.Column(db.DateTime, nullable=True)
    # When an autopay charge first failed (Razorpay pending/halted); cleared on
    # the next successful charge. Drives the 3-day grace / read-only / lock rule.
    billing_issue_since = db.Column(db.DateTime, nullable=True)
    # Optional customer GST details, saved for the phase-2 GST invoice.
    billing_gstin = db.Column(db.String(15), nullable=True)
    billing_legal_name = db.Column(db.String(190), nullable=True)
    billing_state = db.Column(db.String(60), nullable=True)
    deleted_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            c.name: (getattr(self, c.name).isoformat() if hasattr(getattr(self, c.name), "isoformat") else getattr(self, c.name))
            for c in self.__table__.columns
        }
