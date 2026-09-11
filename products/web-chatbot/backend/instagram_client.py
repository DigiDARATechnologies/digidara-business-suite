"""Thin wrapper around Meta Graph API calls used by Instagram messaging.

Reuses Messenger's OAuth/Page-token exchange (same Facebook Login flow,
same app) since Instagram professional accounts are always linked through a
Facebook Page — see messenger_client.py for that shared logic.
"""
import os

import httpx

from messenger_client import (  # noqa: F401 - re-exported for router convenience
    GRAPH_BASE, MessengerAPIError, exchange_code_for_page_token, fetch_page_name, subscribe_page,
)

_TIMEOUT = 15.0

# Alias so instagram-specific call sites don't read oddly while still sharing
# the one exception type Messenger and Instagram both raise.
InstagramAPIError = MessengerAPIError


def fetch_instagram_business_account(page_id: str, page_access_token: str) -> tuple[str, str | None] | None:
    """Return (ig_account_id, ig_username) if `page_id` has a linked Instagram
    professional (Business/Creator) account, else None.

    A Facebook Page only exposes `instagram_business_account` when an
    Instagram account has been converted to Professional and linked to that
    Page — a personal (non-professional) account never appears here.
    """
    response = httpx.get(
        f"{GRAPH_BASE}/{page_id}",
        params={"fields": "instagram_business_account{id,username}", "access_token": page_access_token},
        timeout=_TIMEOUT,
    )
    if response.status_code != 200:
        raise InstagramAPIError(f"Could not read the Page's linked Instagram account: {response.text}")
    ig_account = response.json().get("instagram_business_account")
    if not ig_account or not ig_account.get("id"):
        return None
    return ig_account["id"], ig_account.get("username")


def send_instagram_text(*, page_access_token: str, ig_account_id: str, recipient_id: str, text: str) -> None:
    response = httpx.post(
        f"{GRAPH_BASE}/{ig_account_id}/messages",
        params={"access_token": page_access_token},
        json={"recipient": {"id": recipient_id}, "message": {"text": text[:2000]}},
        timeout=_TIMEOUT,
    )
    if response.status_code >= 300:
        raise InstagramAPIError(f"Failed to send Instagram message ({response.status_code}): {response.text}")
