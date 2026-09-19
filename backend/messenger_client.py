"""Thin wrapper around Meta Graph API calls used by Messenger."""
import os

import httpx

GRAPH_API_VERSION = os.environ.get("META_GRAPH_API_VERSION", "v21.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
_TIMEOUT = 15.0


class MessengerAPIError(RuntimeError):
    pass


def _app_credentials() -> tuple[str, str]:
    app_id = os.environ.get("META_APP_ID")
    app_secret = os.environ.get("META_APP_SECRET")
    if not app_id or not app_secret:
        raise MessengerAPIError("META_APP_ID and META_APP_SECRET must be configured.")
    return app_id, app_secret


def exchange_code_for_page_token(
    code: str, page_id: str, redirect_uri: str | None = None
) -> tuple[str, str | None]:
    app_id, app_secret = _app_credentials()
    params = {"client_id": app_id, "client_secret": app_secret, "code": code}
    if redirect_uri:
        params["redirect_uri"] = redirect_uri
    response = httpx.get(
        f"{GRAPH_BASE}/oauth/access_token",
        params=params,
        timeout=_TIMEOUT,
    )
    if response.status_code != 200:
        raise MessengerAPIError(f"Authorization code exchange failed: {response.text}")
    short_token = response.json().get("access_token")
    if not short_token:
        raise MessengerAPIError("Meta did not return an access token.")

    response = httpx.get(
        f"{GRAPH_BASE}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token", "client_id": app_id,
            "client_secret": app_secret, "fb_exchange_token": short_token,
        },
        timeout=_TIMEOUT,
    )
    if response.status_code != 200:
        raise MessengerAPIError(f"Long-lived token exchange failed: {response.text}")
    user_token = response.json().get("access_token")

    response = httpx.get(
        f"{GRAPH_BASE}/me/accounts",
        params={"fields": "id,name,access_token", "access_token": user_token},
        timeout=_TIMEOUT,
    )
    if response.status_code != 200:
        raise MessengerAPIError(f"Could not load Facebook Pages: {response.text}")
    page = next((item for item in response.json().get("data", []) if str(item.get("id")) == page_id), None)
    if not page or not page.get("access_token"):
        raise MessengerAPIError("The selected Facebook Page is unavailable to this account.")
    return page["access_token"], page.get("name")


def fetch_page_name(page_id: str, page_access_token: str) -> str | None:
    try:
        response = httpx.get(f"{GRAPH_BASE}/{page_id}", params={"fields": "name", "access_token": page_access_token}, timeout=_TIMEOUT)
    except httpx.HTTPError:
        return None
    if response.status_code != 200:
        return None
    return response.json().get("name")


def subscribe_page(page_id: str, page_access_token: str) -> None:
    response = httpx.post(
        f"{GRAPH_BASE}/{page_id}/subscribed_apps",
        params={"subscribed_fields": "messages,messaging_postbacks", "access_token": page_access_token}, timeout=_TIMEOUT,
    )
    if response.status_code >= 300:
        raise MessengerAPIError(f"Could not subscribe the Page to Messenger webhooks: {response.text}")


def send_messenger_text(*, page_access_token: str, recipient_id: str, text: str) -> None:
    response = httpx.post(
        f"{GRAPH_BASE}/me/messages", params={"access_token": page_access_token},
        json={"recipient": {"id": recipient_id}, "messaging_type": "RESPONSE", "message": {"text": text[:2000]}}, timeout=_TIMEOUT,
    )
    if response.status_code >= 300:
        raise MessengerAPIError(f"Failed to send Messenger message ({response.status_code}): {response.text}")
