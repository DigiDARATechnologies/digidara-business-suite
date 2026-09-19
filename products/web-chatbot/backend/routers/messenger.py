import hashlib
import hmac
import logging
import os

import openai
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_client import generate_reply
from auth import AuthenticatedUser, current_user
from crm_outbox_service import enqueue_lead
from crypto_utils import EncryptionNotConfigured, decrypt_token, encrypt_token
from database import get_db
from messenger_client import (
    MessengerAPIError, exchange_code_for_page_token, fetch_page_name, send_messenger_text, subscribe_page,
)
from models import Agent, Lead, Message, MessengerConnection, Tenant, TokenUsage
from routers.agents import _get_owned_agent
from routers.chat import _build_system_prompt, _extract_phone, _get_or_create_conversation, _load_history, _retrieve_knowledge
from schemas import MessengerConnectRequest, MessengerConnectionOut

logger = logging.getLogger("digidara.messenger")
router = APIRouter(tags=["messenger"])

WEBHOOK_VERIFY_TOKEN = os.environ.get("MESSENGER_WEBHOOK_VERIFY_TOKEN", "")
META_APP_SECRET = os.environ.get("META_APP_SECRET", "")
HANDOFF_KEYWORDS = {"agent", "human", "representative", "live agent", "talk to an agent"}
HANDOFF_REPLY = "Thanks — I've handed this conversation to a person. A team member will reply as soon as possible."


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
        if body.code:
            page_token, discovered_name = exchange_code_for_page_token(
                body.code, body.page_id, redirect_uri=body.redirect_uri
            )
        else:
            page_token, discovered_name = body.access_token, None
        page_name = body.page_name or discovered_name or fetch_page_name(body.page_id, page_token)
        subscribe_page(body.page_id, page_token)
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
async def receive_webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    raw_body = await request.body()
    if not _verify_meta_signature(raw_body, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid signature")
    payload = await request.json()
    try:
        _process_webhook_payload(payload, db)
    except Exception:
        logger.exception("Error processing Messenger webhook payload")
    return {"status": "ok"}


def _process_webhook_payload(payload: dict, db: Session) -> None:
    for entry in payload.get("entry", []):
        page_id = str(entry.get("id", ""))
        if not page_id:
            continue
        for event in entry.get("messaging", []):
            message = event.get("message", {})
            # Ignore delivery/read events, echoes of our own sends, and attachments.
            if message.get("is_echo") or not message.get("text"):
                continue
            _handle_inbound_message(db, page_id, str(event.get("sender", {}).get("id", "")), message["text"].strip())


def _handle_inbound_message(db: Session, page_id: str, visitor_id: str, text: str) -> None:
    if not visitor_id or not text:
        return
    connection = db.scalar(select(MessengerConnection).where(MessengerConnection.page_id == page_id))
    if connection is None:
        logger.warning("Received Messenger message for unknown page_id=%s", page_id)
        return
    agent = db.scalar(select(Agent).where(Agent.id == connection.agent_id, Agent.tenant_id == connection.tenant_id))
    if agent is None:
        logger.error("Messenger connection %s references a missing agent", connection.id)
        return

    tenant_id = connection.tenant_id
    conversation = _get_or_create_conversation(db, tenant_id, agent, visitor_id, "messenger")
    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="visitor", text=text))
    db.flush()
    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
    if lead is None:
        lead = Lead(tenant_id=tenant_id, conversation_id=conversation.id, channel="messenger", stage="New")
        db.add(lead)
        db.flush()
    else:
        lead.channel = "messenger"

    # Messenger never gives us a phone number directly -- the only way to get
    # one is if the visitor types it in chat (prompted by _build_system_prompt
    # below). Once we have it, this lead becomes eligible for CRM sync.
    if not lead.phone:
        phone = _extract_phone(text)
        if phone:
            lead.phone = phone
            db.flush()
            tenant = db.get(Tenant, tenant_id)
            if tenant is not None:
                try:
                    enqueue_lead(db, tenant, lead)
                except Exception:
                    logger.exception("CRM outbox enqueue failed for Messenger lead in conversation %s", conversation.id)

    requested_handoff = text.casefold().strip(" .!?") in HANDOFF_KEYWORDS
    if requested_handoff:
        lead.stage = "Contacted"
        db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="agent", text=HANDOFF_REPLY))
        db.commit()
        _send_reply(connection, visitor_id, HANDOFF_REPLY, agent.id)
        return
    # Contacted is the durable handoff flag: do not let AI resume on later messages.
    if lead.stage == "Contacted":
        db.commit()
        return

    knowledge_chunks = _retrieve_knowledge(db, agent, text)
    system_prompt = _build_system_prompt(agent, knowledge_chunks, request_phone=not lead.phone)
    history = _load_history(db, conversation.id)
    try:
        reply = generate_reply(system_prompt=system_prompt, history=history)
    except (openai.RateLimitError, openai.AuthenticationError, openai.NotFoundError, RuntimeError,
            openai.APIConnectionError, openai.APIStatusError) as exc:
        logger.error("AI reply failed for Messenger message (agent %s): %s", agent.id, exc)
        db.commit()
        return
    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="agent", text=reply.text))
    db.add(TokenUsage(
        tenant_id=tenant_id, agent_id=agent.id, conversation_id=conversation.id, provider="openai",
        input_tokens=reply.usage.input_tokens, output_tokens=reply.usage.output_tokens,
    ))
    db.commit()
    _send_reply(connection, visitor_id, reply.text, agent.id)


def _send_reply(connection: MessengerConnection, visitor_id: str, text: str, agent_id: str) -> None:
    try:
        send_messenger_text(
            page_access_token=decrypt_token(connection.page_access_token), recipient_id=visitor_id, text=text
        )
    except (MessengerAPIError, EncryptionNotConfigured) as exc:
        logger.error("Failed to send Messenger reply for agent %s: %s", agent_id, exc)
