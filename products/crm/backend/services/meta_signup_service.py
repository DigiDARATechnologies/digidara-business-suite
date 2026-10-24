"""CRM-only Embedded Signup. Never changes the Meta app's global callback."""
import time
import secrets
import re
import requests
from flask import current_app

class SignupError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

def ready():
    c = current_app.config
    return bool(c.get("CRM_META_SIGNUP_ENABLED") and all(c.get(k) for k in
        ("CRM_META_APP_ID", "CRM_META_CONFIG_ID", "CRM_META_APP_SECRET", "CRM_META_WEBHOOK_VERIFY_TOKEN")))

def graph(method, path, token=None, **kwargs):
    version = current_app.config.get("WHATSAPP_GRAPH_API_VERSION", "v23.0")
    if not re.fullmatch(r"v[0-9]+\.0", version):
        raise SignupError("WhatsApp connection is not available.", 503)
    headers = {"Authorization": "Bearer " + token} if token else {}
    try:
        response = requests.request(method, f"https://graph.facebook.com/{version}/{path}",
            headers=headers, timeout=(5, 20), allow_redirects=False, **kwargs)
        data = response.json()
    except (requests.RequestException, ValueError):
        raise SignupError("Could not reach Meta. Please try connecting again.", 502) from None
    if not response.ok or not isinstance(data, dict) or data.get("error"):
        raise SignupError("Meta could not complete the connection. Check your business access and try again.", 502)
    return data

def exchange_and_validate(code, waba, phone):
    c = current_app.config
    token = graph("GET", "oauth/access_token", params={"client_id": c["CRM_META_APP_ID"],
        "client_secret": c["CRM_META_APP_SECRET"], "code": code}).get("access_token")
    if not isinstance(token, str) or not token:
        raise SignupError("Meta did not return a connection token.", 502)
    token = graph("GET", "oauth/access_token", params={"grant_type": "fb_exchange_token",
        "client_id": c["CRM_META_APP_ID"], "client_secret": c["CRM_META_APP_SECRET"],
        "fb_exchange_token": token}).get("access_token")
    if not isinstance(token, str) or not token:
        raise SignupError("Meta did not return a longer-lived connection token.", 502)
    detail = graph("GET", "debug_token", c["CRM_META_APP_ID"] + "|" + c["CRM_META_APP_SECRET"],
                   params={"input_token": token}).get("data", {})
    required = {"whatsapp_business_management", "whatsapp_business_messaging"}
    if not detail.get("is_valid") or str(detail.get("app_id")) != c["CRM_META_APP_ID"] or not required.issubset(set(detail.get("scopes", []))):
        raise SignupError("Grant WhatsApp messaging and management access to connect.")
    if detail.get("expires_at") and int(detail["expires_at"]) <= time.time():
        raise SignupError("The Meta connection expired. Please connect again.")
    numbers = graph("GET", f"{waba}/phone_numbers", token,
                    params={"fields": "id,display_phone_number,verified_name", "limit": 100})
    selected = next((n for n in numbers.get("data", []) if str(n.get("id")) == phone), None)
    if not selected:
        raise SignupError("The selected number does not belong to this WhatsApp account.")
    selected["token_expires_at"] = detail.get("expires_at") or 0
    return token, selected

def subscribe_and_register(token, waba, phone, reconnect=False, registration_pin=None, save_pin=None, mark_registered=None):
    c = current_app.config
    # Do not take a WABA away from Automation or another provider. Shared use is
    # a separate explicit routing feature. Fail closed when already subscribed.
    if not reconnect:
        subscriptions = graph("GET", f"{waba}/subscribed_apps", token)
        if subscriptions.get("data"):
            raise SignupError("This WhatsApp account is already connected to another application. Contact support to link it safely.", 409)
        pin = registration_pin or f"{secrets.randbelow(1000000):06d}"
        if save_pin: save_pin(pin)
        result = graph("POST", f"{phone}/register", token, json={"messaging_product": "whatsapp", "pin": pin})
        if not result.get("success"):
            raise SignupError("Meta has not activated the number. Please try again.", 502)
        if mark_registered: mark_registered()
    else:
        pin = None
    base = c["CRM_META_PUBLIC_URL"].rstrip("/")
    if not base.startswith("https://"):
        raise SignupError("The secure WhatsApp callback is not configured.", 503)
    result = graph("POST", f"{waba}/subscribed_apps", token, json={
        "override_callback_uri": base + "/api/settings/whatsapp/webhook",
        "verify_token": c["CRM_META_WEBHOOK_VERIFY_TOKEN"]})
    if not result.get("success"):
        raise SignupError("Meta has not confirmed message delivery setup. Please reconnect.", 502)
    return pin
