from datetime import datetime

from extensions import db


class OAuthSignupTransaction(db.Model):
    __tablename__ = "oauth_signup_transactions"

    id = db.Column(db.String(36), primary_key=True)
    provider = db.Column(db.String(30), nullable=False)
    state_hash = db.Column(db.String(64), nullable=False, unique=True)
    nonce = db.Column(db.String(128), nullable=False)
    organization_name = db.Column(db.String(150), nullable=False)
    consent_version = db.Column(db.String(30), nullable=False, default="2026-09-29")
    consent_accepted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    consumed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
