from datetime import datetime
from extensions import db


class Tenant(db.Model):
    __tablename__ = "tenants"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.Text, nullable=False)
    slug = db.Column(db.String(190), nullable=False, unique=True)
    status = db.Column(db.String(20), nullable=False, default="active")
    # Billing (services/plan_service): "legacy" = pre-billing workspace, unlimited.
    plan_code = db.Column(db.String(40), nullable=False, default="legacy")
    subscription_status = db.Column(db.String(30), nullable=False, default="legacy")
    current_period_end = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            c.name: (getattr(self, c.name).isoformat() if hasattr(getattr(self, c.name), "isoformat") else getattr(self, c.name))
            for c in self.__table__.columns
        }
