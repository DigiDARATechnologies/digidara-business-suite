"""Thin wrapper around the Meta Graph API endpoints needed for WhatsApp
Embedded Signup and the Cloud API send/receive flow.

Reference: https://developers.facebook.com/docs/whatsapp/embedded-signup
           https://developers.facebook.com/docs/whatsapp/cloud-api
"""
import logging
import os

import httpx

logger = logging.getLogger("digidara.whatsapp")

GRAPH_API_VERSION = os.environ.get("META_GRAPH_API_VERSION", "v21.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

_TIMEOUT = 15.0


class WhatsAppAPIError(RuntimeError):
    pass


def _app_credentials() -> tuple[str, str]:
    app_id = os.environ.get("META_APP_ID")
    app_secret = os.environ.get("META_APP_SECRET")
    if not app_id or not app_secret:
        raise WhatsAppAPIError("META_APP_ID and META_APP_SECRET must be configured.")
    return app_id, app_secret


def exchange_code_for_long_lived_token(code: str) -> str:
    """Exchange an Embedded Signup authorization `code` for a long-lived
    (~60 day) access token. Two-step exchange per Meta's OAuth flow: the
    code first yields a short-lived token, which is then itself exchanged
    for the long-lived one.
    """
    app_id, app_secret = _app_credentials()

    resp = httpx.get(
        f"{GRAPH_BASE}/oauth/access_token",
        params={"client_id": app_id, "client_secret": app_secret, "code": code},
        timeout=_TIMEOUT,
    )
    if resp.status_code != 200:
        raise WhatsAppAPIError(f"Authorization code exchange failed: {resp.text}")
    short_lived = resp.json().get("access_token")
    if not short_lived:
        raise WhatsAppAPIError("Meta did not return an access token for this authorization code.")

    resp2 = httpx.get(
        f"{GRAPH_BASE}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": short_lived,
        },
        timeout=_TIMEOUT,
    )
    if resp2.status_code != 200:
        raise WhatsAppAPIError(f"Long-lived token exchange failed: {resp2.text}")
    long_lived = resp2.json().get("access_token")
    if not long_lived:
        raise WhatsAppAPIError("Meta did not return a long-lived access token.")
    return long_lived


def fetch_display_phone_number(phone_number_id: str, access_token: str) -> str | None:
    """Best-effort lookup of the human-readable number. Returns None (never
    raises) so a lookup failure — e.g. a test-number token with narrower
    scopes — doesn't block the connection from being saved.
    """
    try:
        resp = httpx.get(
            f"{GRAPH_BASE}/{phone_number_id}",
            params={"fields": "display_phone_number", "access_token": access_token},
            timeout=_TIMEOUT,
        )
    except httpx.HTTPError:
        return None
    if resp.status_code != 200:
        return None
    return resp.json().get("display_phone_number")


def subscribe_app_to_waba(
    waba_id: str,
    access_token: str,
    *,
    override_callback_uri: str | None = None,
    verify_token: str | None = None,
) -> None:
    """Tell Meta to deliver this WhatsApp Business Account's message events to a webhook.

    Default (our own Meta app): subscribes the app that owns `access_token`. Best-effort, a test
    number may already be subscribed, so a failure only logs a warning and must not block saving.

    With `override_callback_uri` (the customer connects a token from THEIR OWN Meta app): Meta
    otherwise sends this account's messages to that app's webhook, never ours. The override points
    this one account at our URL instead, so a failure raises WhatsAppAPIError -- without it no
    message would ever reach us.
    """
    payload: dict[str, str] = {}
    if override_callback_uri:
        payload = {"override_callback_uri": override_callback_uri, "verify_token": verify_token or ""}
    try:
        resp = httpx.post(
            f"{GRAPH_BASE}/{waba_id}/subscribed_apps",
            params={"access_token": access_token},
            json=payload or None,
            timeout=_TIMEOUT,
        )
    except httpx.HTTPError as exc:
        if override_callback_uri:
            raise WhatsAppAPIError(f"Could not reach Meta to subscribe the account: {exc}") from exc
        logger.warning("WhatsApp subscribe_app_to_waba network error for waba %s: %s", waba_id, exc)
        return
    if resp.status_code >= 400:
        if override_callback_uri:
            raise WhatsAppAPIError(f"Meta refused to route this account's messages to us: {resp.text[:300]}")
        logger.warning("WhatsApp subscribe_app_to_waba refused for waba %s: %s", waba_id, resp.text[:300])


def download_whatsapp_photo(*, media_id: str, access_token: str) -> tuple[bytes, str]:
    """(bytes, mime type) of a photo a customer sent. Raises media_download.MediaError."""
    from media_download import download_whatsapp_image

    return download_whatsapp_image(GRAPH_BASE, media_id, access_token)


def send_whatsapp_text(*, phone_number_id: str, access_token: str, to: str, text: str) -> None:
    resp = httpx.post(
        f"{GRAPH_BASE}/{phone_number_id}/messages",
        headers={"Authorization": f"Bearer {access_token}"},
        json={
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            # WhatsApp caps text message bodies at 4096 characters.
            "text": {"body": text[:4096]},
        },
        timeout=_TIMEOUT,
    )
    if resp.status_code >= 300:
        raise WhatsAppAPIError(f"Failed to send WhatsApp message ({resp.status_code}): {resp.text}")


def send_whatsapp_template(
    *, phone_number_id: str, access_token: str, to: str, template_name: str, language: str, body_params: list[str]
) -> None:
    """Send an approved message template -- the only kind of message WhatsApp lets a business start
    outside the 24-hour customer-service window. `body_params` fill {{1}}, {{2}}, ... in order."""
    resp = httpx.post(
        f"{GRAPH_BASE}/{phone_number_id}/messages",
        headers={"Authorization": f"Bearer {access_token}"},
        json={
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language},
                "components": [
                    {"type": "body", "parameters": [{"type": "text", "text": value} for value in body_params]}
                ],
            },
        },
        timeout=_TIMEOUT,
    )
    if resp.status_code >= 300:
        raise WhatsAppAPIError(f"Failed to send WhatsApp template ({resp.status_code}): {resp.text}")


def send_whatsapp_typing(*, phone_number_id: str, access_token: str, message_id: str) -> None:
    """Mark the customer's message as read and show "typing…" until the reply arrives (WhatsApp clears it
    after ~25 seconds). Best effort."""
    httpx.post(
        f"{GRAPH_BASE}/{phone_number_id}/messages",
        headers={"Authorization": f"Bearer {access_token}"},
        json={
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": message_id,
            "typing_indicator": {"type": "text"},
        },
        timeout=5.0,
    )
