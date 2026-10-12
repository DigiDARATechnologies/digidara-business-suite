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
    # CRM's "Sync Voice AI" filter: any of hot/warm/cold/unrated. None = all.
    tiers: list[str] | None = None


class CallTriggerRequest(BaseModel):
    """Body for CRM's "Call via Voice AI" button -- CRM has no admin session
    here, so every field must be supplied explicitly and is trusted only
    because the request is authenticated with the shared service key."""

    tenant_id: int
    campaign_id: int
    name: str
    phone: str
    language: str | None = None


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
    if provider == "webhook":
        raise HTTPException(405, "Use Settings > Webhook (/integrations/webhook)")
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


def _require_sync_service_key(x_sync_api_key: str | None) -> None:
    """CRM's own "Sync Voice AI" button is the only way to deliver leads --
    there is deliberately no Voice AI dashboard trigger. Constant-time
    comparison (not `==`) to avoid a timing side-channel on the key."""
    configured_key = (os.getenv("CRM_SYNC_TRIGGER_API_KEY") or "").strip()
    if not (configured_key and x_sync_api_key and hmac.compare_digest(x_sync_api_key, configured_key)):
        raise HTTPException(401, "Invalid or missing X-Sync-Api-Key")


@router.post("/crm/sync")
def sync_crm_now(
    body: SyncTriggerRequest | None = None,
    x_sync_api_key: str | None = Header(default=None, alias="X-Sync-Api-Key"),
    db=Depends(get_db),
):
    """Deliver this tenant's pending CRM events now -- only when CRM's
    "Sync Voice AI" button calls in. There is no background worker; the
    tenant_id comes from CRM's own tenant_sync_sources link for the CRM
    workspace that clicked, and CRM independently rejects any lead whose
    tenant is not linked to a CRM workspace."""
    from app.services import crm_outbox_service

    _require_sync_service_key(x_sync_api_key)
    tenant_id = body.tenant_id if body else None
    if not tenant_id:
        raise HTTPException(422, "tenant_id is required")
    return crm_outbox_service.sync_tenant(db, tenant_id, tiers=body.tiers)


@router.post("/crm/pending-summary")
def crm_pending_summary(
    body: SyncTriggerRequest | None = None,
    x_sync_api_key: str | None = Header(default=None, alias="X-Sync-Api-Key"),
    db=Depends(get_db),
):
    """Counts per Voice AI label for CRM's sync filter panel (service key only)."""
    from app.services import crm_outbox_service

    _require_sync_service_key(x_sync_api_key)
    tenant_id = body.tenant_id if body else None
    if not tenant_id:
        raise HTTPException(422, "tenant_id is required")
    return crm_outbox_service.waiting_by_tier(db, tenant_id)


class CrmConnectRequest(BaseModel):
    code: str


def _crm_connection_call(fn, *args):
    from app.services.crm_connection_service import CrmConnectionError

    try:
        return fn(*args)
    except CrmConnectionError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/crm/connection")
def crm_connection_status(admin=Depends(current_admin)):
    """Settings page: is this workspace linked to a DigiDARA CRM workspace?"""
    from app.services import crm_connection_service

    return _crm_connection_call(crm_connection_service.get_status, admin["tenant_id"])


@router.post("/crm/connect")
def crm_connect(data: CrmConnectRequest, admin=Depends(current_admin), db=Depends(get_db)):
    """One-time manual link: redeem the connect code generated in CRM Settings."""
    from app.services import crm_connection_service

    return _crm_connection_call(crm_connection_service.connect, db, admin["tenant_id"], data.code)


@router.delete("/crm/connection")
def crm_disconnect(admin=Depends(current_admin)):
    from app.services import crm_connection_service

    return _crm_connection_call(crm_connection_service.disconnect, admin["tenant_id"])


@router.post("/crm/call")
def trigger_call_from_crm(
    body: CallTriggerRequest,
    x_sync_api_key: str | None = Header(default=None, alias="X-Sync-Api-Key"),
    db=Depends(get_db),
):
    """CRM's "Call via Voice AI" button: upsert the lead as a Voice AI
    customer and place a real outbound call immediately, through the exact
    same path (upsert_customer + start_outbound_call) the dashboard's own
    manual call button and the Google-Sheets bulk-call flow already use --
    so do-not-call suppression, quota/subscription checks, and call-duration
    limits are all enforced exactly as they are for any other call.

    CRM-only: there is no logged-in-admin equivalent for this action, so the
    shared service key is required, not optional.
    """
    _require_sync_service_key(x_sync_api_key)

    from app.services import customer_service, telephony_service

    try:
        customer_id = customer_service.upsert_customer(
            db, tenant_id=body.tenant_id, name=body.name, phone=body.phone, language=body.language,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    return telephony_service.start_outbound_call(
        db, tenant_id=body.tenant_id, customer_id=customer_id, phone_number=body.phone, campaign_id=body.campaign_id,
    )


class WebhookSettingsInput(BaseModel):
    url: str
    auto_send: bool = True


class WebhookSendInput(BaseModel):
    tiers: list[str]


def _webhook_call(fn, *args):
    from app.services.webhook_service import WebhookError

    try:
        return fn(*args)
    except WebhookError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/webhook")
def webhook_settings(admin=Depends(current_admin), db=Depends(get_db)):
    """Settings > Webhook: configuration, waiting counts and recent deliveries."""
    from app.services import webhook_service

    tenant_id = admin["tenant_id"]
    settings = webhook_service.public_settings(db, tenant_id)
    if settings["configured"]:
        settings["waiting"] = webhook_service.waiting_by_tier(db, tenant_id)
        settings["deliveries"] = webhook_service.recent_deliveries(db, tenant_id)
    return settings


@router.put("/webhook")
def save_webhook(data: WebhookSettingsInput, admin=Depends(current_admin), db=Depends(get_db)):
    from app.services import webhook_service

    return _webhook_call(webhook_service.save_settings, db, admin["tenant_id"], data.url, data.auto_send)


@router.post("/webhook/rotate-secret")
def rotate_webhook_secret(admin=Depends(current_admin), db=Depends(get_db)):
    from app.services import webhook_service

    return _webhook_call(webhook_service.rotate_secret, db, admin["tenant_id"])


@router.delete("/webhook")
def remove_webhook(admin=Depends(current_admin), db=Depends(get_db)):
    from app.services import webhook_service

    webhook_service.remove_settings(db, admin["tenant_id"])
    return {"configured": False}


@router.post("/webhook/test")
def test_webhook(admin=Depends(current_admin), db=Depends(get_db)):
    from app.services import webhook_service

    return _webhook_call(webhook_service.send_test, db, admin["tenant_id"])


@router.post("/webhook/send")
def send_webhook_now(data: WebhookSendInput, admin=Depends(current_admin), db=Depends(get_db)):
    """"Send now": deliver waiting leads of the chosen labels to the webhook."""
    from app.services import crm_outbox_service, webhook_service

    tiers = [tier for tier in crm_outbox_service.ALL_TIERS if tier in set(data.tiers)]
    if not tiers:
        raise HTTPException(400, "Choose at least one of Hot, Warm, Cold, Unrated or Not called yet.")
    return _webhook_call(webhook_service.send_now, db, admin["tenant_id"], tiers)
