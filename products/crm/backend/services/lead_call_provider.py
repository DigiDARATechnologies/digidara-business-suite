"""Plivo adapter. Credentials stay in process environment; no AI voice connection."""
import os
import re
from urllib.parse import urlsplit
from flask import current_app
from plivo import RestClient
from plivo.utils import validate_v3_signature


def setting(key, default=""):
    return current_app.config.get(key, os.getenv(key, default))


def phone(value):
    raw = str(value or "").strip()
    if not re.fullmatch(r"\+?[0-9 ()-]+", raw):
        raise ValueError("Enter a valid phone number including its country code.")
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10 and not raw.startswith("+"):
        digits = "91" + digits
    if not re.fullmatch(r"[1-9][0-9]{7,14}", digits):
        raise ValueError("Enter a valid phone number including its country code.")
    return "+" + digits


def configuration(tenant_id):
    allowed = {x.strip() for x in str(setting("CRM_CALL_TENANT_IDS")).split(",")}
    if str(setting("CRM_CALL_ENABLED", "false")).lower() != "true" or str(tenant_id) not in allowed:
        raise ValueError("Human calling is not enabled for this workspace. Contact your administrator.")
    base = str(setting("CRM_CALL_PUBLIC_URL")).rstrip("/")
    parsed = urlsplit(base)
    if parsed.scheme != "https" or not parsed.hostname or parsed.query or parsed.fragment or parsed.path or parsed.username:
        raise ValueError("Configure the public HTTPS CRM calling callback origin.")
    if not setting("PLIVO_AUTH_ID") or not setting("PLIVO_AUTH_TOKEN"):
        raise ValueError("Plivo calling credentials are not configured on the CRM backend.")
    caller = phone(setting("CRM_CALL_CALLER_ID"))
    if not caller:
        raise ValueError("Configure an approved CRM caller ID.")
    return base, caller


def max_seconds():
    return min(1800, max(60, int(setting("CRM_CALL_MAX_SECONDS", 1800))))


def callback(call, kind):
    return str(setting("CRM_CALL_PUBLIC_URL")).rstrip("/") + f"/api/call-webhooks/{call.id}/{kind}"


class Provider:
    def __init__(self):
        self.client = RestClient(setting("PLIVO_AUTH_ID"), setting("PLIVO_AUTH_TOKEN"), timeout=15)

    def start(self, call):
        response = self.client.calls.create(
            from_=call.caller_id, to_=call.staff_phone,
            answer_url=callback(call, "answer"), answer_method="POST",
            ring_url=callback(call, "ring"), ring_method="POST",
            hangup_url=callback(call, "hangup"), hangup_method="POST",
            fallback_url=callback(call, "fallback"), fallback_method="POST",
            ring_timeout=40, time_limit=max_seconds(),
        )
        return str(response.request_uuid)

    def terminate(self, call):
        failures = []
        for identifier in {call.staff_call_id, call.lead_call_id} - {None, ""}:
            try:
                self.client.calls.delete(identifier)
            except Exception:
                failures.append(identifier)
        if not call.staff_call_id and call.staff_request_id:
            try:
                self.client.calls.cancel(call.staff_request_id)
            except Exception:
                failures.append("request")
        return not failures and bool(call.staff_call_id or call.staff_request_id)

    def details(self, identifier):
        return self.client.calls.get(call_uuid=identifier)

    def recording(self, identifier):
        return self.client.recordings.get(recording_id=identifier)


def signed(call, kind, form, headers):
    nonce = headers.get("X-Plivo-Signature-V3-Nonce", "")
    signature = headers.get("X-Plivo-Signature-V3", "")
    token = setting("PLIVO_AUTH_TOKEN")
    return bool(nonce and signature and token and validate_v3_signature(
        "POST", callback(call, kind), nonce, token, signature, dict(form)
    ))
