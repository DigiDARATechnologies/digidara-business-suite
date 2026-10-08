"""Symmetric encryption for secrets we must store at rest (currently just
WhatsApp access tokens). Uses Fernet (AES-128-CBC + HMAC), which is
authenticated — tampering with an encrypted value fails decryption loudly
rather than silently returning garbage.

WHATSAPP_TOKEN_ENCRYPTION_KEY must be a Fernet key (32 url-safe base64 bytes).
Generate one with:
    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""
import os

from cryptography.fernet import Fernet, InvalidToken


class EncryptionNotConfigured(RuntimeError):
    pass


_fernet: Fernet | None = None


def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        key = os.environ.get("WHATSAPP_TOKEN_ENCRYPTION_KEY")
        if not key:
            raise EncryptionNotConfigured("WHATSAPP_TOKEN_ENCRYPTION_KEY must be configured.")
        try:
            _fernet = Fernet(key.encode())
        except (ValueError, TypeError) as exc:
            raise EncryptionNotConfigured(
                "WHATSAPP_TOKEN_ENCRYPTION_KEY is not a valid Fernet key."
            ) from exc
    return _fernet


def encrypt_token(raw: str) -> str:
    return _get_fernet().encrypt(raw.encode()).decode()


def encrypt_short_lived(raw: str) -> str:
    """Encrypt a value that is only handed back to the browser briefly
    (e.g. a Page-picker list); pair with decrypt_short_lived(ttl)."""
    return encrypt_token(raw)


def decrypt_short_lived(encrypted: str, ttl_seconds: int) -> str | None:
    """None when the value is expired, tampered with, or from another key."""
    try:
        return _get_fernet().decrypt(encrypted.encode(), ttl=ttl_seconds).decode()
    except InvalidToken:
        return None


def decrypt_token(encrypted: str) -> str:
    try:
        return _get_fernet().decrypt(encrypted.encode()).decode()
    except InvalidToken as exc:
        raise EncryptionNotConfigured(
            "Could not decrypt stored token — WHATSAPP_TOKEN_ENCRYPTION_KEY may have changed."
        ) from exc
