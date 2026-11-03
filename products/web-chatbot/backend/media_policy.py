"""What the bot does with attachments on WhatsApp and Instagram, for one tenant only.

For the tenant owned by MEDIA_RULE_EMAIL (digidaratechnologies@gmail.com):

* a photo (including a picture of a poster or template) or a sticker is read by the AI and answered;
* a contact card is turned into text (name, phone, email) and an emoji reaction (a thumbs-up on the bot's
  message) into "the visitor reacted with 👍", and both are answered by the AI;
* anything else the bot cannot read (reels, shared posts, videos, voice messages, files, locations) is NOT
  sent to the AI. The customer gets a short fixed message that says what the bot can't open and what to
  do instead, a different one for each kind.

Every other tenant, and Messenger, keep the old behaviour. Leave MEDIA_RULE_EMAIL empty to switch this off.
"""
from __future__ import annotations

import os
import re
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import Message, User, utcnow

IMAGE_KINDS = frozenset({"image", "photo", "sticker"})
TEXT_KINDS = frozenset({"contacts", "contact", "reaction"})

_TYPE_HINT = "Please type your question, or send a photo, and I'll be happy to help."

# One message per kind of attachment. Kinds from WhatsApp and Instagram are folded into these keys.
REPLIES: dict[str, str] = {
    "reel": f"Thanks for sharing the reel! I can't open reels yet. {_TYPE_HINT}",
    "post": f"Thanks for sharing the post! I can't open shared posts yet. {_TYPE_HINT}",
    "story": f"Thanks for the story mention! I can't open stories yet. {_TYPE_HINT}",
    "video": f"Thanks for the video! I can't watch videos yet. {_TYPE_HINT}",
    "voice": f"Thanks for the voice message! I can't listen to voice messages yet. {_TYPE_HINT}",
    "file": f"Thanks for the file! I can't open files or documents yet. {_TYPE_HINT}",
    "location": f"Thanks for sharing your location! I can't use locations yet. {_TYPE_HINT}",
}
DEFAULT_REPLY = f"Thanks for your message! I can only read text and photos for now. {_TYPE_HINT}"

_ALIASES = {
    "ig_reel": "reel", "reel": "reel",
    "share": "post", "ig_post": "post", "post": "post",
    "story_mention": "story", "story": "story", "ig_story": "story",
    "video": "video", "audio": "voice", "voice": "voice", "ptt": "voice",
    "file": "file", "document": "file",
    "location": "location",
}

# How long the same fixed message is not repeated to the same customer (so five shared reels get one answer).
REPEAT_WINDOW = timedelta(minutes=2)


def rule_applies(db: Session, tenant_id: str) -> bool:
    """True only for the tenant that owns the configured account email."""
    email = os.environ.get("MEDIA_RULE_EMAIL", "digidaratechnologies@gmail.com").strip().lower()
    if not email:
        return False
    return db.scalar(select(User.tenant_id).where(func.lower(User.email) == email)) == tenant_id


def treatment(kind: str) -> str:
    """"image" (read it), "text" (turn it into text for the AI) or "reply" (send the fixed message)."""
    kind = (kind or "").lower()
    if kind in IMAGE_KINDS:
        return "image"
    if kind in TEXT_KINDS:
        return "text"
    return "reply"


def _clip(value: object, limit: int = 120) -> str:
    return " ".join(str(value or "").split())[:limit]


def attachment_text(kind: str, message: dict) -> str | None:
    """The text the AI sees for a contact card or a reaction (WhatsApp message format). None = nothing to answer."""
    kind = (kind or "").lower()
    if kind == "reaction":
        emoji = _clip((message.get("reaction") or {}).get("emoji"), 16)
        return f"[The visitor reacted to your last message with {emoji}.]" if emoji else None  # empty = reaction taken back
    if kind in ("contacts", "contact"):
        cards = []
        for card in (message.get("contacts") or [])[:5]:
            name = _clip((card.get("name") or {}).get("formatted_name") or (card.get("name") or {}).get("first_name"), 80)
            phones = [_clip(p.get("phone") or p.get("wa_id"), 30) for p in (card.get("phones") or [])[:3]]
            emails = [_clip(e.get("email"), 80) for e in (card.get("emails") or [])[:2]]
            company = _clip((card.get("org") or {}).get("company"), 80)
            details = [d for d in (name, ", ".join(x for x in phones if x), ", ".join(x for x in emails if x), company) if d]
            if details:
                cards.append(" / ".join(details))
        if cards:
            return "[The visitor shared a contact card (someone's details they passed to you, not their own): " + "; ".join(cards) + ".]"
        return "[The visitor shared a contact card with no readable details.]"
    return None


_NOUNS = {"reel": "a reel", "post": "a shared post", "story": "a story mention", "video": "a video", "voice": "a voice message", "file": "a file"}
_SAFE_LINK = re.compile(r"https://[^\s\[\]]{1,500}")


def rich_marker(kind: str, detail: dict) -> str | None:
    """The text stored in the chat for an attachment the bot cannot read, with what the Conversations page
    needs to show it: a link to a reel or post, the place for a location, a file's name.

    `detail` is the WhatsApp message or the Instagram attachment. None = use the plain marker."""
    key = _ALIASES.get((kind or "").lower())
    if key == "location":
        place = detail.get("location") or {}
        try:
            lat, lon = float(place.get("latitude")), float(place.get("longitude"))
        except (TypeError, ValueError):
            return None
        return f"[The visitor shared a location: {_clip(place.get('name') or place.get('address') or 'a place', 100)} ({lat:.6f}, {lon:.6f}).]"
    noun = _NOUNS.get(key or "")
    if noun is None:
        return None
    name = _clip((detail.get("document") or {}).get("filename"), 80) if key == "file" else ""
    link = str((detail.get("payload") or {}).get("url") or "")
    return (
        f"[The visitor sent {noun}" + (f" ({name})" if name else "") + ", which you cannot read."
        + (f" Link: {link}" if _SAFE_LINK.fullmatch(link) else "") + "]"
    )


def fixed_reply(kind: str) -> str:
    return REPLIES.get(_ALIASES.get((kind or "").lower(), ""), DEFAULT_REPLY)


def recently_sent(db: Session, conversation_id: str, text: str) -> bool:
    """Did this conversation already get exactly this agent message a moment ago?"""
    return db.scalar(
        select(Message.id).where(
            Message.conversation_id == conversation_id, Message.sender == "agent", Message.text == text,
            Message.created_at > utcnow() - REPEAT_WINDOW,
        ).limit(1)
    ) is not None
