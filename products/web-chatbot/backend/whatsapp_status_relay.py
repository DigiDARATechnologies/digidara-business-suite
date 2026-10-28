"""Relay signed Meta delivery events; never send messages or change subscriptions."""
import os
import httpx


def relay_statuses(payload, raw_body, signature):
    url = os.getenv("CRM_WHATSAPP_STATUS_URL", "").strip()
    if not url or not any(
        change.get("value", {}).get("statuses")
        for entry in payload.get("entry", []) if isinstance(entry, dict)
        for change in entry.get("changes", []) if isinstance(change, dict)
    ):
        return
    # Operator configuration only. Never derive the destination from webhook data.
    if url not in {"https://crm.digidaraaibusiness.com/api/campaigns/meta-status-events",
                   "https://crm.bizdara.com/api/campaigns/meta-status-events"}:
        raise RuntimeError("Invalid CRM status relay configuration")
    try:
        response = httpx.post(url, content=raw_body, headers={
            "Content-Type": "application/json", "X-Hub-Signature-256": signature,
        }, timeout=5, follow_redirects=False)
        if not 200 <= response.status_code < 300:
            raise RuntimeError("CRM status relay unavailable")
    except httpx.RequestError:
        raise RuntimeError("CRM status relay unavailable") from None
