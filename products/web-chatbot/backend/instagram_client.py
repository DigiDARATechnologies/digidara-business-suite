"""Thin wrapper around Meta's "Instagram API with Instagram Login" flow.

Unlike Messenger/WhatsApp, this does NOT go through a Facebook Page — the
Instagram Professional (Business/Creator) account logs in directly at
instagram.com and grants permission straight to this app. Token exchange and
all messaging calls go to graph.instagram.com, not graph.facebook.com.
"""
import os

import httpx

GRAPH_API_VERSION = os.environ.get("META_GRAPH_API_VERSION", "v21.0")
IG_GRAPH_BASE = f"https://graph.instagram.com/{GRAPH_API_VERSION}"
_TIMEOUT = 15.0


class InstagramAPIError(RuntimeError):
    pass


def _app_credentials() -> tuple[str, str]:
    app_id = os.environ.get("INSTAGRAM_APP_ID")
    app_secret = os.environ.get("INSTAGRAM_APP_SECRET")
    if not app_id or not app_secret:
        raise InstagramAPIError("INSTAGRAM_APP_ID and INSTAGRAM_APP_SECRET must be configured.")
    return app_id, app_secret


def exchange_code_for_ig_token(code: str, redirect_uri: str) -> tuple[str, str, str | None]:
    """Exchange an OAuth `code` from Instagram's direct login for a
    long-lived access token. `redirect_uri` must exactly match the one used
    to obtain `code`. Returns (access_token, ig_account_id, ig_username).

    Note: the token-exchange response's `user_id` is NOT the ID used by
    webhooks or the messaging endpoint — it's a different ID namespace
    (Meta's own naming is confusingly inverted here). The correct ID is the
    `user_id` field from a follow-up call to /me, which is what we look up
    in `fetch_ig_account` below.
    """
    app_id, app_secret = _app_credentials()
    response = httpx.post(
        "https://api.instagram.com/oauth/access_token",
        data={
            "client_id": app_id, "client_secret": app_secret, "grant_type": "authorization_code",
            "redirect_uri": redirect_uri, "code": code,
        },
        timeout=_TIMEOUT,
    )
    if response.status_code != 200:
        raise InstagramAPIError(f"Authorization code exchange failed: {response.text}")
    short_token = response.json().get("access_token")
    if not short_token:
        raise InstagramAPIError("Instagram did not return an access token.")

    response = httpx.get(
        "https://graph.instagram.com/access_token",
        params={"grant_type": "ig_exchange_token", "client_secret": app_secret, "access_token": short_token},
        timeout=_TIMEOUT,
    )
    if response.status_code != 200:
        raise InstagramAPIError(f"Long-lived token exchange failed: {response.text}")
    long_token = response.json().get("access_token")
    if not long_token:
        raise InstagramAPIError("Instagram did not return a long-lived access token.")

    ig_account_id, ig_username = fetch_ig_account(long_token)
    if not ig_account_id:
        raise InstagramAPIError("Could not resolve the Instagram account's messaging ID.")
    return long_token, ig_account_id, ig_username


def fetch_ig_account(access_token: str) -> tuple[str | None, str | None]:
    """Return (ig_account_id, username) for the token's account, using the
    ID that webhooks and the messaging endpoint actually key on.
    """
    try:
        response = httpx.get(
            f"{IG_GRAPH_BASE}/me", params={"fields": "user_id,username", "access_token": access_token}, timeout=_TIMEOUT,
        )
    except httpx.HTTPError:
        return None, None
    if response.status_code != 200:
        return None, None
    body = response.json()
    ig_account_id = body.get("user_id")
    return (str(ig_account_id) if ig_account_id else None), body.get("username")


def fetch_ig_username(ig_account_id: str, access_token: str) -> str | None:
    _, username = fetch_ig_account(access_token)
    return username


def fetch_ig_user_name(igsid: str, access_token: str) -> str | None:
    """The sender's profile name or username (best effort; None when unavailable)."""
    try:
        response = httpx.get(f"{IG_GRAPH_BASE}/{igsid}", params={"fields": "name,username", "access_token": access_token}, timeout=5.0)
    except httpx.HTTPError:
        return None
    if response.status_code != 200:
        return None
    body = response.json()
    return body.get("name") or body.get("username")


def subscribe_ig_account(ig_account_id: str, access_token: str, include_comments: bool = False) -> None:
    """Comments are only subscribed when comment automation is enabled; asking for a field the app has no
    permission for could make the whole subscription (and so DM automation) fail."""
    response = httpx.post(
        f"{IG_GRAPH_BASE}/{ig_account_id}/subscribed_apps",
        params={"subscribed_fields": "messages,comments" if include_comments else "messages", "access_token": access_token}, timeout=_TIMEOUT,
    )
    if response.status_code >= 300:
        raise InstagramAPIError(f"Could not subscribe the Instagram account to webhooks: {response.text}")


def send_instagram_text(*, access_token: str, ig_account_id: str, recipient_id: str, text: str) -> None:
    response = httpx.post(
        f"{IG_GRAPH_BASE}/{ig_account_id}/messages",
        params={"access_token": access_token},
        json={"recipient": {"id": recipient_id}, "message": {"text": text[:2000]}},
        timeout=_TIMEOUT,
    )
    if response.status_code >= 300:
        raise InstagramAPIError(f"Failed to send Instagram message ({response.status_code}): {response.text}")


def send_instagram_typing(*, access_token: str, ig_account_id: str, recipient_id: str) -> None:
    """Show "typing…" to the customer until the reply arrives. Best effort."""
    httpx.post(
        f"{IG_GRAPH_BASE}/{ig_account_id}/messages", params={"access_token": access_token},
        json={"recipient": {"id": recipient_id}, "sender_action": "typing_on"}, timeout=5.0,
    )


def reply_to_comment(*, access_token: str, comment_id: str, text: str) -> None:
    """Post a public reply under a comment on the account's own reel/post."""
    response = httpx.post(
        f"{IG_GRAPH_BASE}/{comment_id}/replies",
        params={"access_token": access_token, "message": text[:2200]}, timeout=_TIMEOUT,
    )
    if response.status_code >= 300:
        raise InstagramAPIError(f"Failed to reply to comment ({response.status_code}): {response.text}")


def send_private_reply(
    *, access_token: str, ig_account_id: str, comment_id: str, text: str, button_label: str | None = None, payload: str = "",
) -> None:
    """DM the commenter from a comment (Meta "private reply": once per comment, within 7 days).
    With `button_label` a quick-reply button is attached; if Meta refuses it the text is sent alone,
    and the gate still works because any reply from the commenter counts as a tap."""
    message: dict = {"text": text[:1000]}
    if button_label:
        message["quick_replies"] = [{"content_type": "text", "title": button_label[:20], "payload": payload[:1000]}]
    url = f"{IG_GRAPH_BASE}/{ig_account_id}/messages"
    body = {"recipient": {"comment_id": comment_id}, "message": message}
    response = httpx.post(url, params={"access_token": access_token}, json=body, timeout=_TIMEOUT)
    if response.status_code >= 300 and button_label:
        body["message"] = {"text": text[:1000]}
        response = httpx.post(url, params={"access_token": access_token}, json=body, timeout=_TIMEOUT)
    if response.status_code >= 300:
        raise InstagramAPIError(f"Failed to send private reply ({response.status_code}): {response.text}")


def send_instagram_text_with_button(
    *, access_token: str, ig_account_id: str, recipient_id: str, text: str, button_label: str, payload: str,
) -> None:
    """A normal DM with one quick-reply button; falls back to plain text if Meta refuses the button."""
    url = f"{IG_GRAPH_BASE}/{ig_account_id}/messages"
    message = {"text": text[:1000], "quick_replies": [{"content_type": "text", "title": button_label[:20], "payload": payload[:1000]}]}
    response = httpx.post(url, params={"access_token": access_token}, json={"recipient": {"id": recipient_id}, "message": message}, timeout=_TIMEOUT)
    if response.status_code >= 300:
        send_instagram_text(access_token=access_token, ig_account_id=ig_account_id, recipient_id=recipient_id, text=text)


def fetch_follow_status(igsid: str, access_token: str) -> bool | None:
    """True/False whether this user follows the business account; None when Meta did not say."""
    try:
        response = httpx.get(f"{IG_GRAPH_BASE}/{igsid}", params={"fields": "is_user_follow_business", "access_token": access_token}, timeout=8.0)
    except httpx.HTTPError:
        return None
    if response.status_code != 200:
        return None
    value = response.json().get("is_user_follow_business")
    return value if isinstance(value, bool) else None


def fetch_recent_media(ig_account_id: str, access_token: str, limit: int = 30) -> list[dict]:
    """The account's latest reels/posts for the rule picker (id, caption, thumbnail, permalink, type)."""
    response = httpx.get(
        f"{IG_GRAPH_BASE}/{ig_account_id}/media",
        params={
            "fields": "id,caption,media_type,media_product_type,thumbnail_url,media_url,permalink,timestamp",
            "limit": limit, "access_token": access_token,
        },
        timeout=_TIMEOUT,
    )
    if response.status_code != 200:
        raise InstagramAPIError(f"Could not load Instagram media ({response.status_code}): {response.text}")
    return list(response.json().get("data") or [])
