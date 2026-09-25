from datetime import datetime

from extensions import db


class GoogleSignupTransaction(db.Model):
    __tablename__ = "google_signup_transactions"

    id = db.Column(db.String(36), primary_key=True)
    state_hash = db.Column(db.String(64), nullable=False, unique=True)
    nonce = db.Column(db.String(128), nullable=False)
    company_name = db.Column(db.String(120), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    consumed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class GoogleSignupOwner(db.Model):
    __tablename__ = "google_signup_owners"

    id = db.Column(db.Integer, primary_key=True)
    provider_subject = db.Column(db.String(255), nullable=False, unique=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id", ondelete="RESTRICT"), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
