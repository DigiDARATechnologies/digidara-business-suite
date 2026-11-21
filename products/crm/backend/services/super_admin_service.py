"""Authorization helpers for DigiDARA's cross-tenant administration area."""
import base64
import binascii
import hashlib
import hmac
import os

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from extensions import db
from models import Tenant
from services.plan_service import INTERNAL_COMPANY_EMAIL


def is_super_admin(user):
    if not user or not user.is_active or user.role != "admin":
        return False
    if str(user.email or "").strip().lower() != INTERNAL_COMPANY_EMAIL:
        return False
    if user.email_verification_required and not user.email_verified_at:
        return False
    tenant = db.session.get(Tenant, user.tenant_id) if user.tenant_id else None
    return bool(tenant and tenant.status == "active" and tenant.billing_exempt)


# --------------------------------------------------------------------------
# Second-factor unlock for the Super Admin console
# --------------------------------------------------------------------------
# The DigiDARA company login is shared by several people, so being signed in
# as the internal admin is not enough to see tenant/payment data. The console
# also needs a separate Super Admin username/password (stored only as an
# argon2 hash in the server environment). A successful unlock returns a
# short-lived token, signed with SECRET_KEY and bound to the same user and
# login session, that every /api/super-admin call must present.
UNLOCK_HEADER = "X-Super-Admin-Unlock"
UNLOCK_SALT = "digidara-super-admin-unlock-v1"
DEFAULT_UNLOCK_MINUTES = 30
_HASHER = PasswordHasher()
# Verified when the username is wrong too, so timing does not reveal it.
_DUMMY_HASH = _HASHER.hash("digidara-super-admin-dummy-password")


def _setting(key, default=""):
    value = current_app.config.get(key)
    if value in (None, ""):
        value = os.getenv(key, default)
    return str(value or "").strip()


def unlock_minutes():
    try:
        return max(5, min(240, int(_setting("SUPER_ADMIN_UNLOCK_MINUTES", str(DEFAULT_UNLOCK_MINUTES)))))
    except ValueError:
        return DEFAULT_UNLOCK_MINUTES


def _password_hash():
    """Argon2 hash from SUPER_ADMIN_PASSWORD_HASH_B64 (base64, safe in .env files
    because it has no "$") or, as a fallback, a raw SUPER_ADMIN_PASSWORD_HASH."""
    encoded = _setting("SUPER_ADMIN_PASSWORD_HASH_B64")
    if encoded:
        try:
            return base64.b64decode(encoded, validate=True).decode("utf-8").strip()
        except (binascii.Error, UnicodeDecodeError, ValueError):
            return ""
    return _setting("SUPER_ADMIN_PASSWORD_HASH")


def unlock_configured():
    return bool(_setting("SUPER_ADMIN_USERNAME")) and _password_hash().startswith("$argon2")


def _credential_fingerprint():
    # Changing the username or password invalidates every open unlock.
    material = f"{_setting('SUPER_ADMIN_USERNAME').lower()}\n{_password_hash()}"
    return hashlib.sha256(material.encode()).hexdigest()[:24]


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=UNLOCK_SALT)


def check_unlock_credentials(username, password):
    """True only for the configured Super Admin username and password."""
    if not unlock_configured():
        return False
    expected_user = _setting("SUPER_ADMIN_USERNAME").lower()
    given_user = str(username or "").strip().lower()
    user_ok = hmac.compare_digest(given_user.encode(), expected_user.encode())
    stored = _password_hash() if user_ok else _DUMMY_HASH
    try:
        password_ok = _HASHER.verify(stored, str(password or ""))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        password_ok = False
    return bool(user_ok and password_ok)


def issue_unlock_token(user, session_id=""):
    return _serializer().dumps({"u": user.id, "s": str(session_id or ""), "f": _credential_fingerprint()})


def unlock_token_valid(token, user, session_id=""):
    if not token or not user or not unlock_configured():
        return False
    try:
        data = _serializer().loads(token, max_age=unlock_minutes() * 60)
    except (SignatureExpired, BadSignature):
        return False
    return (
        isinstance(data, dict)
        and data.get("u") == user.id
        and hmac.compare_digest(str(data.get("s") or ""), str(session_id or ""))
        and hmac.compare_digest(str(data.get("f") or ""), _credential_fingerprint())
    )
