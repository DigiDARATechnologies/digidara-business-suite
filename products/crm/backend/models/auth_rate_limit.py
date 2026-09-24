from datetime import datetime

from extensions import db


class AuthRateLimit(db.Model):
    __tablename__ = "auth_rate_limits"

    bucket_hash = db.Column(db.String(64), primary_key=True)
    scope = db.Column(db.String(16), nullable=False, index=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
