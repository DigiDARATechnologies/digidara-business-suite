"""Per-tenant, encrypted CRM delivery credentials for Web Chatbot.

Conceptually aligned with Voice AI's tenant_credentials_service.py
(products/voice-ai/app/services/tenant_credentials_service.py): a tenant
may optionally store its own CRM endpoint/api_key/signing_secret,
encrypted at rest, and every resolver falls back to the shared
CRM_INTEGRATION_* environment variables when a tenant has not configured
its own -- so a tenant with no stored credentials keeps working exactly
as it did before this module existed.

This reuses Web Chatbot's existing crypto_utils.encrypt_token/decrypt_token
(Fernet, keyed by WHATSAPP_TOKEN_ENCRYPTION_KEY) instead of introducing a
second encryption key: WhatsApp/Messenger/Instagram connections already use
that same utility for equivalent secrets-at-rest, so this follows the
established in-project convention rather than Voice AI's separate
DATA_ENCRYPTION_KEY.
"""
from __future__ import annotations

import ipaddress
import json
import os
import socket
from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from crypto_utils import EncryptionNotConfigured, decrypt_token, encrypt_token
from models import CrmCredential

CRM_CREDENTIAL_FIELDS = ("endpoint", "api_key", "signing_secret")


class UnsafeEndpointError(ValueError):
    """A CRM endpoint is not a safe, publicly-routable https:// destination."""


def validate_safe_https_endpoint(url: str) -> None:
    """Reject anything but a publicly-routable https:// URL.

    A tenant-admin-controlled CRM endpoint is a real outbound POST target
    (crm_outbox_service.deliver_pending). Without this check, any tenant
    admin could point it at cloud metadata (169.254.169.254), localhost, or
    another internal-only service this server can reach but a tenant admin
    should never be able to probe (SSRF). Checked here -- on save, for
    immediate feedback -- and again in deliver_pending immediately before
    every actual request, since a hostname's DNS record can change between
    the two (DNS rebinding); write-time validation alone is not sufficient.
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
    for _family, _kind, _proto, _canon, sockaddr in addrinfo:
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


def _last_four(api_key: str) -> str | None:
    value = (api_key or "").strip()
    if not value:
        return None
    return value[-4:] if len(value) >= 4 else value


def _decrypt(row: CrmCredential) -> dict[str, str]:
    try:
        return json.loads(decrypt_token(row.credential_ciphertext))
    except EncryptionNotConfigured:
        # Corrupt/undecryptable stored credential (e.g. encryption key
        # rotated) must never crash lead delivery -- callers fall back to
        # the shared env credentials instead, same as "not configured".
        return {}


def get_crm_credential(db: Session, tenant_id: str) -> dict[str, str] | None:
    """Return a tenant's decrypted CRM credential fields, or None if unset."""
    row = db.scalar(select(CrmCredential).where(CrmCredential.tenant_id == tenant_id))
    if row is None:
        return None
    return _decrypt(row)


def set_crm_credential(
    db: Session,
    tenant_id: str,
    *,
    endpoint: str = "",
    api_key: str = "",
    signing_secret: str = "",
) -> None:
    """Encrypt and store (or partially update) this tenant's CRM credential
    set. Omitted/blank fields keep whatever was previously stored, so
    rotating just the api_key doesn't blank out the endpoint."""
    endpoint = (endpoint or "").strip()
    api_key = (api_key or "").strip()
    signing_secret = (signing_secret or "").strip()
    if not (endpoint or api_key or signing_secret):
        raise ValueError("At least one of endpoint, api_key, signing_secret must be provided")
    if endpoint:
        validate_safe_https_endpoint(endpoint)

    existing = db.scalar(select(CrmCredential).where(CrmCredential.tenant_id == tenant_id))
    current = _decrypt(existing) if existing else {}
    merged = {
        "endpoint": endpoint or current.get("endpoint", ""),
        "api_key": api_key or current.get("api_key", ""),
        "signing_secret": signing_secret or current.get("signing_secret", ""),
    }
    ciphertext = encrypt_token(json.dumps(merged))
    now = datetime.now(timezone.utc)

    if existing is None:
        db.add(
            CrmCredential(
                tenant_id=tenant_id,
                credential_ciphertext=ciphertext,
                last_four=_last_four(merged["api_key"]),
                rotated_at=now,
            )
        )
    else:
        existing.credential_ciphertext = ciphertext
        existing.last_four = _last_four(merged["api_key"])
        existing.rotated_at = now
    db.commit()


def resolve_crm_credentials(db: Session, tenant_id: str) -> dict[str, str]:
    """Tenant-specific CRM credentials if configured, else the shared env
    fallback (CRM_INTEGRATION_URL/API_KEY/SIGNING_SECRET) -- the same env
    vars every tenant used before per-tenant credentials existed."""
    stored = get_crm_credential(db, tenant_id) or {}
    return {
        "endpoint": (stored.get("endpoint") or os.getenv("CRM_INTEGRATION_URL") or "").strip(),
        "api_key": (stored.get("api_key") or os.getenv("CRM_INTEGRATION_API_KEY") or "").strip(),
        "signing_secret": (stored.get("signing_secret") or os.getenv("CRM_INTEGRATION_SIGNING_SECRET") or "").strip(),
    }


def crm_credential_status(db: Session, tenant_id: str) -> dict:
    """Masked status only -- never the plaintext endpoint/api_key/signing_secret."""
    row = db.scalar(select(CrmCredential).where(CrmCredential.tenant_id == tenant_id))
    return {
        "configured": row is not None,
        "last_four": row.last_four if row else None,
        "rotated_at": row.rotated_at.isoformat() if row else None,
    }


def delete_crm_credential(db: Session, tenant_id: str) -> None:
    """Remove a tenant's stored CRM credential so it falls back to the
    shared env credentials again."""
    db.query(CrmCredential).filter(CrmCredential.tenant_id == tenant_id).delete()
    db.commit()
