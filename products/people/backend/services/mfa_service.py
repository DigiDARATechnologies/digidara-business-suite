import base64
import hashlib
import hmac
import io
import json
import logging
import os
import secrets
from typing import Dict, List, Optional, Tuple, Union

import pyotp
import qrcode
from config import Config
from services.crypto_service import crypto_service

logger = logging.getLogger(__name__)

RECOVERY_HASH_PREFIX = "hmac-v1:"


def _recovery_hmac_key() -> bytes:
    """Return server-side HMAC key for MFA recovery codes; fail closed in production."""
    env = os.environ.get("APP_ENV", os.environ.get("FLASK_ENV", "development")).lower()
    raw = os.environ.get("MFA_RECOVERY_HMAC_KEY") or getattr(Config, "SECRET_KEY", None) or getattr(Config, "JWT_SECRET", None)
    if raw:
        return hashlib.sha256(f"mfa-recovery-v1:{raw}".encode("utf-8")).digest()
    if env in ("production", "prod"):
        raise RuntimeError("MFA_RECOVERY_HMAC_KEY or SECRET_KEY must be configured in production")
    return hashlib.sha256(b"mfa-recovery-v1:digidara-dev-only").digest()


def _hash_recovery_code(clean_code: str) -> str:
    digest = hmac.new(_recovery_hmac_key(), clean_code.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{RECOVERY_HASH_PREFIX}{digest}"


def needs_recovery_code_migration(stored_hashes_json: Union[str, list, None]) -> bool:
    """Return True if any stored recovery code hash uses the legacy unsalted SHA-256 format."""
    if not stored_hashes_json:
        return False
    if isinstance(stored_hashes_json, str):
        try:
            hashes = json.loads(stored_hashes_json)
        except Exception:
            return False
    elif isinstance(stored_hashes_json, list):
        hashes = stored_hashes_json
    else:
        return False
    return any(isinstance(entry, str) and not entry.startswith(RECOVERY_HASH_PREFIX) for entry in hashes)


def generate_mfa_secret() -> str:
    """Generates a base32 TOTP secret string."""
    return pyotp.random_base32()


def get_totp_uri(secret: str, user_email: str, issuer_name: str = "DigiDARA People") -> str:
    """Constructs standard RFC 6238 otpauth:// provisioning URI."""
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=user_email, issuer_name=issuer_name)


def generate_qr_code_data_uri(uri: str) -> str:
    """Renders provisioning URI into a base64-encoded PNG data URI."""
    img = qrcode.make(uri)
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    b64_png = base64.b64encode(buffered.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{b64_png}"


def verify_totp(secret: str, code: str, valid_window: int = 1) -> bool:
    """Verifies a 6-digit TOTP code against secret with a 30-second skew tolerance window."""
    if not secret or not code:
        return False
    clean_code = str(code).strip().replace(" ", "")
    if len(clean_code) != 6 or not clean_code.isdigit():
        return False
    totp = pyotp.TOTP(secret)
    return totp.verify(clean_code, valid_window=valid_window)


def generate_recovery_codes(count: int = 8) -> Tuple[List[str], List[str]]:
    """Generates human-readable single-use backup recovery codes.

    Returns (plain_codes, hashed_codes) using keyed HMAC-SHA256.
    """
    plain_codes = []
    hashed_codes = []
    for _ in range(count):
        raw = secrets.token_hex(4).upper()
        formatted = f"{raw[:4]}-{raw[4:]}"
        plain_codes.append(formatted)
        hashed_codes.append(_hash_recovery_code(formatted))
    return plain_codes, hashed_codes


def verify_and_consume_recovery_code(code: str, stored_hashes_json: Union[str, list, None]) -> Tuple[bool, Optional[list]]:
    """Verifies if given recovery code matches one of the stored hashes in constant time.

    Supports hmac-v1 hashes and legacy SHA-256 hashes (for backward-compatible migration).
    If matched, consumes it and returns (True, updated_hashes_list).
    """
    if not code or not stored_hashes_json:
        return False, None

    if isinstance(stored_hashes_json, str):
        try:
            hashes = json.loads(stored_hashes_json)
        except Exception:
            return False, None
    elif isinstance(stored_hashes_json, list):
        hashes = list(stored_hashes_json)
    else:
        return False, None

    clean_code = str(code).strip().upper()
    hmac_candidate = _hash_recovery_code(clean_code)
    legacy_candidate = hashlib.sha256(clean_code.encode("utf-8")).hexdigest()

    matched_index = -1
    for idx, stored in enumerate(hashes):
        if not isinstance(stored, str):
            continue
        if stored.startswith(RECOVERY_HASH_PREFIX):
            if hmac.compare_digest(stored, hmac_candidate):
                matched_index = idx
        elif hmac.compare_digest(stored, legacy_candidate):
            matched_index = idx

    if matched_index >= 0:
        hashes.pop(matched_index)
        return True, hashes
    return False, None
