"""Manual workspace linking; CRM stores the single source of truth."""
import json
import os
import time
import httpx
from sqlalchemy.orm import Session
from models import Tenant
from crm_outbox_service import _crm_signature, SOURCE_SYSTEM


class CrmConnectionError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _signed_post(path: str, payload: dict) -> dict:
    base = (os.getenv("CRM_CONNECT_BASE_URL") or "").strip().rstrip("/")
    if not base:
        endpoint = (os.getenv("CRM_INTEGRATION_URL") or "").strip()
        base = endpoint.split("/api/integrations", 1)[0] + "/api/integrations" if "/api/integrations" in endpoint else ""
    key = (os.getenv("CRM_INTEGRATION_API_KEY") or "").strip()
    secret = (os.getenv("CRM_INTEGRATION_SIGNING_SECRET") or "").strip()
    if not (base and key and secret):
        raise CrmConnectionError("CRM connection is not configured on this server.", 503)
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    timestamp = str(int(time.time()))
    try:
        response = httpx.post(base + path, content=body, headers={
            "Content-Type": "application/json", "X-CRM-API-Key": key,
            "X-CRM-Timestamp": timestamp, "X-CRM-Signature": _crm_signature(secret, timestamp, body),
        }, timeout=10, follow_redirects=False)
    except httpx.RequestError as exc:
        raise CrmConnectionError("Could not reach CRM. Try again shortly.") from exc
    try:
        result = response.json()
    except ValueError:
        result = {}
    if not 200 <= response.status_code < 300:
        message = result.get("message") if isinstance(result, dict) else None
        raise CrmConnectionError(message or "CRM rejected the connection request.", response.status_code if response.status_code in (400,409) else 502)
    if not isinstance(result, dict) or not isinstance(result.get("connected"), bool):
        raise CrmConnectionError("CRM returned an invalid connection response.")
    return result


def connection_status(tenant_id: str) -> dict:
    return _signed_post("/connect/status", {"source_system": SOURCE_SYSTEM, "source_tenant_id": tenant_id})


def connect(db: Session, tenant_id: str, code: str) -> dict:
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise CrmConnectionError("Workspace not found.", 404)
    return _signed_post("/connect/redeem", {"source_system": SOURCE_SYSTEM, "source_tenant_id": tenant_id,
                        "source_tenant_name": tenant.name, "code": code.strip()})


def disconnect(tenant_id: str) -> dict:
    return _signed_post("/connect/unlink", {"source_system": SOURCE_SYSTEM, "source_tenant_id": tenant_id})
