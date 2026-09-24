from datetime import datetime

from extensions import db


class AuthSession(db.Model):
    __tablename__ = "auth_sessions"

    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    refresh_jti = db.Column(db.String(36), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    last_refreshed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    revoked_at = db.Column(db.DateTime)
    revoke_reason = db.Column(db.String(40))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", backref=db.backref("auth_sessions", lazy=True))
