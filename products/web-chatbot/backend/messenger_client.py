"""Thin wrapper around Meta Graph API calls used by Messenger."""
import logging
import os

import httpx

logger = logging.getLogger("digidara.messenger")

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
    pages = list_managed_pages(exchange_code_for_user_token(code, redirect_uri))
    page = next((item for item in pages if str(item.get("id")) == page_id), None)
    if not page or not page.get("access_token"):
        raise MessengerAPIError("The selected Facebook Page is unavailable to this account.")
    return page["access_token"], page.get("name")


def exchange_code_for_user_token(code: str, redirect_uri: str | None = None) -> str:
    """Facebook Login code -> long-lived user token."""
    app_id, app_secret = _app_credentials()
    # Popup (JS SDK) codes are bound to whatever redirect Facebook used for the
    # dialog, which varies with the app's login settings. Meta answers 36008 when
    # it differs, so try the plausible forms in turn; a failed exchange does not
    # consume the code.
    base = os.environ.get("PUBLIC_APP_BASE_URL", "http://localhost:3000").strip().rstrip("/")
    candidates: list[str | None] = [
        redirect_uri, None, "",
        f"{base}/dashboard", f"{base}/dashboard/", f"{base}/", base,
        "https://www.facebook.com/connect/login_success.html",
    ]
    attempts: list[str | None] = []
    for candidate in candidates:
        if candidate not in attempts:
            attempts.append(candidate)
    response = None
    tried: list[str] = []
    for attempt in attempts:
        params = {"client_id": app_id, "client_secret": app_secret, "code": code, "locale": "en_US"}
        if attempt is not None:
            params["redirect_uri"] = attempt
        response = httpx.get(
            f"{GRAPH_BASE}/oauth/access_token",
            params=params,
            timeout=_TIMEOUT,
        )
        # Never include a 200 body: it holds the access token.
        body = response.text[:160] if response.status_code != 200 else "ok"
        tried.append(f"redirect_uri={attempt!r} -> HTTP {response.status_code} {body}")
        logger.warning("code exchange %s", tried[-1])
        # 36008: redirect_uri mismatch; 191: URL's domain not in the app's domains.
        if response.status_code == 200 or not any(c in response.text for c in ('"code":191', "36008")):
            break
    if response.status_code != 200:
        raise MessengerAPIError(f"Authorization code exchange failed: {' | '.join(tried)}")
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
    if not user_token:
        raise MessengerAPIError("Meta did not return a long-lived access token.")
    return user_token


def list_managed_pages(user_token: str) -> list[dict]:
    """Pages the user granted to this app, each with id, name and a Page access token."""
    response = httpx.get(
        f"{GRAPH_BASE}/me/accounts",
        params={"fields": "id,name,access_token", "limit": 100, "access_token": user_token},
        timeout=_TIMEOUT,
    )
    if response.status_code != 200:
        raise MessengerAPIError(f"Could not load Facebook Pages: {response.text}")
    return [item for item in response.json().get("data", []) if item.get("id") and item.get("access_token")]


def fetch_page_name(page_id: str, page_access_token: str) -> str | None:
    try:
        response = httpx.get(f"{GRAPH_BASE}/{page_id}", params={"fields": "name", "access_token": page_access_token}, timeout=_TIMEOUT)
    except httpx.HTTPError:
        return None
    if response.status_code != 200:
        return None
    return response.json().get("name")


def fetch_user_name(psid: str, page_access_token: str) -> str | None:
    """The sender's profile name (best effort; None when Meta won't say)."""
    try:
        response = httpx.get(f"{GRAPH_BASE}/{psid}", params={"fields": "name", "access_token": page_access_token}, timeout=5.0)
    except httpx.HTTPError:
        return None
    return response.json().get("name") if response.status_code == 200 else None


def subscribe_page(page_id: str, page_access_token: str, include_feed: bool = False) -> None:
    """`feed` (post comments) is only subscribed when comment automation is enabled: asking for a field the app
    has no permission for could make the whole subscription, and so DM automation, fail."""
    fields = "messages,messaging_postbacks,feed" if include_feed else "messages,messaging_postbacks"
    response = httpx.post(
        f"{GRAPH_BASE}/{page_id}/subscribed_apps",
        params={"subscribed_fields": fields, "access_token": page_access_token}, timeout=_TIMEOUT,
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


def send_messenger_typing(*, page_access_token: str, recipient_id: str) -> None:
    """Show "typing…" to the customer until the reply arrives (Meta clears it after ~20s). Best effort."""
    httpx.post(
        f"{GRAPH_BASE}/me/messages", params={"access_token": page_access_token},
        json={"recipient": {"id": recipient_id}, "sender_action": "typing_on"}, timeout=5.0,
    )


def reply_to_page_comment(*, page_access_token: str, comment_id: str, text: str) -> None:
    """Post a public reply under a comment on the Page's own post."""
    response = httpx.post(
        f"{GRAPH_BASE}/{comment_id}/comments",
        params={"access_token": page_access_token, "message": text[:7000]}, timeout=_TIMEOUT,
    )
    if response.status_code >= 300:
        raise MessengerAPIError(f"Failed to reply to comment ({response.status_code}): {response.text}")


def send_page_private_reply(*, page_access_token: str, comment_id: str, text: str) -> None:
    """Message the commenter privately from a comment (Meta "private reply": once per comment, within 7 days)."""
    response = httpx.post(
        f"{GRAPH_BASE}/me/messages", params={"access_token": page_access_token},
        json={"recipient": {"comment_id": comment_id}, "message": {"text": text[:2000]}}, timeout=_TIMEOUT,
    )
    if response.status_code >= 300:
        raise MessengerAPIError(f"Failed to send private reply ({response.status_code}): {response.text}")


def fetch_page_posts(page_id: str, page_access_token: str, limit: int = 30) -> list[dict]:
    """The Page's latest published posts for the rule picker."""
    response = httpx.get(
        f"{GRAPH_BASE}/{page_id}/published_posts",
        params={
            "fields": "id,message,full_picture,permalink_url,created_time,status_type",
            "limit": limit, "access_token": page_access_token,
        },
        timeout=_TIMEOUT,
    )
    if response.status_code != 200:
        raise MessengerAPIError(f"Could not load Facebook posts ({response.status_code}): {response.text}")
    return list(response.json().get("data") or [])
