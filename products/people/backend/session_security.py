"""Invalidate access tokens when the existing password hash changes; no session schema."""
import hashlib
import hmac

from config import Config


def credential_version(password_hash):
    return hmac.new(Config.JWT_SECRET.encode(),
                    ("access-version:" + password_hash).encode(), hashlib.sha256).hexdigest()


def session_is_current(payload, password_hash):
    version = payload.get("credential_version")
    return isinstance(version, str) and bool(password_hash) and hmac.compare_digest(
        version, credential_version(password_hash))
