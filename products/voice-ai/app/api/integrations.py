"""Per-tenant provider credential management (Integrations settings)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.auth import current_admin
from app.database.db import get_db
from app.services import tenant_credentials_service as creds

router = APIRouter(prefix="/integrations", tags=["Integrations"])


class CredentialInput(BaseModel):
    fields: dict[str, str]


@router.get("/credentials")
def list_credentials(admin=Depends(current_admin), db=Depends(get_db)):
    return creds.list_credential_status(db, admin["tenant_id"])


@router.put("/credentials/{provider}")
def upsert_credential(
    provider: str, data: CredentialInput, admin=Depends(current_admin), db=Depends(get_db),
):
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


@router.post("/crm/sync")
def sync_crm_now(admin=Depends(current_admin), db=Depends(get_db)):
    """Manually deliver this tenant's pending CRM events now, instead of
    waiting on a schedule -- there is no background worker; delivery only
    ever happens when an admin explicitly asks for it here."""
    from app.services import crm_outbox_service

    delivered = crm_outbox_service.deliver_pending(db, tenant_id=admin["tenant_id"])
    return {"delivered": delivered}
