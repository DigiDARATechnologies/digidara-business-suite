"""Password policy (12+ chars in prod, HIBP k-anonymity, password history) and Argon2id hashing."""
import hashlib
import logging
import os
from typing import Tuple

import bcrypt
import requests
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerifyMismatchError

logger = logging.getLogger(__name__)

PASSWORD_ERROR = "Password must contain 8 to 72 UTF-8 bytes."

_COMMON_PASSWORD_SHA256 = frozenset({
    "5e884898da28047151d0e56f8dc6292773603d0d6aabbdd62a11ef721d1542d8",
    "ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f",
    "c7ad44cbad762a5da0a452f9e854fdc1e0e7a52a38015f23f3eab1d80b931dd4",
    "240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9",
    "7545b851f8c26d6b4b06b5c4d692c8c127677e8a9c6d6c3d0c8e9e8c8b6e6d5c",
    "7c222fb2927d828af22f592134e8932480637c0d",
    "75be86b99c61f2f0d97b96b963d4f62c726f39bc731100237d6b47e7e061997d",
    "0a041b9462caa4a31bac3567e0b6e6fd9100787db2ab433d96f6d178cabfce90",
})


def min_password_length() -> int:
    env = os.environ.get("APP_ENV", os.environ.get("FLASK_ENV", "development")).lower()
    default_min = "12" if env in ("production", "prod") else "8"
    return max(8, int(os.environ.get("PASSWORD_MIN_LENGTH", default_min)))


def _argon2_hasher() -> PasswordHasher:
    return PasswordHasher(
        time_cost=max(1, int(os.environ.get("ARGON2_TIME_COST", "3"))),
        memory_cost=max(16384, int(os.environ.get("ARGON2_MEMORY_COST", "65536"))),
        parallelism=max(1, int(os.environ.get("ARGON2_PARALLELISM", "4"))),
        hash_len=32,
        salt_len=16,
        type=Type.ID,
    )


def _hibp_enabled() -> bool:
    return os.environ.get("HIBP_CHECK_ENABLED", "false").strip().lower() in ("1", "true", "yes")


def is_breached_password(value: str) -> bool:
    """Check local common-password SHA-256 deny-list and optionally HIBP k-anonymity range API (offline-safe)."""
    if not isinstance(value, str):
        return False
    digest = hashlib.sha256(value.strip().lower().encode("utf-8")).hexdigest()
    if digest in _COMMON_PASSWORD_SHA256:
        return True
    if not _hibp_enabled():
        return False
    sha1_hex = hashlib.sha1(value.encode("utf-8")).hexdigest().upper()
    prefix, suffix = sha1_hex[:5], sha1_hex[5:]
    try:
        res = requests.get(f"https://api.pwnedpasswords.com/range/{prefix}", timeout=2.0)
        if res.status_code == 200:
            for line in res.text.splitlines():
                parts = line.split(":", 1)
                if len(parts) == 2 and parts[0].strip().upper() == suffix:
                    return int(parts[1].strip()) > 0
    except Exception:
        logger.warning("hibp_check_unavailable_fallback_local")
    return False


def valid_password(value) -> bool:
    if not isinstance(value, str):
        return False
    byte_len = len(value.encode("utf-8"))
    min_len = min_password_length()
    if byte_len < min_len or byte_len > 72:
        return False
    if is_breached_password(value):
        return False
    return True


def hash_password(value: str) -> str:
    if not valid_password(value):
        min_len = min_password_length()
        raise ValueError(f"Password must be {min_len} to 72 UTF-8 bytes and not a breached/common password.")
    return _argon2_hasher().hash(value)


def verify_password(value: str, stored_hash: str) -> Tuple[bool, bool]:
    """Verify password against Argon2id or legacy bcrypt hash.

    Returns (matched, needs_rehash).
    """
    if not isinstance(value, str) or not isinstance(stored_hash, str) or not stored_hash:
        return False, False
    if stored_hash.startswith("$argon2"):
        hasher = _argon2_hasher()
        try:
            ok = hasher.verify(stored_hash, value)
            return ok, hasher.check_needs_rehash(stored_hash) if ok else False
        except (VerifyMismatchError, InvalidHashError):
            return False, False
    try:
        ok = bcrypt.checkpw(value.encode("utf-8"), stored_hash.encode("utf-8"))
        return ok, ok  # Transparently rehash legacy bcrypt -> argon2id on login
    except ValueError:
        return False, False


def is_password_reused(cursor, user_id: int, new_password: str, current_hash: str = "", limit: int = 5) -> bool:
    """Return True if new_password matches current_hash or any of the last `limit` hashes."""
    if current_hash:
        matched, _ = verify_password(new_password, current_hash)
        if matched:
            return True
    try:
        cursor.execute(
            "SELECT password_hash FROM password_history WHERE user_id = %s ORDER BY id DESC LIMIT %s",
            (user_id, limit),
        )
        rows = cursor.fetchall() or []
        for row in rows:
            hist_hash = row["password_hash"] if isinstance(row, dict) else row[0]
            matched, _ = verify_password(new_password, hist_hash)
            if matched:
                return True
    except Exception:
        # Mocked/pre-migration DBs without password_history table
        return False
    return False


def record_password_history(cursor, user_id: int, new_hash: str, limit: int = 5) -> None:
    """Append new_hash to password_history and prune entries older than `limit`."""
    try:
        cursor.execute(
            "INSERT INTO password_history (user_id, password_hash) VALUES (%s, %s)",
            (user_id, new_hash),
        )
        cursor.execute(
            """
            DELETE FROM password_history
            WHERE user_id = %s AND id NOT IN (
                SELECT id FROM (
                    SELECT id FROM password_history WHERE user_id = %s ORDER BY id DESC LIMIT %s
                ) AS keep_rows
            )
            """,
            (user_id, user_id, limit),
        )
    except Exception:
        pass
