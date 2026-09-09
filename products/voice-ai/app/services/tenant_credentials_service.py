"""Per-tenant, encrypted provider credential storage.

Backs the "Integrations" settings page: each tenant may optionally
store its own Plivo and OpenAI credentials, encrypted at rest with
DATA_ENCRYPTION_KEY. Every resolver in this module falls back to the
shared .env values when an tenant has not configured its own, so a
tenant with no stored credentials keeps working exactly as before this
feature existed.
"""

from __future__ import annotations

import json
import os
from typing import Any, Optional

from cryptography.fernet import Fernet

KEY_VERSION = "v1"
PROVIDERS = ("plivo", "openai", "crm")

PROVIDER_FIELDS = {
    "plivo": ("auth_id", "auth_token", "from_number"),
    "openai": ("api_key",),
    "crm": ("endpoint", "signing_secret"),
}


class CredentialEncryptionError(Exception):
    """DATA_ENCRYPTION_KEY is missing or not a valid Fernet key."""


class UnknownProviderError(Exception):
    """The requested provider is not one this app stores tenant credentials for."""


def _fernet() -> Fernet:
    key = (os.getenv("DATA_ENCRYPTION_KEY") or "").strip()
    if not key:
        raise CredentialEncryptionError("DATA_ENCRYPTION_KEY is not configured")
    try:
        return Fernet(key.encode())
    except Exception as exc:
        raise CredentialEncryptionError("DATA_ENCRYPTION_KEY is not a valid Fernet key") from exc


def _last_four(fields: dict[str, str]) -> Optional[str]:
    for value in fields.values():
        if value:
            digits = value.strip()
            return digits[-4:] if len(digits) >= 4 else digits
    return None


def set_credential(db, tenant_id: int, provider: str, fields: dict[str, str]) -> None:
    """Encrypt and store (or replace) one provider's credential set for a tenant."""
    if provider not in PROVIDERS:
        raise UnknownProviderError(f"Unsupported provider: {provider!r}")
    allowed = PROVIDER_FIELDS[provider]
    clean = {key: (fields.get(key) or "").strip() for key in allowed}
    if not any(clean.values()):
        raise ValueError("At least one credential field must be provided")
    ciphertext = _fernet().encrypt(json.dumps(clean).encode()).decode()
    cursor = db.cursor()
    cursor.execute(
        """INSERT INTO api_credentials
               (tenant_id, provider, credential_ciphertext, key_version, last_four, rotated_at)
           VALUES (%s, %s, %s, %s, %s, NOW())
           ON DUPLICATE KEY UPDATE
               credential_ciphertext=VALUES(credential_ciphertext),
               key_version=VALUES(key_version),
               last_four=VALUES(last_four),
               rotated_at=NOW()""",
        (tenant_id, provider, ciphertext, KEY_VERSION, _last_four(clean)),
    )
    db.commit()


def get_credential(db, tenant_id: int, provider: str) -> Optional[dict[str, str]]:
    """Return a tenant's decrypted credential fields, or None if not configured."""
    cursor = db.cursor()
    cursor.execute(
        "SELECT credential_ciphertext FROM api_credentials WHERE tenant_id=%s AND provider=%s",
        (tenant_id, provider),
    )
    row = cursor.fetchone()
    if not row:
        return None
    try:
        decrypted = _fernet().decrypt(row["credential_ciphertext"].encode())
        return json.loads(decrypted)
    except Exception:
        return None


def list_credential_status(db, tenant_id: int) -> list[dict[str, Any]]:
    """Return masked status (never the plaintext) for every configured provider."""
    cursor = db.cursor()
    cursor.execute(
        """SELECT provider, last_four, rotated_at, updated_at
           FROM api_credentials WHERE tenant_id=%s""",
        (tenant_id,),
    )
    configured = {row["provider"]: row for row in cursor.fetchall()}
    return [
        {
            "provider": provider,
            "configured": provider in configured,
            "last_four": configured.get(provider, {}).get("last_four"),
            "rotated_at": str(configured[provider]["rotated_at"]) if provider in configured else None,
        }
        for provider in PROVIDERS
    ]


def delete_credential(db, tenant_id: int, provider: str) -> None:
    """Remove a tenant's stored credential so it falls back to the shared .env again."""
    cursor = db.cursor()
    cursor.execute(
        "DELETE FROM api_credentials WHERE tenant_id=%s AND provider=%s",
        (tenant_id, provider),
    )
    db.commit()


def resolve_plivo_credentials(db, tenant_id: Optional[int]) -> dict[str, Optional[str]]:
    """Per-tenant Plivo credentials if configured, else the shared .env values."""
    stored = get_credential(db, tenant_id, "plivo") if tenant_id else None
    return {
        "auth_id": (stored or {}).get("auth_id") or os.getenv("PLIVO_AUTH_ID"),
        "auth_token": (stored or {}).get("auth_token") or os.getenv("PLIVO_AUTH_TOKEN"),
        "from_number": (stored or {}).get("from_number") or os.getenv("PLIVO_FROM_NUMBER"),
    }


def resolve_openai_api_key(db, tenant_id: Optional[int]) -> Optional[str]:
    """Per-tenant OpenAI API key if configured, else the shared .env value."""
    stored = get_credential(db, tenant_id, "openai") if tenant_id else None
    return (stored or {}).get("api_key") or os.getenv("OPENAI_API_KEY")


def resolve_crm_credentials(db, tenant_id: int) -> dict[str, str]:
    """CRM delivery is tenant-specific; shared env remains legacy fallback."""
    stored = get_credential(db, tenant_id, "crm") or {}
    return {
        "endpoint": (stored.get("endpoint") or os.getenv("CRM_INTEGRATION_URL") or "").strip(),
        "signing_secret": (stored.get("signing_secret") or os.getenv("CRM_INTEGRATION_SIGNING_SECRET") or "").strip(),
    }
