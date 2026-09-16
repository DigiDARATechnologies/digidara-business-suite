"""Per-tenant provider credential management (Integrations settings)."""

from __future__ import annotations

import hmac
import os

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from app.api.auth import current_admin
from app.database.db import get_db
from app.services import tenant_credentials_service as creds

router = APIRouter(prefix="/integrations", tags=["Integrations"])


class CredentialInput(BaseModel):
    fields: dict[str, str]


class SyncTriggerRequest(BaseModel):
    # Only read/required on the CRM-initiated (X-Sync-Api-Key) path, where
    # there's no logged-in admin session to infer a tenant from. Ignored
    # entirely on the normal admin-session path.
    tenant_id: int | None = None


@router.get("/credentials")
def list_credentials(admin=Depends(current_admin), db=Depends(get_db)):
    return creds.list_credential_status(db, admin["tenant_id"])


@router.put("/credentials/{provider}")
def upsert_credential(
    provider: str, data: CredentialInput, admin=Depends(current_admin), db=Depends(get_db),
):
    if provider == "google_calendar":
        # Calendar credentials are OAuth artifacts, never admin-supplied API
        # fields. The /calendar connect/callback lifecycle is the sole writer.
        raise HTTPException(405, "Use the Google Calendar OAuth connection flow")
    try:
        creds.set_credential(db, admin["tenant_id"], provider, data.fields)
    except creds.UnknownProviderError as exc:
        raise HTTPException(404, str(exc)) from exc
    except creds.CredentialEncryptionError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"message": f"{provider.capitalize()} credentials saved"}


@router.delete("/credentials/{provider}")
def remove_credential(provider: str, admin=Depends(current_admin), db=Depends(get_db)):
    creds.delete_credential(db, admin["tenant_id"], provider)
    return {"message": f"{provider.capitalize()} credentials removed; using shared defaults"}


def _resolve_sync_tenant_id(
    body: SyncTriggerRequest | None,
    authorization: str | None,
    x_sync_api_key: str | None,
    db,
) -> int:
    """Two ways to trigger a sync: a logged-in Voice AI admin (existing
    dashboard button, scoped to their own tenant automatically), or CRM
    itself calling in with a shared service key (the "Sync Voice AI Leads"
    button living in CRM's own UI instead) -- in which case CRM must say
    which tenant it means, since there's no admin session to infer one
    from. Never both trusted at once: the service key, when present and
    configured, takes priority and is checked with a constant-time
    comparison (not `==`) to avoid a timing side-channel on the key.
    """
    configured_key = (os.getenv("CRM_SYNC_TRIGGER_API_KEY") or "").strip()
    if configured_key and x_sync_api_key and hmac.compare_digest(x_sync_api_key, configured_key):
        tenant_id = body.tenant_id if body else None
        if not tenant_id:
            raise HTTPException(422, "tenant_id is required when authenticating with X-Sync-Api-Key")
        return tenant_id
    admin = current_admin(authorization=authorization, db=db)
    return admin["tenant_id"]


@router.post("/crm/sync")
def sync_crm_now(
    body: SyncTriggerRequest | None = None,
    authorization: str | None = Header(default=None),
    x_sync_api_key: str | None = Header(default=None, alias="X-Sync-Api-Key"),
    db=Depends(get_db),
):
    """Manually deliver pending CRM events now, instead of waiting on a
    schedule -- there is no background worker; delivery only ever happens
    when this is explicitly called, either from Voice AI's own dashboard
    or from CRM's "Sync Voice AI Leads" button."""
    from app.services import crm_outbox_service

    tenant_id = _resolve_sync_tenant_id(body, authorization, x_sync_api_key, db)
    delivered = crm_outbox_service.deliver_pending(db, tenant_id=tenant_id)
    return {"delivered": delivered}
