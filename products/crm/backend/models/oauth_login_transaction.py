from datetime import datetime

from extensions import db


class OAuthLoginTransaction(db.Model):
    __tablename__ = "oauth_login_transactions"

    id = db.Column(db.String(36), primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    provider = db.Column(db.String(30), nullable=False)
    state_hash = db.Column(db.String(64), nullable=False, unique=True)
    nonce = db.Column(db.String(128), nullable=False)
    return_path = db.Column(db.String(255), nullable=False, default="/dashboard")
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    consumed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
