"""Instagram comment automation: a comment on a reel/post -> public reply + private DM,
optionally gated behind "follow us first".

Flow (all sends happen in a background task, never inside the webhook request):
  1. `queue_comment` (webhook thread): dedupe the comment, find the matching rule, store an event.
  2. `process_comment_event` (background): public reply, then the private DM. With the follow-gate on, the
     DM asks the person to follow and tap a button; the event waits in status `waiting_follow`.
  3. `find_waiting_event` + `process_follow_check` (background): the next DM from that person (button tap
     or any text) triggers a follow check. Following -> the rule's details are sent; otherwise a gentle
     reminder, up to MAX_FOLLOW_CHECKS times.
The details text is fixed, written by the owner for that reel, so the AI never has to guess what a video
contains. It is also stored in the conversation, so later AI replies in the DM know what was promised.
"""
import logging
import os
import random
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai_engine import get_or_create_conversation
from crm_outbox_service import enqueue_lead
from crypto_utils import decrypt_token
from database import SessionLocal
from instagram_client import (
    InstagramAPIError, fetch_follow_status, reply_to_comment, send_instagram_text, send_instagram_text_with_button,
    send_private_reply,
)
from messenger_client import reply_to_page_comment, send_page_private_reply
from models import (
    Agent, InstagramCommentEvent, InstagramCommentRule, InstagramConnection, Lead, Message, MessengerConnection, Tenant, User,
)
from webhook_idempotency import claim_webhook_event

logger = logging.getLogger("digidara.comment_automation")

MAX_FOLLOW_CHECKS = 3
GATE_PAYLOAD_PREFIX = "cmtgate:"
# The gate is only answerable inside Meta's 7-day private-reply window.
GATE_WINDOW = timedelta(days=7)
# Same person + same rule: ignore repeat comments for this long (stops comment spam from re-triggering DMs).
REPEAT_WINDOW = timedelta(hours=24)

DEFAULT_PUBLIC_REPLY = "Thanks! Check your DM 📩"
DEFAULT_FOLLOW_PROMPT = "Hi! Please follow our account first, then tap the button below and I'll send you the details 🙌"
DEFAULT_NOT_FOLLOWING = "I can't see the follow yet 🙂 Please follow our account, then tap the button again."


def globally_enabled() -> bool:
    """Master switch. Off until Meta approves instagram_business_manage_comments for the app."""
    return os.environ.get("COMMENT_AUTOMATION_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}


def _allowed_emails() -> set[str]:
    raw = os.environ.get("COMMENT_AUTOMATION_ALLOWED_EMAILS", "")
    return {e.strip().lower() for e in raw.split(",") if e.strip()}


def is_enabled_for_email(email: str | None) -> bool:
    """On for everyone when the master switch is on; otherwise only for the listed tester accounts
    (their Instagram must also have a role on the Meta app, since the permission is not approved yet)."""
    return globally_enabled() or (bool(email) and email.strip().lower() in _allowed_emails())


def is_enabled_for_tenant(db: Session, tenant_id: str) -> bool:
    if globally_enabled():
        return True
    allowed = _allowed_emails()
    if not allowed:
        return False
    emails = db.scalars(select(User.email).where(User.tenant_id == tenant_id))
    return any(e.strip().lower() in allowed for e in emails)


def daily_cap() -> int:
    try:
        return max(1, int(os.environ.get("COMMENT_AUTOMATION_DAILY_CAP", "300")))
    except ValueError:
        return 300


def _matches(rule: InstagramCommentRule, text: str) -> bool:
    keywords = [str(k).strip().lower() for k in (rule.keywords or []) if str(k).strip()]
    if not keywords:
        return True
    lowered = text.lower()
    return any(k in lowered for k in keywords)


def find_rule(db: Session, agent_id: str, media_id: str | None, text: str) -> InstagramCommentRule | None:
    """A rule for this exact reel wins over an "all reels" rule; within each, the oldest matching rule wins."""
    rules = list(db.scalars(
        select(InstagramCommentRule)
        .where(InstagramCommentRule.agent_id == agent_id, InstagramCommentRule.enabled.is_(True))
        .order_by(InstagramCommentRule.created_at)
    ))
    for rule in rules:
        if rule.media_id and rule.media_id == media_id and _matches(rule, text):
            return rule
    for rule in rules:
        if not rule.media_id and _matches(rule, text):
            return rule
    return None


def queue_comment(db: Session, ig_account_id: str, value: dict) -> str | None:
    """Turn one `comments` webhook change into a stored event. Returns the event id to process, or None."""
    comment_id = str(value.get("id") or "")
    text = str(value.get("text") or "").strip()
    commenter = value.get("from") or {}
    commenter_id = str(commenter.get("id") or "")
    media_id = str((value.get("media") or {}).get("id") or "") or None
    if not comment_id or not commenter_id or not text:
        return None
    # Our own replies (and anything the account itself writes) come back as comment events.
    if commenter_id == ig_account_id or value.get("parent_id"):
        return None
    connection = db.scalar(select(InstagramConnection).where(InstagramConnection.ig_account_id == ig_account_id))
    if connection is None:
        return None
    return _queue(
        db, connection.tenant_id, connection.agent_id, "instagram_comment", comment_id, text, commenter_id,
        str(commenter.get("username") or "") or None, media_id,
    )


def queue_facebook_comment(db: Session, page_id: str, value: dict) -> str | None:
    """Turn one Page `feed` webhook change into a stored event. Only new top-level comments count."""
    if value.get("item") != "comment" or value.get("verb") != "add":
        return None
    comment_id = str(value.get("comment_id") or "")
    text = str(value.get("message") or "").strip()
    commenter = value.get("from") or {}
    commenter_id = str(commenter.get("id") or "")
    post_id = str(value.get("post_id") or "") or None
    parent_id = str(value.get("parent_id") or "")
    if not comment_id or not commenter_id or not text:
        return None
    # The Page's own replies come back as events; replies to a comment have a parent other than the post.
    if commenter_id == page_id or (parent_id and parent_id != (post_id or "")):
        return None
    connection = db.scalar(select(MessengerConnection).where(MessengerConnection.page_id == page_id))
    if connection is None:
        return None
    return _queue(
        db, connection.tenant_id, connection.agent_id, "facebook_comment", comment_id, text, commenter_id,
        str(commenter.get("name") or "") or None, post_id,
    )


def _queue(
    db: Session, tenant_id: str, agent_id: str, provider: str, comment_id: str, text: str, commenter_id: str,
    username: str | None, media_id: str | None,
) -> str | None:
    if not is_enabled_for_tenant(db, tenant_id):
        return None
    rule = find_rule(db, agent_id, media_id, text)
    if rule is None:
        return None
    since = datetime.utcnow() - REPEAT_WINDOW
    repeat = db.scalar(select(InstagramCommentEvent.id).where(
        InstagramCommentEvent.rule_id == rule.id, InstagramCommentEvent.commenter_id == commenter_id,
        InstagramCommentEvent.created_at >= since,
    ))
    if repeat:
        return None
    if not claim_webhook_event(db, provider, comment_id):
        return None
    event = InstagramCommentEvent(
        tenant_id=tenant_id, agent_id=agent_id, rule_id=rule.id, comment_id=comment_id,
        media_id=media_id, commenter_id=commenter_id, commenter_username=username,
        comment_text=text[:2000], status="queued",
    )
    db.add(event)
    db.commit()
    return event.id


def find_waiting_event(db: Session, tenant_id: str, agent_id: str, sender_id: str, payload: str = "") -> str | None:
    """The gated comment this DM answers: by button payload when present, else the sender's latest waiting one."""
    since = datetime.utcnow() - GATE_WINDOW
    if payload.startswith(GATE_PAYLOAD_PREFIX):
        event = db.get(InstagramCommentEvent, payload[len(GATE_PAYLOAD_PREFIX):])
        if event and event.tenant_id == tenant_id and event.status == "waiting_follow":
            return event.id
    return db.scalar(
        select(InstagramCommentEvent.id).where(
            InstagramCommentEvent.tenant_id == tenant_id, InstagramCommentEvent.agent_id == agent_id,
            InstagramCommentEvent.commenter_id == sender_id, InstagramCommentEvent.status == "waiting_follow",
            InstagramCommentEvent.created_at >= since,
        ).order_by(InstagramCommentEvent.created_at.desc()).limit(1)
    )


def _remember(db: Session, event: InstagramCommentEvent, agent: Agent, sender: str, text: str) -> None:
    """Keep the exchange in the Conversations page and in the history the AI sees on later DMs."""
    conversation = get_or_create_conversation(db, event.tenant_id, agent, event.commenter_id, agent.channel)
    db.add(Message(conversation_id=conversation.id, tenant_id=event.tenant_id, sender=sender, text=text))
    db.flush()
    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
    if lead is None:
        lead = Lead(tenant_id=event.tenant_id, conversation_id=conversation.id, channel=agent.channel, stage="New")
        db.add(lead)
    db.commit()
    tenant = db.get(Tenant, event.tenant_id)
    if tenant is not None:
        try:
            enqueue_lead(db, tenant, lead)
        except Exception:  # noqa: BLE001 -- the lead is stored; only the CRM push failed
            db.rollback()
            logger.exception("CRM outbox enqueue failed for lead %s", lead.id)


def _finish(db: Session, event: InstagramCommentEvent, status: str, error: str | None = None) -> None:
    event.status = status
    event.error = (error or "")[:500] or None
    db.commit()


def _load(db: Session, event_id: str):
    event = db.get(InstagramCommentEvent, event_id)
    if event is None:
        return None
    rule = db.get(InstagramCommentRule, event.rule_id)
    connection = db.scalar(select(InstagramConnection).where(InstagramConnection.agent_id == event.agent_id)) \
        or db.scalar(select(MessengerConnection).where(MessengerConnection.agent_id == event.agent_id))
    agent = db.get(Agent, event.agent_id)
    if rule is None or connection is None or agent is None or connection.tenant_id != event.tenant_id:
        return None
    return event, rule, connection, agent


def process_comment_event(event_id: str, db: Session | None = None) -> None:
    session = db or SessionLocal()
    try:
        loaded = _load(session, event_id)
        if loaded is None:
            return
        event, rule, connection, agent = loaded
        if event.status != "queued":
            return
        since = datetime.utcnow() - timedelta(hours=24)
        sent_today = session.scalar(select(func.count()).select_from(InstagramCommentEvent).where(
            InstagramCommentEvent.agent_id == event.agent_id, InstagramCommentEvent.created_at >= since,
            InstagramCommentEvent.status != "failed",
        )) or 0
        if sent_today > daily_cap():
            _finish(session, event, "failed", "Daily comment-reply limit reached.")
            return
        facebook = isinstance(connection, MessengerConnection)
        token = decrypt_token(connection.page_access_token if facebook else connection.access_token)

        replies = [r for r in (rule.public_replies or []) if str(r).strip()] or [DEFAULT_PUBLIC_REPLY]
        try:
            if facebook:
                reply_to_page_comment(page_access_token=token, comment_id=event.comment_id, text=random.choice(replies))
            else:
                reply_to_comment(access_token=token, comment_id=event.comment_id, text=random.choice(replies))
        except Exception as exc:  # noqa: BLE001 -- the DM matters more than the public reply
            logger.warning("Public comment reply failed for event %s: %s", event.id, exc)

        # Facebook cannot tell us whether someone follows a Page, so the follow gate is Instagram-only.
        gated = rule.require_follow and not facebook
        text = (rule.follow_prompt or DEFAULT_FOLLOW_PROMPT) if gated else rule.dm_text
        if not text.strip():
            _finish(session, event, "failed", "This rule has no DM text.")
            return
        try:
            if facebook:
                send_page_private_reply(page_access_token=token, comment_id=event.comment_id, text=text)
            else:
                send_private_reply(
                    access_token=token, ig_account_id=connection.ig_account_id, comment_id=event.comment_id, text=text,
                    button_label=(rule.button_label or "I'm following") if gated else None,
                    payload=f"{GATE_PAYLOAD_PREFIX}{event.id}",
                )
        except Exception as exc:  # noqa: BLE001
            logger.error("Private reply failed for event %s: %s", event.id, exc)
            _finish(session, event, "failed", str(exc))
            return
        _remember(session, event, agent, "visitor", f"💬 Commented on your {'Facebook' if facebook else 'Instagram'} post: {event.comment_text}")
        _remember(session, event, agent, "agent", text)
        _finish(session, event, "waiting_follow" if gated else "completed")
    except Exception:  # noqa: BLE001
        logger.exception("Comment automation failed for event %s", event_id)
    finally:
        if db is None:
            session.close()


def process_follow_check(event_id: str, sender_id: str, tapped_text: str = "", db: Session | None = None) -> None:
    session = db or SessionLocal()
    try:
        loaded = _load(session, event_id)
        if loaded is None:
            return
        event, rule, connection, agent = loaded
        if event.status != "waiting_follow":
            return
        token = decrypt_token(connection.access_token)
        if tapped_text:
            _remember(session, event, agent, "visitor", tapped_text)
        event.follow_checks += 1
        following = fetch_follow_status(sender_id, token)
        if following is None:
            logger.warning("Could not read follow status for event %s; treating as not following", event.id)

        if following:
            text = rule.dm_text.strip()
            send_instagram_text(access_token=token, ig_account_id=connection.ig_account_id, recipient_id=sender_id, text=text)
            _remember(session, event, agent, "agent", text)
            _finish(session, event, "unlocked")
            return

        if event.follow_checks >= MAX_FOLLOW_CHECKS:
            _finish(session, event, "gave_up")  # later messages go to the normal AI reply
            return
        text = rule.not_following_text or DEFAULT_NOT_FOLLOWING
        send_instagram_text_with_button(
            access_token=token, ig_account_id=connection.ig_account_id, recipient_id=sender_id, text=text,
            button_label=rule.button_label or "I'm following", payload=f"{GATE_PAYLOAD_PREFIX}{event.id}",
        )
        _remember(session, event, agent, "agent", text)
        session.commit()
    except Exception:  # noqa: BLE001
        logger.exception("Follow check failed for event %s", event_id)
    finally:
        if db is None:
            session.close()


def run_actions(actions: list[tuple]) -> None:
    """Background entry point: ("comment", event_id) or ("gate", event_id, sender_id, text)."""
    for action in actions:
        if action[0] == "comment":
            process_comment_event(action[1])
        elif action[0] == "gate":
            process_follow_check(action[1], action[2], action[3])
