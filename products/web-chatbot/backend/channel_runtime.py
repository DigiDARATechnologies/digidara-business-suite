"""Shared plumbing for the Meta webhook channels (WhatsApp, Messenger, Instagram).

A webhook handler does its fast, deterministic work inside the request
(signature check, tenant routing, idempotency, storing the inbound message,
opt-out compliance) and returns a ReplyJob. The AI reply is produced AFTER the
200 response, in a background task:

* **Debounce**: each inbound message re-arms its conversation's job. After
  REPLY_DEBOUNCE_SECONDS (default 3) only the newest job answers, once, using
  every visitor message that has no reply yet. A burst of "hi" / "I want Goa" /
  "2 adults" therefore gets one answer.
* **No silent failures**: any error is logged with the conversation id.
* In-process state: fine for the single-worker deployment (see rate_limit.py
  for the same caveat); with several workers, debouncing degrades to one reply
  per message, never to a lost message.
"""
from __future__ import annotations

import asyncio
import logging
import os
import threading
import uuid
from dataclasses import dataclass, field
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ai_engine import generate_agent_reply
from database import SessionLocal
from models import Agent, Conversation, Message
from prompt_builder import VisitorProfile

logger = logging.getLogger("digidara.channels")

DEBOUNCE_SECONDS = float(os.environ.get("REPLY_DEBOUNCE_SECONDS", 3))


@dataclass
class ReplyJob:
    channel: str
    conversation_id: str
    tenant_id: str
    agent_id: str
    visitor_id: str
    connection_id: str
    profile: VisitorProfile = field(default_factory=VisitorProfile)
    token: str = field(default_factory=lambda: uuid.uuid4().hex)


Sender = Callable[[Session, ReplyJob, str], None]
ProfileFetcher = Callable[[Session, ReplyJob], str | None]

_SENDERS: dict[str, Sender] = {}
_PROFILE_FETCHERS: dict[str, ProfileFetcher] = {}
_latest: dict[str, str] = {}  # conversation_id -> token of the newest job
_profile_names: dict[tuple[str, str], str | None] = {}  # (channel, visitor) -> name (None = tried, unavailable)
_lock = threading.Lock()


def register_channel(channel: str, sender: Sender, profile_fetcher: ProfileFetcher | None = None) -> None:
    _SENDERS[channel] = sender
    if profile_fetcher:
        _PROFILE_FETCHERS[channel] = profile_fetcher


def arm_job(job: ReplyJob) -> ReplyJob:
    """Mark `job` as the newest for its conversation (older pending jobs stand down)."""
    with _lock:
        _latest[job.conversation_id] = job.token
    return job


def non_text_marker(kind: str) -> str:
    """What gets stored (and shown to the model) for an attachment we can't read."""
    label = {
        "image": "an image", "audio": "a voice message", "voice": "a voice message", "video": "a video",
        "document": "a document", "file": "a file", "sticker": "a sticker", "location": "a location",
        "contacts": "a contact card", "reaction": "a reaction",
    }.get(kind, f"a {kind} message" if kind else "an attachment")
    return f"[The visitor sent {label}, which you cannot read.]"


def pending_visitor_text(db: Session, conversation_id: str) -> str:
    """Every visitor message that has not been answered yet, oldest first."""
    last_agent_at = db.scalar(
        select(Message.created_at)
        .where(Message.conversation_id == conversation_id, Message.sender == "agent")
        .order_by(Message.created_at.desc())
        .limit(1)
    )
    query = select(Message).where(Message.conversation_id == conversation_id, Message.sender == "visitor")
    if last_agent_at is not None:
        query = query.where(Message.created_at > last_agent_at)
    return "\n".join(m.text for m in db.scalars(query.order_by(Message.created_at.asc())))


def answer_job(job: ReplyJob, db: Session | None = None) -> str | None:
    """Answer one conversation now. Returns the text sent (None if nothing was)."""
    with _lock:
        if _latest.get(job.conversation_id) != job.token:
            return None  # a newer message arrived; its job will answer for both
    owns_session = db is None
    session = db or SessionLocal()
    try:
        agent = session.get(Agent, job.agent_id)
        conversation = session.get(Conversation, job.conversation_id)
        if agent is None or conversation is None or conversation.tenant_id != job.tenant_id:
            logger.error("Reply job for missing agent/conversation (conversation=%s)", job.conversation_id)
            return None
        text = pending_visitor_text(session, conversation.id)
        if not text.strip():
            return None
        profile = _with_profile_name(session, job)
        try:
            reply = generate_agent_reply(session, agent, conversation, text, job.channel, profile, user_message_saved=True)
        except Exception:
            logger.exception("AI reply failed channel=%s conversation=%s", job.channel, job.conversation_id)
            session.rollback()
            return None
        if not reply.text:
            logger.info("No reply sent channel=%s conversation=%s reason=%s", job.channel, job.conversation_id, reply.skipped_reason)
            return None
        try:
            _SENDERS[job.channel](session, job, reply.text)
        except Exception:
            logger.exception("Sending reply failed channel=%s conversation=%s", job.channel, job.conversation_id)
            return None
        return reply.text
    finally:
        with _lock:
            if _latest.get(job.conversation_id) == job.token:
                _latest.pop(job.conversation_id, None)
        if owns_session:
            session.close()


def _with_profile_name(db: Session, job: ReplyJob) -> VisitorProfile:
    if job.profile.name or job.channel not in _PROFILE_FETCHERS:
        return job.profile
    key = (job.channel, job.visitor_id)
    if key not in _profile_names:
        try:
            _profile_names[key] = _PROFILE_FETCHERS[job.channel](db, job)
        except Exception:  # noqa: BLE001 -- the name is a nicety, never required
            logger.info("Profile name lookup failed channel=%s", job.channel, exc_info=True)
            _profile_names[key] = None
    name = _profile_names[key]
    return VisitorProfile(name=name, phone=job.profile.phone, email=job.profile.email) if name else job.profile


async def run_reply_jobs(jobs: list[ReplyJob]) -> None:
    """Background task body: wait out the debounce window, then answer."""
    for job in jobs:
        if DEBOUNCE_SECONDS > 0:
            await asyncio.sleep(DEBOUNCE_SECONDS)
        try:
            await run_in_threadpool(answer_job, job)
        except Exception:
            logger.exception("Reply job crashed channel=%s conversation=%s", job.channel, job.conversation_id)


def answer_jobs_now(jobs: list[ReplyJob], db: Session) -> list[str | None]:
    """Synchronous, no debounce: used by tests and the eval harness."""
    return [answer_job(job, db) for job in jobs]
