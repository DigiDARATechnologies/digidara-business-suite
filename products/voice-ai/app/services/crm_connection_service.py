"""One-time manual link between this Voice AI tenant and a DigiDARA CRM workspace.

The CRM admin generates a connect code in CRM Settings; a Voice AI admin pastes
it into Voice AI Settings and this service redeems it with CRM, server-to-server.
CRM's tenant_sync_sources row is the single source of truth for the link, so
status and disconnect are also asked of CRM rather than stored here.

Every call is signed exactly like lead delivery (crm_outbox_service):
X-CRM-API-Key + X-CRM-Timestamp + X-CRM-Signature over "{timestamp}.{raw_body}",
using the shared operator CRM_INTEGRATION_* values -- never a tenant-supplied
endpoint, so a tenant cannot point this at a URL of their choosing.

Linking does not deliver anything. Leads still move only when someone clicks
"Sync Voice AI" in CRM (POST /integrations/crm/sync with the service key).
"""
from __future__ import annotations

import json
import os
import time
from typing import Any

import requests

from app.services.crm_outbox_service import SOURCE_SYSTEM, _crm_signature


class CrmConnectionError(Exception):
    """CRM rejected the request or could not be reached; message is user-facing."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _crm_base_url() -> str:
    explicit = (os.getenv("CRM_CONNECT_BASE_URL") or "").strip().rstrip("/")
    if explicit:
        return explicit
    # Derive from the lead-delivery URL (".../api/integrations/leads").
    delivery = (os.getenv("CRM_INTEGRATION_URL") or "").strip()
    marker = "/api/integrations"
    return delivery.split(marker, 1)[0] + marker if marker in delivery else ""


def _signed_post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    base = _crm_base_url()
    api_key = (os.getenv("CRM_INTEGRATION_API_KEY") or "").strip()
    secret = (os.getenv("CRM_INTEGRATION_SIGNING_SECRET") or "").strip()
    if not (base and api_key and secret):
        raise CrmConnectionError("CRM connection is not configured on this server.", 503)
    body = json.dumps(payload).encode("utf-8")
    timestamp = str(int(time.time()))
    try:
        response = requests.post(
            f"{base}{path}",
            data=body,
            headers={
                "Content-Type": "application/json",
                "X-CRM-API-Key": api_key,
                "X-CRM-Timestamp": timestamp,
                "X-CRM-Signature": _crm_signature(secret, timestamp, body),
            },
            timeout=10,
        )
    except requests.RequestException as exc:
        raise CrmConnectionError("Could not reach CRM. Try again in a moment.") from exc
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.status_code >= 400:
        message = data.get("message") if isinstance(data, dict) else None
        status = response.status_code if response.status_code in (400, 409) else 502
        raise CrmConnectionError(message or "CRM rejected the request.", status)
    return data if isinstance(data, dict) else {}


def _tenant_name(db: Any, tenant_id: int) -> str | None:
    cursor = db.cursor()
    cursor.execute("SELECT name FROM tenants WHERE id=%s", (tenant_id,))
    row = cursor.fetchone()
    return (row or {}).get("name")


def get_status(tenant_id: int) -> dict[str, Any]:
    data = _signed_post("/connect/status", {"source_system": SOURCE_SYSTEM, "source_tenant_id": str(tenant_id)})
    return {
        "connected": bool(data.get("connected")),
        "crm_workspace_name": data.get("crm_workspace_name"),
        "connected_at": data.get("connected_at"),
    }


def connect(db: Any, tenant_id: int, code: str) -> dict[str, Any]:
    code = (code or "").strip()
    if not code:
        raise CrmConnectionError("Enter the connect code from CRM Settings.", 400)
    data = _signed_post("/connect/redeem", {
        "code": code,
        "source_system": SOURCE_SYSTEM,
        "source_tenant_id": str(tenant_id),
        "source_tenant_name": _tenant_name(db, tenant_id),
    })
    return {"connected": True, "crm_workspace_name": data.get("crm_workspace_name")}


def disconnect(tenant_id: int) -> dict[str, Any]:
    _signed_post("/connect/unlink", {"source_system": SOURCE_SYSTEM, "source_tenant_id": str(tenant_id)})
    return {"connected": False}
