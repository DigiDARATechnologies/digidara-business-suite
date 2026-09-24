from datetime import datetime
from extensions import db


class Role(db.Model):
    __tablename__ = "roles"

    __table_args__ = (
        # A custom role belongs to one tenant: two tenants may each define
        # their own "manager" role without colliding or seeing each other's.
        db.UniqueConstraint("tenant_id", "key", name="uq_roles_tenant_key"),
    )

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    key = db.Column(db.Text, nullable=False)
    label = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text)
    is_system = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id, "key": self.key, "label": self.label,
            "description": self.description, "is_system": bool(self.is_system),
            "is_active": bool(self.is_active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
