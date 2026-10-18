import json
import re

import requests
from flask import current_app
from extensions import db
from models import CompanySettings
from routes.utils import current_tenant_id
from services.integration_service import integration_config
from services.billing_usage_service import record_usage


def whatsapp_recipient(value):
    digits = re.sub(r"\D+", "", str(value or ""))
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 10:
        digits = f"91{digits}"
    return digits


def whatsapp_credentials(tenant_id=None):
    resolved_tenant_id = tenant_id or current_tenant_id()
    settings = CompanySettings.query.filter_by(tenant_id=resolved_tenant_id).first()
    configured = integration_config("whatsapp", tenant_id=resolved_tenant_id)
    token = (
        configured.get("api_key")
        or configured.get("access_token")
        or (settings.whatsapp_api_token if settings else "")
        or ((current_app.config.get("WHATSAPP_ACCESS_TOKEN") or current_app.config.get("WHATSAPP_TOKEN")) if resolved_tenant_id == 1 else "")
    )
    phone_number_id = (
        configured.get("sender_number")
        or configured.get("phone_number_id")
        or (settings.whatsapp_phone_number_id if settings else "")
        or (current_app.config.get("WHATSAPP_PHONE_NUMBER_ID") if resolved_tenant_id == 1 else "")
    )
    version = current_app.config.get("WHATSAPP_GRAPH_API_VERSION") or "v23.0"
    api_url = str(configured.get("api_url") or f"https://graph.facebook.com/{version}").rstrip("/")
    return token, phone_number_id, api_url


def whatsapp_meta_config(tenant_id=None):
    resolved_tenant_id = tenant_id or current_tenant_id()
    legacy_tenant = resolved_tenant_id == 1
    configured = integration_config("whatsapp", tenant_id=resolved_tenant_id)
    token, phone_number_id, api_url = whatsapp_credentials(resolved_tenant_id)
    return {
        "token": token,
        "phone_number_id": phone_number_id,
        "waba_id": configured.get("waba_id") or configured.get("business_account_id") or (current_app.config.get("WHATSAPP_BUSINESS_ACCOUNT_ID") if legacy_tenant else "") or "",
        "api_url": api_url,
        "app_secret": current_app.config.get("WHATSAPP_APP_SECRET") or configured.get("app_secret") or "",
        "verify_token": current_app.config.get("WHATSAPP_WEBHOOK_VERIFY_TOKEN") or configured.get("verify_token") or "",
    }


def safe_response(response):
    try:
        data = response.json() if response.content else {}
    except ValueError:
        data = {}
    result = {"ok": response.ok, "status_code": response.status_code, "data": data}
    if not response.ok:
        error = data.get("error") if isinstance(data, dict) else {}
        result.update({
            "error": str((error or {}).get("message") or "Meta WhatsApp request failed")[:500],
            "error_code": str((error or {}).get("code") or response.status_code),
            "transient": response.status_code == 429 or response.status_code >= 500 or bool((error or {}).get("is_transient")),
        })
    return result


def validate_whatsapp_credentials(require_waba=False):
    config = whatsapp_meta_config()
    missing = []
    if not config["token"]:
        missing.append("access token")
    if not config["phone_number_id"]:
        missing.append("Phone Number ID")
    if require_waba and not config["waba_id"]:
        missing.append("WhatsApp Business Account ID")
    return {"ok": not missing, "missing": missing, "configured": not missing}


def derive_waba_id(tenant_id=None):
    config = whatsapp_meta_config(tenant_id)
    if config["waba_id"]:
        return {"ok": True, "waba_id": config["waba_id"]}
    return {
        "ok": False,
        "status_code": 400,
        "error_code": "missing_waba_id",
        "error": "WhatsApp Business Account ID is required. Add it in Settings > Company & Integrations, then refresh templates again.",
    }


def fetch_approved_templates(after=None, limit=100, tenant_id=None):
    result = fetch_whatsapp_templates(after=after, limit=limit, tenant_id=tenant_id)
    if result.get("ok"):
        result["templates"] = [item for item in result.get("templates", []) if str(item.get("status", "")).upper() == "APPROVED"]
    return result


def fetch_whatsapp_templates(after=None, limit=100, tenant_id=None):
    config = whatsapp_meta_config(tenant_id)
    waba = derive_waba_id(tenant_id)
    if not waba.get("ok"):
        return waba
    params = {
        "fields": "id,name,language,status,category,components",
        "limit": max(1, min(int(limit or 100), 100)),
    }
    if after:
        params["after"] = after
    try:
        response = requests.get(
            f"{config['api_url']}/{waba['waba_id']}/message_templates",
            params=params,
            headers={"Authorization": f"Bearer {config['token']}"},
            timeout=20,
        )
        result = safe_response(response)
        if result["ok"]:
            payload = result.get("data") or {}
            result["templates"] = payload.get("data", [])
            result["paging"] = payload.get("paging") or {}
            result["waba_id"] = waba["waba_id"]
        return result
    except requests.RequestException as exc:
        return {"ok": False, "error": f"Meta template synchronization failed: {exc}", "transient": True}


def submit_whatsapp_template(payload):
    """Submit a prepared template payload to the current tenant's WABA."""
    config = whatsapp_meta_config()
    waba = derive_waba_id()
    if not waba.get("ok"):
        return waba
    if not config["token"]:
        return {"ok": False, "status_code": 400, "error": "WhatsApp access token is required."}
    try:
        response = requests.post(
            f"{config['api_url']}/{waba['waba_id']}/message_templates",
            json=payload,
            headers={"Authorization": f"Bearer {config['token']}"},
            timeout=30,
        )
        result = safe_response(response)
        result["waba_id"] = waba["waba_id"]
        return result
    except requests.RequestException as exc:
        return {"ok": False, "error": f"Meta template submission failed: {exc}", "transient": True}


def upload_template_sample(file_bytes, mime_type, filename):
    """Upload review-only header media through Meta's resumable upload flow."""
    config = whatsapp_meta_config()
    integration = integration_config("whatsapp")
    app_id = str(integration.get("app_id") or current_app.config.get("WHATSAPP_APP_ID") or "").strip()
    if not config["token"] or not app_id:
        return {"ok": False, "status_code": 400, "error": "Meta App ID and WhatsApp access token are required for sample media."}
    try:
        session_response = requests.post(
            f"{config['api_url']}/{app_id}/uploads",
            params={"file_name": filename, "file_length": len(file_bytes), "file_type": mime_type},
            headers={"Authorization": f"Bearer {config['token']}"},
            timeout=20,
        )
        session_result = safe_response(session_response)
        session_id = str((session_result.get("data") or {}).get("id") or "")
        if not session_result.get("ok") or not session_id:
            return session_result
        upload_response = requests.post(
            f"{config['api_url']}/{session_id}",
            data=file_bytes,
            headers={"Authorization": f"OAuth {config['token']}", "file_offset": "0", "Content-Type": "application/octet-stream"},
            timeout=30,
        )
        upload_result = safe_response(upload_response)
        upload_result["handle"] = str((upload_result.get("data") or {}).get("h") or "")
        return upload_result
    except requests.RequestException as exc:
        return {"ok": False, "error": f"Meta sample upload failed: {exc}", "transient": True}


def upload_whatsapp_media(file_stream, mime_type, filename):
    config = whatsapp_meta_config()
    if not config["token"] or not config["phone_number_id"]:
        return {"ok": False, "error": "WhatsApp credentials are not configured."}
    try:
        response = requests.post(
            f"{config['api_url']}/{config['phone_number_id']}/media",
            data={"messaging_product": "whatsapp", "type": mime_type},
            files={"file": (filename, file_stream, mime_type)},
            headers={"Authorization": f"Bearer {config['token']}"},
            timeout=30,
        )
        result = safe_response(response)
        result["media_id"] = str((result.get("data") or {}).get("id") or "")
        return result
    except requests.RequestException as exc:
        return {"ok": False, "error": f"Meta media upload failed: {exc}", "transient": True}


def send_whatsapp(to, body, tenant_id=None):
    resolved_tenant_id = tenant_id or current_tenant_id()
    token, phone_number_id, api_url = whatsapp_credentials(resolved_tenant_id)
    recipient = whatsapp_recipient(to)
    if not recipient:
        return {"ok": False, "skipped": True, "error": "Recipient phone number is required.", "recipient_phone": recipient, "transport": "text"}
    if not token or not phone_number_id:
        return {"ok": False, "skipped": True, "error": "WhatsApp Phone Number ID and API token are required in Settings > Integrations.", "recipient_phone": recipient, "transport": "text"}
    url = f"{api_url}/{phone_number_id}/messages"
    payload = {"messaging_product": "whatsapp", "to": recipient, "type": "text", "text": {"body": body}}
    try:
        res = requests.post(url, json=payload, headers={"Authorization": f"Bearer {token}"}, timeout=15)
        result = {**safe_response(res), "recipient_phone": recipient, "transport": "text"}
        if result.get("ok"):
            record_usage(
                resolved_tenant_id, "whatsapp", "message", external_id=provider_message_id(result),
                metadata={"transport": "text"},
            )
        return result
    except requests.RequestException as exc:
        return {"ok": False, "error": str(exc), "recipient_phone": recipient, "transport": "text"}


def send_whatsapp_template(to, template_name, language_code, body_params=None, url_button_params=None, header_media_id=None, tenant_id=None):
    resolved_tenant_id = tenant_id or current_tenant_id()
    token, phone_number_id, api_url = whatsapp_credentials(resolved_tenant_id)
    recipient = whatsapp_recipient(to)
    if not recipient:
        return {"ok": False, "skipped": True, "error": "Recipient phone number is required.", "recipient_phone": recipient, "transport": "template", "template_name": template_name}
    if not token or not phone_number_id:
        return {"ok": False, "skipped": True, "error": "WhatsApp Phone Number ID and API token are required in Settings > Integrations.", "recipient_phone": recipient, "transport": "template", "template_name": template_name}
    if not template_name:
        return {"ok": False, "skipped": True, "error": "WhatsApp template name is required.", "recipient_phone": recipient, "transport": "template", "template_name": template_name}

    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code or "en"},
        },
    }
    params = [str(value or "") for value in (body_params or [])]
    components = []
    if header_media_id:
        components.append({
            "type": "header",
            "parameters": [{"type": "image", "image": {"id": str(header_media_id)}}],
        })
    if params:
        components.append({
            "type": "body",
            "parameters": [{"type": "text", "text": value} for value in params],
        })
    for index, value in enumerate(url_button_params or []):
        components.append({
            "type": "button",
            "sub_type": "url",
            "index": str(index),
            "parameters": [{"type": "text", "text": str(value or "")}],
        })
    if components:
        payload["template"]["components"] = components

    url = f"{api_url}/{phone_number_id}/messages"
    try:
        res = requests.post(url, json=payload, headers={"Authorization": f"Bearer {token}"}, timeout=15)
        result = {**safe_response(res), "recipient_phone": recipient, "transport": "template", "template_name": template_name}
        if result.get("ok"):
            record_usage(
                resolved_tenant_id, "whatsapp", "template_message", external_id=provider_message_id(result),
                metadata={"transport": "template", "template_name": template_name},
            )
        return result
    except requests.RequestException as exc:
        return {"ok": False, "error": str(exc), "recipient_phone": recipient, "transport": "template", "template_name": template_name}


def provider_message_id(result):
    messages = (result.get("data") or {}).get("messages") if isinstance(result, dict) else None
    return str((messages or [{}])[0].get("id") or "")


def safe_provider_response(result):
    sanitized = {
        key: value for key, value in (result or {}).items()
        if key not in {"token", "access_token", "headers"}
    }
    return json.dumps(sanitized, ensure_ascii=False, default=str)[:16000]
