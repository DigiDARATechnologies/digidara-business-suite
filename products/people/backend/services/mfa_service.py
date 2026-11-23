import base64
import hashlib
import io
import json
import logging
import secrets
from typing import Dict, List, Optional, Tuple, Union

import pyotp
import qrcode
from config import Config
from services.crypto_service import crypto_service

logger = logging.getLogger(__name__)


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

    Returns (plain_codes, hashed_codes).
    """
    plain_codes = []
    hashed_codes = []
    for _ in range(count):
        raw = secrets.token_hex(4).upper()
        formatted = f"{raw[:4]}-{raw[4:]}"
        plain_codes.append(formatted)
        h = hashlib.sha256(formatted.encode("utf-8")).hexdigest()
        hashed_codes.append(h)
    return plain_codes, hashed_codes


def verify_and_consume_recovery_code(code: str, stored_hashes_json: Union[str, list, None]) -> Tuple[bool, Optional[list]]:
    """Verifies if given recovery code matches one of the stored hashes.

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
    code_hash = hashlib.sha256(clean_code.encode("utf-8")).hexdigest()

    if code_hash in hashes:
        hashes.remove(code_hash)
        return True, hashes
    return False, None
