"""Read the explicitly linked Automation inbox; never generate or send replies."""
import hashlib
import hmac
import json
import re
import time

import requests
from flask import current_app
from werkzeug.exceptions import Conflict, ServiceUnavailable, BadGateway

from models import TenantSyncSource
from routes.utils import current_tenant_id, current_user, has_permission
from services.whatsapp_service import whatsapp_credentials


def phone_key(value):
    digits = re.sub(r"\D", "", str(value or ""))
    return "91" + digits if len(digits) == 10 else digits


def shared_inbox(phone=None, offset=0):
    tenant_id = current_tenant_id()
    mapping = TenantSyncSource.query.filter_by(crm_tenant_id=tenant_id, source_system="chatbot").first()
    if not mapping:
        return None  # Only the existing legacy inbox may be used when unlinked.
    _, phone_id, _ = whatsapp_credentials(tenant_id)
    if not phone_id:
        raise Conflict("Connect the same WhatsApp number in CRM and Automation to share conversations.")
    allowed = None
    if not has_permission(current_user(), "leads", "assign"):
        from routes.communication import scoped_customers, scoped_leads, normalize_phone
        from models import Customer, Lead
        allowed = {phone_key(row[0]) for row in
                   list(scoped_customers().with_entities(Customer.phone).all()) +
                   list(scoped_leads().with_entities(Lead.phone).all()) if row[0]}
        if phone is not None and phone_key(phone) not in allowed:
            from werkzeug.exceptions import NotFound
            raise NotFound("Conversation not found.")
    config = current_app.config
    key = config.get("CRM_INTEGRATION_API_KEY") or ""
    secret = config.get("CRM_INTEGRATION_SIGNING_SECRET") or ""
    if not key or not secret:
        raise ServiceUnavailable("Shared WhatsApp inbox is not configured.")
    url = config.get("AUTOMATION_INBOX_URL") or "https://api.automation.bizdara.com/internal/crm/whatsapp-inbox"
    if url != "https://api.automation.bizdara.com/internal/crm/whatsapp-inbox":
        raise ServiceUnavailable("Invalid shared inbox server configuration.")
    body = {"tenant_id": mapping.source_tenant_id, "phone_number_id": str(phone_id), "offset": offset}
    if phone is not None:
        body["phone"] = phone
    raw = json.dumps(body, separators=(",", ":")).encode()
    stamp = str(int(time.time()))
    signature = hmac.new(secret.encode(), b"whatsapp-inbox.v1\n" + stamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    try:
        response = requests.post(url, data=raw, headers={"Content-Type": "application/json",
            "X-CRM-API-Key": key, "X-CRM-Timestamp": stamp, "X-CRM-Signature": signature},
            timeout=(3, 12), allow_redirects=False)
        if response.status_code == 409:
            raise Conflict("The linked Automation workspace must use the same WhatsApp number as CRM.")
        response.raise_for_status()
        if response.status_code != 200:
            raise BadGateway("The shared WhatsApp inbox is unavailable.")
        result = response.json()
        if not isinstance(result, dict) or result.get("source") != "automation":
            raise ValueError("Invalid inbox response")
        if allowed is not None and phone is None:
            from routes.communication import normalize_phone
            result["items"] = [item for item in result.get("items", []) if phone_key(item.get("phone")) in allowed]
            result["total"] = len(result["items"])
        return result
    except (requests.RequestException, ValueError):
        raise BadGateway("Could not load Automation conversations. Please try again.") from None
