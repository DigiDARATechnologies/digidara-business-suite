from datetime import datetime
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from werkzeug.security import check_password_hash
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from extensions import db


# Argon2id with the RFC 9106 "low memory" profile (64 MiB, t=3, p=4).
PASSWORD_HASHER = PasswordHasher()


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (
        # A person may have exactly one CRM account. Roles belong to that
        # account and must be changed in-place instead of creating another
        # user in a different workspace.
        db.UniqueConstraint("email", name="uq_users_email"),
        db.UniqueConstraint("tenant_id", "login_id", name="uq_users_tenant_login_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False)
    name = db.Column(db.Text, nullable=False)
    login_id = db.Column(db.Text)
    email = db.Column(db.Text, nullable=False)
    phone = db.Column(db.Text)
    password_hash = db.Column(db.Text, nullable=False)
    role = db.Column(db.Text, nullable=False, default="employee")
    branch = db.Column(db.Text)
    department = db.Column(db.Text)
    avatar_initials = db.Column(db.Text)
    avatar_color = db.Column(db.Text, default="#534AB7")
    avatar_url = db.Column(db.Text().with_variant(MEDIUMTEXT(), "mysql"))
    is_active = db.Column(db.Integer, default=1)
    is_primary_admin = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    welcome_email_sent_at = db.Column(db.DateTime)
    otp_secret = db.Column(db.Text)
    otp_enabled = db.Column(db.Integer, default=1)
    email_verified_at = db.Column(db.DateTime)
    email_verification_required = db.Column(db.Boolean, nullable=False, default=False)
    signup_method = db.Column(db.String(30), nullable=False, default="admin_created")
    terms_accepted_at = db.Column(db.DateTime)
    privacy_accepted_at = db.Column(db.DateTime)
    consent_version = db.Column(db.String(30))
    onboarding_state_json = db.Column(db.Text, default='{"version": 1}')
    onboarding_completed_at = db.Column(db.DateTime)

    def set_password(self, password):
        self.password_hash = PASSWORD_HASHER.hash(password)

    def check_password(self, password):
        """Verify, transparently upgrading legacy or outdated hashes.

        Existing pbkdf2:sha256 hashes keep working; after a successful check
        they are replaced with Argon2id in the caller's session/commit.
        """
        stored = self.password_hash or ""
        if not isinstance(password, str) or not stored:
            return False
        if stored.startswith("$argon2"):
            try:
                PASSWORD_HASHER.verify(stored, password)
            except (VerifyMismatchError, VerificationError, InvalidHashError):
                return False
            if PASSWORD_HASHER.check_needs_rehash(stored):
                self.set_password(password)
            return True
        try:
            valid = check_password_hash(stored, password)
        except (ValueError, TypeError):
            return False
        if valid:
            self.set_password(password)
        return valid

    def to_dict(self):
        return {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "login_id": self.login_id,
            "email": self.email,
            "phone": self.phone,
            "role": self.role,
            "branch": self.branch,
            "department": self.department,
            "avatar_initials": self.avatar_initials,
            "avatar_color": self.avatar_color,
            "avatar_url": self.avatar_url,
            "is_active": bool(self.is_active),
            "is_primary_admin": bool(self.is_primary_admin),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login": self.last_login.isoformat() if self.last_login else None,
            "signup_method": self.signup_method,
            "email_verified_at": self.email_verified_at.isoformat() if self.email_verified_at else None,
            "email_verification_required": bool(self.email_verification_required),
        }
