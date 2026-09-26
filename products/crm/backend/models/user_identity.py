from datetime import datetime

from extensions import db


class UserIdentity(db.Model):
    __tablename__ = "user_identities"
    __table_args__ = (
        db.UniqueConstraint(
            "provider", "issuer", "provider_subject", "tenant_id",
            name="uq_user_identities_provider_subject_tenant",
        ),
        db.UniqueConstraint(
            "tenant_id", "user_id", "provider",
            name="uq_user_identities_tenant_user_provider",
        ),
        db.Index("idx_user_identities_tenant_email", "tenant_id", "provider_email"),
    )

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id", ondelete="RESTRICT"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider = db.Column(db.String(30), nullable=False)
    issuer = db.Column(db.String(255), nullable=False)
    provider_subject = db.Column(db.String(255), nullable=False)
    provider_email = db.Column(db.String(190), nullable=False)
    email_verified = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login_at = db.Column(db.DateTime)

    user = db.relationship("User", backref=db.backref("identities", lazy=True, cascade="all, delete-orphan"))
