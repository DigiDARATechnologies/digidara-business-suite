import hashlib
import hmac
import logging
import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ai_engine import get_or_create_conversation
from auth import AuthenticatedUser, current_user
from crypto_utils import EncryptionNotConfigured, decrypt_token, encrypt_token
from database import get_db
from crm_outbox_service import enqueue_lead
import comment_automation
import media_policy
from channel_runtime import MediaRef, ReplyJob, answer_jobs_now, arm_job, non_text_marker, register_channel, run_reply_jobs
from media_download import download_instagram_image
from instagram_client import (
    InstagramAPIError, exchange_code_for_ig_token, fetch_ig_user_name, fetch_ig_username, send_instagram_text, send_instagram_typing, subscribe_ig_account,
)
from models import Agent, InstagramConnection, Lead, Message, Tenant
from routers.agents import _get_owned_agent
from schemas import InstagramConnectRequest, InstagramConnectionOut
from webhook_idempotency import claim_webhook_event

logger = logging.getLogger("digidara.instagram")
router = APIRouter(tags=["instagram"])

WEBHOOK_VERIFY_TOKEN = os.environ.get("INSTAGRAM_WEBHOOK_VERIFY_TOKEN", "")
# Instagram webhooks (direct Instagram Login) are signed with the Instagram
# app secret, NOT META_APP_SECRET — that one only signs Messenger/WhatsApp
# payloads, which come from the separate Facebook app.
INSTAGRAM_APP_SECRET = os.environ.get("INSTAGRAM_APP_SECRET", "")


def _verify_instagram_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not INSTAGRAM_APP_SECRET:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(INSTAGRAM_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.split("=", 1)[1])


@router.post(
    "/api/agents/{agent_id}/instagram/connect",
    response_model=InstagramConnectionOut,
    status_code=status.HTTP_201_CREATED,
)
def connect_instagram(
    agent_id: str,
    body: InstagramConnectRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> InstagramConnectionOut:
    agent = _get_owned_agent(db, user, agent_id)

    try:
        if body.code:
            access_token, ig_account_id, ig_username = exchange_code_for_ig_token(body.code, body.redirect_uri)
        else:
            access_token = body.access_token
            ig_account_id = body.ig_account_id
            ig_username = fetch_ig_username(ig_account_id, access_token)

        existing_by_ig = db.scalar(select(InstagramConnection).where(InstagramConnection.ig_account_id == ig_account_id))
        if existing_by_ig and existing_by_ig.agent_id != agent.id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This Instagram account is already connected to a different agent.")

        subscribe_ig_account(ig_account_id, access_token, include_comments=comment_automation.is_enabled_for_tenant(db, user.tenant_id))
        encrypted = encrypt_token(access_token)
    except InstagramAPIError as exc:
        logger.error("Instagram connect failed for agent %s: %s", agent.id, exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except EncryptionNotConfigured as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    connection = db.scalar(select(InstagramConnection).where(InstagramConnection.agent_id == agent.id))
    if connection:
        connection.ig_account_id = ig_account_id
        connection.access_token = encrypted
        connection.ig_username = ig_username
    else:
        connection = InstagramConnection(
            tenant_id=user.tenant_id, agent_id=agent.id, ig_account_id=ig_account_id,
            access_token=encrypted, ig_username=ig_username,
        )
        db.add(connection)
    db.commit()
    db.refresh(connection)
    return InstagramConnectionOut(
        connected=True, ig_account_id=connection.ig_account_id, ig_username=connection.ig_username,
        connected_at=connection.connected_at,
    )


@router.get("/api/agents/{agent_id}/instagram/connection", response_model=InstagramConnectionOut)
def get_instagram_connection(
    agent_id: str, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(current_user)
) -> InstagramConnectionOut:
    agent = _get_owned_agent(db, user, agent_id)
    connection = db.scalar(select(InstagramConnection).where(InstagramConnection.agent_id == agent.id))
    if connection is None:
        return InstagramConnectionOut(connected=False)
    return InstagramConnectionOut(
        connected=True, ig_account_id=connection.ig_account_id, ig_username=connection.ig_username,
        connected_at=connection.connected_at,
    )


@router.delete("/api/agents/{agent_id}/instagram/connect", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_instagram(
    agent_id: str, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(current_user)
) -> None:
    agent = _get_owned_agent(db, user, agent_id)
    db.query(InstagramConnection).filter(InstagramConnection.agent_id == agent.id).delete()
    db.commit()


@router.get("/webhooks/instagram")
def verify_webhook(
    hub_mode: str = Query(alias="hub.mode", default=""),
    hub_verify_token: str = Query(alias="hub.verify_token", default=""),
    hub_challenge: str = Query(alias="hub.challenge", default=""),
):
    token_ok = bool(WEBHOOK_VERIFY_TOKEN) and hmac.compare_digest(hub_verify_token, WEBHOOK_VERIFY_TOKEN)
    if hub_mode == "subscribe" and token_ok:
        return int(hub_challenge) if hub_challenge.isdigit() else hub_challenge
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verification failed")


@router.post("/webhooks/instagram", status_code=status.HTTP_200_OK)
async def receive_webhook(request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)) -> dict:
    raw_body = await request.body()
    if not _verify_instagram_signature(raw_body, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid signature")
    payload = await request.json()
    # Acknowledge fast; the AI reply is produced after the response (channel_runtime).
    actions: list[tuple] = []
    try:
        jobs = await run_in_threadpool(_process_webhook_payload, payload, db, actions)
    except Exception:
        logger.exception("Error processing Instagram webhook payload")
        jobs = []
    if jobs:
        background_tasks.add_task(run_reply_jobs, jobs)
    if actions:
        # Comment replies, private DMs and follow checks run after the response so Meta gets a fast ack.
        background_tasks.add_task(run_in_threadpool, comment_automation.run_actions, actions)
    return {"status": "ok"}


def _inbound_text(message: dict) -> str | None:
    text = (message.get("text") or "").strip()
    if text:
        return text
    attachments = message.get("attachments") or []
    if attachments:
        return non_text_marker(str(attachments[0].get("type", "")))
    return None


def _gate_reply_action(db: Session, ig_account_id: str, sender_id: str, message: dict) -> tuple | None:
    """A DM from someone whose comment is waiting on the follow-gate (button tap or any text) is that
    person's answer, not a normal chat message: it triggers the follow check instead of an AI reply."""
    if not sender_id or message.get("attachments"):
        return None
    text = (message.get("text") or "").strip()
    payload = str((message.get("quick_reply") or {}).get("payload") or "")
    if not text and not payload:
        return None
    connection = db.scalar(select(InstagramConnection).where(InstagramConnection.ig_account_id == ig_account_id))
    if connection is None or sender_id == ig_account_id:
        return None
    event_id = comment_automation.find_waiting_event(db, connection.tenant_id, connection.agent_id, sender_id, payload)
    return ("gate", event_id, sender_id, text) if event_id else None


def _process_webhook_payload(payload: dict, db: Session, actions: list[tuple] | None = None) -> list[ReplyJob]:
    jobs: list[ReplyJob] = []
    for entry in payload.get("entry", []):
        ig_account_id = str(entry.get("id", ""))
        if not ig_account_id:
            continue
        for change in entry.get("changes", []):
            if change.get("field") != "comments" or actions is None:
                continue
            try:
                event_id = comment_automation.queue_comment(db, ig_account_id, change.get("value") or {})
            except Exception:
                db.rollback()
                logger.exception("Could not queue Instagram comment for account %s", ig_account_id)
                continue
            if event_id:
                actions.append(("comment", event_id))
        for event in entry.get("messaging", []):
            message = event.get("message", {})
            # Ignore delivery/read events and echoes of our own sends.
            if message.get("is_echo"):
                continue
            text = _inbound_text(message)
            if not text:
                continue
            # Meta's per-message id (mid) is unique per IG account -- claim it
            # before processing so a retried delivery is a no-op instead of a
            # second AI reply/lead/charge.
            if not claim_webhook_event(db, "instagram", message.get("mid", "")):
                continue
            if actions is not None:
                gate = _gate_reply_action(db, ig_account_id, str(event.get("sender", {}).get("id", "")), message)
                if gate is not None:
                    actions.append(gate)
                    continue
            attachments = message.get("attachments") or []
            job = _handle_inbound_message(
                db, ig_account_id, str(event.get("sender", {}).get("id", "")), text,
                attachment=(attachments[0] or {}) if attachments and not (message.get("text") or "").strip() else None,
            )
            if job is not None:
                jobs.append(job)
    return jobs


def _process_and_reply(payload: dict, db: Session) -> list[str | None]:
    """Process a payload and answer immediately (no debounce, same session):
    what the background task does, for tests and the eval harness."""
    return answer_jobs_now(_process_webhook_payload(payload, db), db)


def _handle_inbound_message(
    db: Session, ig_account_id: str, visitor_id: str, text: str, attachment: dict | None = None
) -> ReplyJob | None:
    if not visitor_id or not text:
        return None
    connection = db.scalar(select(InstagramConnection).where(InstagramConnection.ig_account_id == ig_account_id))
    if connection is None:
        logger.warning("Received Instagram message for unknown ig_account_id=%s", ig_account_id)
        return None
    agent = db.scalar(select(Agent).where(Agent.id == connection.agent_id, Agent.tenant_id == connection.tenant_id))
    if agent is None:
        logger.error("Instagram connection %s references a missing agent", connection.id)
        return None

    tenant_id = connection.tenant_id
    conversation = get_or_create_conversation(db, tenant_id, agent, visitor_id, "instagram")

    # One tenant reads photos and answers other attachments with a fixed message (see media_policy).
    kind = str((attachment or {}).get("type", "")).lower()
    handling = media_policy.treatment(kind) if attachment is not None and media_policy.rule_applies(db, tenant_id) else None
    media: MediaRef | None = None
    if handling == "image":
        payload = (attachment or {}).get("payload") or {}
        link = str(payload.get("url") or "")
        if link:
            media = MediaRef(kind="sticker" if payload.get("sticker_id") else "image", ref=link)
        else:
            handling = None
    elif handling == "reply":
        text = media_policy.rich_marker(kind, attachment or {}) or text  # keeps the reel or post link for the Conversations page

    if media is None:  # a photo is stored once it has been read, just before the reply
        db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="visitor", text=text))
    db.flush()
    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
    if lead is None:
        lead = Lead(tenant_id=tenant_id, conversation_id=conversation.id, channel="instagram", stage="New")
        db.add(lead)
    else:
        lead.channel = "instagram"
    db.commit()
    tenant = db.get(Tenant, tenant_id)
    if tenant is not None:
        try:
            enqueue_lead(db, tenant, lead)
        except Exception:
            db.rollback()
            logger.exception("CRM outbox enqueue failed for lead %s", lead.id)
    if handling == "reply":
        reply = media_policy.fixed_reply(kind)
        if not media_policy.recently_sent(db, conversation.id, reply):
            _send_fixed_reply(db, connection, conversation.id, visitor_id, reply)
        return None
    return arm_job(
        ReplyJob(
            channel="instagram",
            conversation_id=conversation.id,
            tenant_id=tenant_id,
            agent_id=agent.id,
            visitor_id=visitor_id,
            connection_id=connection.id,
            media=[media] if media else [],
        )
    )


def _send_fixed_reply(db: Session, connection: InstagramConnection, conversation_id: str, visitor_id: str, text: str) -> None:
    """Send a fixed (non-AI) message and record it in the conversation."""
    db.add(Message(conversation_id=conversation_id, tenant_id=connection.tenant_id, sender="agent", text=text))
    db.commit()
    try:
        send_instagram_text(
            access_token=decrypt_token(connection.access_token), ig_account_id=connection.ig_account_id,
            recipient_id=visitor_id, text=text,
        )
    except Exception:  # noqa: BLE001 -- logged; the customer simply gets no reply
        logger.exception("Sending the fixed Instagram reply failed (conversation %s)", conversation_id)


def _send_instagram(db: Session, job: ReplyJob, text: str) -> None:
    connection = db.get(InstagramConnection, job.connection_id)
    if connection is None or connection.tenant_id != job.tenant_id:
        raise InstagramAPIError(f"Instagram connection {job.connection_id} no longer exists")
    send_instagram_text(
        access_token=decrypt_token(connection.access_token), ig_account_id=connection.ig_account_id,
        recipient_id=job.visitor_id, text=text,
    )


def _profile_name(db: Session, job: ReplyJob) -> str | None:
    connection = db.get(InstagramConnection, job.connection_id)
    if connection is None:
        return None
    return fetch_ig_user_name(job.visitor_id, decrypt_token(connection.access_token))


def _typing_instagram(db: Session, job: ReplyJob) -> None:
    connection = db.get(InstagramConnection, job.connection_id)
    if connection is None or connection.tenant_id != job.tenant_id:
        return
    send_instagram_typing(
        access_token=decrypt_token(connection.access_token), ig_account_id=connection.ig_account_id, recipient_id=job.visitor_id
    )


def _fetch_instagram_photo(db: Session, job: ReplyJob, ref: MediaRef) -> tuple[bytes, str]:
    return download_instagram_image(ref.ref)


register_channel("instagram", _send_instagram, _profile_name, _typing_instagram, media_fetcher=_fetch_instagram_photo)
