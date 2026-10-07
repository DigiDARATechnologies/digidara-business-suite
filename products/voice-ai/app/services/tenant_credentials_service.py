"""Per-tenant, encrypted provider credential storage.

Backs the "Integrations" settings page: each tenant may optionally
store its own Plivo and OpenAI credentials, encrypted at rest with
DATA_ENCRYPTION_KEY. Every resolver in this module falls back to the
shared .env values when an tenant has not configured its own, so a
tenant with no stored credentials keeps working exactly as before this
feature existed.
"""

from __future__ import annotations

import ipaddress
import json
import os
import socket
from typing import Any, Optional
from urllib.parse import urlparse

from cryptography.fernet import Fernet

KEY_VERSION = "v1"
PROVIDERS = ("plivo", "openai", "crm", "google_calendar")

PROVIDER_FIELDS = {
    "plivo": ("auth_id", "auth_token", "from_number"),
    "openai": ("api_key",),
    "crm": ("endpoint", "api_key", "signing_secret"),
    # These fields are intentionally stored only in the encrypted credential
    # envelope.  Calendar OAuth never has an environment/global fallback.
    "google_calendar": (
        "refresh_token", "access_token", "access_token_expires_at",
        "calendar_id", "timezone", "status", "scopes", "failure_reason",
    ),
}


class UnsafeEndpointError(ValueError):
    """A tenant-configured endpoint is not a safe, external HTTPS destination.

    ValueError so app/api/integrations.py's existing `except ValueError`
    handler already returns this as a 422 with no route change needed.
    """


def validate_safe_https_endpoint(url: str) -> None:
    """Reject anything but a publicly-routable https:// URL.

    crm.endpoint is a tenant-admin-controlled value this server later makes
    a real outbound POST to (crm_outbox_service.deliver_pending), on every
    completed call and again every 60 seconds forever from the background
    retry worker in main.py -- with no validation, any tenant admin could
    point it at cloud metadata (169.254.169.254), localhost, or another
    internal-only service this server can reach but a tenant admin should
    never be able to probe (SSRF). Checked here (immediate feedback when
    the endpoint is saved) and again in deliver_pending immediately before
    every actual request, since a hostname's DNS record can change between
    the two -- write-time validation alone is not sufficient.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise UnsafeEndpointError("CRM endpoint must be an https:// URL")
    hostname = parsed.hostname
    if not hostname:
        raise UnsafeEndpointError("CRM endpoint must include a hostname")
    try:
        addrinfo = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise UnsafeEndpointError(
            f"CRM endpoint hostname could not be resolved: {hostname}"
        ) from exc
    for family, _kind, _proto, _canon, sockaddr in addrinfo:
        ip = ipaddress.ip_address(sockaddr[0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise UnsafeEndpointError(
                f"CRM endpoint resolves to a private/internal address ({ip}) -- "
                "a publicly reachable https:// URL is required"
            )


class CredentialEncryptionError(Exception):
    """DATA_ENCRYPTION_KEY is missing or not a valid Fernet key."""


class UnknownProviderError(Exception):
    """The requested provider is not one this app stores tenant credentials for."""


# BUG-022: a credential set is only usable as a whole. A tenant's Plivo auth id with
# the shared auth token (or, worse, a tenant's CRM endpoint with the operator's shared
# api key/signing secret -- delivered to a tenant-controlled URL) mixes two owners.
REQUIRED_FIELDS = {
    "plivo": ("auth_id", "auth_token"),
    "openai": ("api_key",),
    "crm": ("endpoint", "api_key", "signing_secret"),
}


def _complete(provider: str, stored: Optional[dict]) -> bool:
    return bool(stored) and all((stored.get(field) or "").strip() for field in REQUIRED_FIELDS.get(provider, ()))


def _fernet() -> Fernet:
    key = (os.getenv("DATA_ENCRYPTION_KEY") or "").strip()
    if not key:
        raise CredentialEncryptionError("DATA_ENCRYPTION_KEY is not configured")
    try:
        return Fernet(key.encode())
    except Exception as exc:
        raise CredentialEncryptionError("DATA_ENCRYPTION_KEY is not a valid Fernet key") from exc


def _last_four(fields: dict[str, str]) -> Optional[str]:
    # Never derive a display value from a secret. Calendar connections expose
    # their selected calendar identifier instead of a token fragment.
    if fields.get("calendar_id"):
        value = fields["calendar_id"].strip()
        return value[-4:] if len(value) >= 4 else value
    for value in fields.values():
        if value:
            digits = value.strip()
            return digits[-4:] if len(digits) >= 4 else digits
    return None


def set_credential(db, tenant_id: int, provider: str, fields: dict[str, str]) -> None:
    """Encrypt and store one provider's credential set for a tenant.

    Fields left blank keep their stored value, so changing just the token does
    not erase the rest (it used to overwrite the whole set with empties). The
    resulting set must be complete -- see REQUIRED_FIELDS."""
    if provider not in PROVIDERS:
        raise UnknownProviderError(f"Unsupported provider: {provider!r}")
    allowed = PROVIDER_FIELDS[provider]
    provided = {key: (fields.get(key) or "").strip() for key in allowed}
    if not any(provided.values()):
        raise ValueError("At least one credential field must be provided")
    existing = get_credential(db, tenant_id, provider) or {}
    clean = {key: provided[key] or (existing.get(key) or "") for key in allowed}
    if provider == "crm" and clean.get("endpoint"):
        validate_safe_https_endpoint(clean["endpoint"])
    missing = [field for field in REQUIRED_FIELDS.get(provider, ()) if not clean.get(field)]
    if missing:
        raise ValueError(f"Missing required {provider} field(s): {', '.join(missing)}")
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
    """Remove a tenant credential. Calendar credentials have no fallback."""
    cursor = db.cursor()
    cursor.execute(
        "DELETE FROM api_credentials WHERE tenant_id=%s AND provider=%s",
        (tenant_id, provider),
    )
    db.commit()


def resolve_plivo_credentials(db, tenant_id: Optional[int]) -> dict[str, Optional[str]]:
    """Per-tenant Plivo credentials if configured, else the shared .env values."""
    stored = get_credential(db, tenant_id, "plivo") if tenant_id else None
    if _complete("plivo", stored):
        # the tenant's own account: id and token always come from the same source
        return {
            "auth_id": stored["auth_id"],
            "auth_token": stored["auth_token"],
            "from_number": stored.get("from_number") or os.getenv("PLIVO_FROM_NUMBER"),
        }
    return {
        "auth_id": os.getenv("PLIVO_AUTH_ID"),
        "auth_token": os.getenv("PLIVO_AUTH_TOKEN"),
        "from_number": os.getenv("PLIVO_FROM_NUMBER"),
    }


def resolve_openai_api_key(db, tenant_id: Optional[int]) -> Optional[str]:
    """Per-tenant OpenAI API key if configured, else the shared .env value."""
    stored = get_credential(db, tenant_id, "openai") if tenant_id else None
    return (stored or {}).get("api_key") or os.getenv("OPENAI_API_KEY")


SHARED_CRM_TENANT_ID = 1  # DigiDARA's own workspace


def resolve_crm_credentials(db, tenant_id: int) -> dict[str, str]:
    """CRM delivery is tenant-specific; shared env remains legacy fallback."""
    stored = get_credential(db, tenant_id, "crm")
    if _complete("crm", stored):
        return {field: stored[field].strip() for field in ("endpoint", "api_key", "signing_secret")}
    # The shared CRM_INTEGRATION_* settings point at DigiDARA's own CRM, so only
    # DigiDARA's workspace may use them. Other tenants without their own CRM
    # settings were silently delivering their customers' leads into DigiDARA's
    # CRM (7 Oct 2026 review: tenant 20 delivered, 14/21/22 queued). Their
    # events now stay pending until they configure a CRM.
    if tenant_id != SHARED_CRM_TENANT_ID:
        return {"endpoint": "", "api_key": "", "signing_secret": ""}
    # Never combine a tenant's endpoint with the shared key/secret (that would send
    # the operator's credentials to a tenant-controlled URL): all three come from
    # the shared environment, or none do.
    return {
        "endpoint": (os.getenv("CRM_INTEGRATION_URL") or "").strip(),
        "api_key": (os.getenv("CRM_INTEGRATION_API_KEY") or "").strip(),
        "signing_secret": (os.getenv("CRM_INTEGRATION_SIGNING_SECRET") or "").strip(),
    }


def resolve_google_calendar_credentials(db, tenant_id: int) -> Optional[dict[str, str]]:
    """Return only this tenant's calendar connection; never consult globals."""
    stored = get_credential(db, tenant_id, "google_calendar") or {}
    if not stored.get("refresh_token") or not stored.get("calendar_id"):
        return None
    return stored
