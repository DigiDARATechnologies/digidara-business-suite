import hashlib
import hmac
import json
import logging
import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ai_engine import get_or_create_conversation
from auth import AuthenticatedUser, current_user
from crypto_utils import (
    EncryptionNotConfigured, decrypt_short_lived, decrypt_token, encrypt_short_lived, encrypt_token,
)
from database import get_db
from crm_outbox_service import enqueue_lead
import comment_automation
from channel_runtime import ReplyJob, answer_jobs_now, arm_job, non_text_marker, register_channel, run_reply_jobs
from messenger_client import (
    MessengerAPIError, exchange_code_for_page_token, exchange_code_for_user_token, fetch_page_name,
    fetch_user_name, list_managed_pages, send_messenger_text, send_messenger_typing, subscribe_page,
)
from models import Agent, Lead, Message, MessengerConnection, Tenant
from routers.agents import _get_owned_agent
from schemas import (
    MessengerConnectRequest, MessengerConnectionOut, MessengerPageOption, MessengerPagesOut, MessengerPagesRequest,
)
from webhook_idempotency import claim_webhook_event

logger = logging.getLogger("digidara.messenger")
router = APIRouter(tags=["messenger"])

WEBHOOK_VERIFY_TOKEN = os.environ.get("MESSENGER_WEBHOOK_VERIFY_TOKEN", "")
META_APP_SECRET = os.environ.get("META_APP_SECRET", "")

# How long the customer has to pick a Page after Facebook Login.
_PAGE_SELECTION_TTL_SECONDS = 15 * 60


@router.post("/api/agents/{agent_id}/messenger/pages", response_model=MessengerPagesOut)
def list_messenger_pages(
    agent_id: str,
    body: MessengerPagesRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> MessengerPagesOut:
    """Step 1 of self-serve connect: trade the Facebook Login code for the
    Pages the customer manages. The Page tokens never reach the browser --
    they ride along encrypted in selection_token, which only this agent can
    redeem (in /messenger/connect) for a short time."""
    agent = _get_owned_agent(db, user, agent_id)
    try:
        pages = list_managed_pages(exchange_code_for_user_token(body.code, body.redirect_uri))
        selection_token = encrypt_short_lived(json.dumps({
            "agent_id": agent.id,
            "pages": {str(p["id"]): {"token": p["access_token"], "name": p.get("name")} for p in pages},
        }))
    except MessengerAPIError as exc:
        logger.error("Messenger page listing failed for agent %s: %s", agent.id, exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except EncryptionNotConfigured as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    if not pages:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No Facebook Pages were shared. Connect again and select at least one Page in the Facebook popup.",
        )
    return MessengerPagesOut(
        selection_token=selection_token,
        pages=[MessengerPageOption(id=str(p["id"]), name=p.get("name")) for p in pages],
    )


def _page_from_selection(selection_token: str, agent_id: str, page_id: str) -> tuple[str, str | None]:
    raw = decrypt_short_lived(selection_token, _PAGE_SELECTION_TTL_SECONDS)
    data = json.loads(raw) if raw else None
    if not data or data.get("agent_id") != agent_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your Facebook login expired. Click Connect Messenger again.",
        )
    page = data["pages"].get(page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That Page wasn't in your Facebook login.")
    return page["token"], page.get("name")


@router.post(
    "/api/agents/{agent_id}/messenger/connect",
    response_model=MessengerConnectionOut,
    status_code=status.HTTP_201_CREATED,
)
def connect_messenger(
    agent_id: str,
    body: MessengerConnectRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> MessengerConnectionOut:
    agent = _get_owned_agent(db, user, agent_id)
    existing_by_page = db.scalar(select(MessengerConnection).where(MessengerConnection.page_id == body.page_id))
    if existing_by_page and existing_by_page.agent_id != agent.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This Facebook Page is already connected to a different agent.")

    try:
        if body.selection_token:
            page_token, discovered_name = _page_from_selection(body.selection_token, agent.id, body.page_id)
        elif body.code:
            page_token, discovered_name = exchange_code_for_page_token(
                body.code, body.page_id, redirect_uri=body.redirect_uri
            )
        else:
            page_token, discovered_name = body.access_token, None
        page_name = body.page_name or discovered_name or fetch_page_name(body.page_id, page_token)
        subscribe_page(body.page_id, page_token, include_feed=comment_automation.is_enabled_for_tenant(db, user.tenant_id))
        encrypted = encrypt_token(page_token)
    except MessengerAPIError as exc:
        logger.error("Messenger connect failed for agent %s: %s", agent.id, exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except EncryptionNotConfigured as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    connection = db.scalar(select(MessengerConnection).where(MessengerConnection.agent_id == agent.id))
    if connection:
        connection.page_id = body.page_id
        connection.page_access_token = encrypted
        connection.page_name = page_name
    else:
        connection = MessengerConnection(
            tenant_id=user.tenant_id, agent_id=agent.id, page_id=body.page_id,
            page_access_token=encrypted, page_name=page_name,
        )
        db.add(connection)
    db.commit()
    db.refresh(connection)
    return MessengerConnectionOut(
        connected=True, page_id=connection.page_id, page_name=connection.page_name, connected_at=connection.connected_at
    )


@router.get("/api/agents/{agent_id}/messenger/connection", response_model=MessengerConnectionOut)
def get_messenger_connection(
    agent_id: str, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(current_user)
) -> MessengerConnectionOut:
    agent = _get_owned_agent(db, user, agent_id)
    connection = db.scalar(select(MessengerConnection).where(MessengerConnection.agent_id == agent.id))
    if connection is None:
        return MessengerConnectionOut(connected=False)
    return MessengerConnectionOut(
        connected=True, page_id=connection.page_id, page_name=connection.page_name, connected_at=connection.connected_at
    )


@router.delete("/api/agents/{agent_id}/messenger/connect", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_messenger(
    agent_id: str, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(current_user)
) -> None:
    agent = _get_owned_agent(db, user, agent_id)
    db.query(MessengerConnection).filter(MessengerConnection.agent_id == agent.id).delete()
    db.commit()


@router.get("/webhooks/messenger")
def verify_webhook(
    hub_mode: str = Query(alias="hub.mode", default=""),
    hub_verify_token: str = Query(alias="hub.verify_token", default=""),
    hub_challenge: str = Query(alias="hub.challenge", default=""),
):
    token_ok = bool(WEBHOOK_VERIFY_TOKEN) and hmac.compare_digest(hub_verify_token, WEBHOOK_VERIFY_TOKEN)
    if hub_mode == "subscribe" and token_ok:
        return int(hub_challenge) if hub_challenge.isdigit() else hub_challenge
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verification failed")


def _verify_meta_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not META_APP_SECRET:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(META_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.split("=", 1)[1])


@router.post("/webhooks/messenger", status_code=status.HTTP_200_OK)
async def receive_webhook(request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)) -> dict:
    raw_body = await request.body()
    if not _verify_meta_signature(raw_body, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid signature")
    payload = await request.json()
    # Acknowledge fast; the AI reply is produced after the response (channel_runtime).
    actions: list[tuple] = []
    try:
        jobs = await run_in_threadpool(_process_webhook_payload, payload, db, actions)
    except Exception:
        logger.exception("Error processing Messenger webhook payload")
        jobs = []
    if jobs:
        background_tasks.add_task(run_reply_jobs, jobs)
    if actions:
        # Public replies and private messages for post comments run after the response so Meta gets a fast ack.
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


def _process_webhook_payload(payload: dict, db: Session, actions: list[tuple] | None = None) -> list[ReplyJob]:
    jobs: list[ReplyJob] = []
    for entry in payload.get("entry", []):
        page_id = str(entry.get("id", ""))
        if not page_id:
            continue
        for change in entry.get("changes", []):
            if change.get("field") != "feed" or actions is None:
                continue
            try:
                event_id = comment_automation.queue_facebook_comment(db, page_id, change.get("value") or {})
            except Exception:
                db.rollback()
                logger.exception("Could not queue Facebook comment for page %s", page_id)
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
            # Meta's per-message id (mid) is unique per page -- claim it before
            # processing so a retried delivery is a no-op instead of a second
            # AI reply/lead/charge.
            if not claim_webhook_event(db, "messenger", message.get("mid", "")):
                continue
            job = _handle_inbound_message(db, page_id, str(event.get("sender", {}).get("id", "")), text)
            if job is not None:
                jobs.append(job)
    return jobs


def _process_and_reply(payload: dict, db: Session) -> list[str | None]:
    """Process a payload and answer immediately (no debounce, same session):
    what the background task does, for tests and the eval harness."""
    return answer_jobs_now(_process_webhook_payload(payload, db), db)


def _handle_inbound_message(db: Session, page_id: str, visitor_id: str, text: str) -> ReplyJob | None:
    if not visitor_id or not text:
        return None
    connection = db.scalar(select(MessengerConnection).where(MessengerConnection.page_id == page_id))
    if connection is None:
        logger.warning("Received Messenger message for unknown page_id=%s", page_id)
        return None
    agent = db.scalar(select(Agent).where(Agent.id == connection.agent_id, Agent.tenant_id == connection.tenant_id))
    if agent is None:
        logger.error("Messenger connection %s references a missing agent", connection.id)
        return None

    tenant_id = connection.tenant_id
    conversation = get_or_create_conversation(db, tenant_id, agent, visitor_id, "messenger")
    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="visitor", text=text))
    db.flush()
    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
    if lead is None:
        lead = Lead(tenant_id=tenant_id, conversation_id=conversation.id, channel="messenger", stage="New")
        db.add(lead)
    else:
        lead.channel = "messenger"
    db.commit()
    tenant = db.get(Tenant, tenant_id)
    if tenant is not None:
        try:
            enqueue_lead(db, tenant, lead)
        except Exception:
            db.rollback()
            logger.exception("CRM outbox enqueue failed for lead %s", lead.id)
    return arm_job(
        ReplyJob(
            channel="messenger",
            conversation_id=conversation.id,
            tenant_id=tenant_id,
            agent_id=agent.id,
            visitor_id=visitor_id,
            connection_id=connection.id,
        )
    )


def _send_messenger(db: Session, job: ReplyJob, text: str) -> None:
    connection = db.get(MessengerConnection, job.connection_id)
    if connection is None or connection.tenant_id != job.tenant_id:
        raise MessengerAPIError(f"Messenger connection {job.connection_id} no longer exists")
    send_messenger_text(
        page_access_token=decrypt_token(connection.page_access_token), recipient_id=job.visitor_id, text=text
    )


def _profile_name(db: Session, job: ReplyJob) -> str | None:
    connection = db.get(MessengerConnection, job.connection_id)
    if connection is None:
        return None
    return fetch_user_name(job.visitor_id, decrypt_token(connection.page_access_token))


def _typing_messenger(db: Session, job: ReplyJob) -> None:
    connection = db.get(MessengerConnection, job.connection_id)
    if connection is None or connection.tenant_id != job.tenant_id:
        return
    send_messenger_typing(page_access_token=decrypt_token(connection.page_access_token), recipient_id=job.visitor_id)


register_channel("messenger", _send_messenger, _profile_name, _typing_messenger)
