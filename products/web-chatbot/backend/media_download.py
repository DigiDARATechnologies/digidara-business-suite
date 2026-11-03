"""Fetching a customer's photo from WhatsApp or Instagram so the AI can look at it.

Photos are small by nature, so the limits are strict: images only, at most MAX_IMAGE_BYTES, https only,
and Instagram links must point at Meta's own CDN hosts.
"""
from __future__ import annotations

from urllib.parse import urlparse

import httpx

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_MIME = frozenset({"image/jpeg", "image/png", "image/webp", "image/gif"})
_TIMEOUT = 15.0
# Instagram sends a temporary link to the photo on Meta's CDN; refuse anything else.
_INSTAGRAM_HOST_SUFFIXES = (".fbcdn.net", ".cdninstagram.com", ".fbsbx.com")


class MediaError(Exception):
    """The photo could not be fetched or is not something we will read."""


def _read_image(url: str, headers: dict[str, str] | None = None) -> tuple[bytes, str]:
    with httpx.stream("GET", url, headers=headers or {}, timeout=_TIMEOUT, follow_redirects=False) as response:
        if response.status_code >= 300:
            raise MediaError(f"Photo download failed ({response.status_code})")
        mime = response.headers.get("content-type", "").split(";")[0].strip().lower()
        if mime not in ALLOWED_MIME:
            raise MediaError(f"Not a supported image type: {mime or 'unknown'}")
        data = bytearray()
        for chunk in response.iter_bytes():
            data.extend(chunk)
            if len(data) > MAX_IMAGE_BYTES:
                raise MediaError("Photo is too large")
    if not data:
        raise MediaError("Photo is empty")
    return bytes(data), mime


def download_whatsapp_image(graph_base: str, media_id: str, access_token: str) -> tuple[bytes, str]:
    """WhatsApp gives a media id; its short-lived download link needs the account's access token."""
    headers = {"Authorization": f"Bearer {access_token}"}
    info = httpx.get(f"{graph_base}/{media_id}", headers=headers, timeout=_TIMEOUT)
    if info.status_code >= 300:
        raise MediaError(f"Could not look up the photo ({info.status_code})")
    url = str(info.json().get("url", ""))
    if urlparse(url).scheme != "https":
        raise MediaError("Photo link is not https")
    return _read_image(url, headers)


def download_instagram_image(url: str) -> tuple[bytes, str]:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host.endswith(_INSTAGRAM_HOST_SUFFIXES):
        raise MediaError("Photo link is not on Meta's CDN")
    return _read_image(url)
