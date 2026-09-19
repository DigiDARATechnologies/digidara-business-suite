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
from instagram_client import (
    InstagramAPIError, exchange_code_for_page_token, fetch_instagram_business_account, send_instagram_text,
    subscribe_page,
)
from models import Agent, InstagramConnection, Lead, Message, Tenant, TokenUsage
from routers.agents import _get_owned_agent
from routers.chat import _build_system_prompt, _extract_phone, _get_or_create_conversation, _load_history, _retrieve_knowledge
from routers.messenger import HANDOFF_KEYWORDS, HANDOFF_REPLY, _verify_meta_signature
from schemas import InstagramConnectRequest, InstagramConnectionOut

logger = logging.getLogger("digidara.instagram")
router = APIRouter(tags=["instagram"])

WEBHOOK_VERIFY_TOKEN = os.environ.get("INSTAGRAM_WEBHOOK_VERIFY_TOKEN", "")

NOT_PROFESSIONAL_ERROR = (
    "This Instagram account isn't a Professional account (Business or Creator), or isn't linked "
    "to the Facebook Page you selected. In Instagram, go to Settings > Account type and tools > "
    "Switch to professional account, then link it to your Facebook Page, and try connecting again."
)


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
            page_token, _discovered_name = exchange_code_for_page_token(
                body.code, body.page_id, redirect_uri=body.redirect_uri
            )
        else:
            page_token = body.access_token
        ig_account = fetch_instagram_business_account(body.page_id, page_token)
        if ig_account is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=NOT_PROFESSIONAL_ERROR)
        ig_account_id, ig_username = ig_account

        existing_by_ig = db.scalar(select(InstagramConnection).where(InstagramConnection.ig_account_id == ig_account_id))
        if existing_by_ig and existing_by_ig.agent_id != agent.id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This Instagram account is already connected to a different agent.")

        subscribe_page(body.page_id, page_token)
        encrypted = encrypt_token(page_token)
    except InstagramAPIError as exc:
        logger.error("Instagram connect failed for agent %s: %s", agent.id, exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except EncryptionNotConfigured as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    connection = db.scalar(select(InstagramConnection).where(InstagramConnection.agent_id == agent.id))
    if connection:
        connection.ig_account_id = ig_account_id
        connection.page_id = body.page_id
        connection.access_token = encrypted
        connection.ig_username = ig_username
    else:
        connection = InstagramConnection(
            tenant_id=user.tenant_id, agent_id=agent.id, ig_account_id=ig_account_id,
            page_id=body.page_id, access_token=encrypted, ig_username=ig_username,
        )
        db.add(connection)
    db.commit()
    db.refresh(connection)
    return InstagramConnectionOut(
        connected=True, ig_account_id=connection.ig_account_id, ig_username=connection.ig_username,
        page_id=connection.page_id, connected_at=connection.connected_at,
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
        page_id=connection.page_id, connected_at=connection.connected_at,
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
async def receive_webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    raw_body = await request.body()
    if not _verify_meta_signature(raw_body, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid signature")
    payload = await request.json()
    try:
        _process_webhook_payload(payload, db)
    except Exception:
        logger.exception("Error processing Instagram webhook payload")
    return {"status": "ok"}


def _process_webhook_payload(payload: dict, db: Session) -> None:
    for entry in payload.get("entry", []):
        ig_account_id = str(entry.get("id", ""))
        if not ig_account_id:
            continue
        for event in entry.get("messaging", []):
            message = event.get("message", {})
            # Ignore delivery/read events, echoes of our own sends, and attachments.
            if message.get("is_echo") or not message.get("text"):
                continue
            _handle_inbound_message(db, ig_account_id, str(event.get("sender", {}).get("id", "")), message["text"].strip())


def _handle_inbound_message(db: Session, ig_account_id: str, visitor_id: str, text: str) -> None:
    if not visitor_id or not text:
        return
    connection = db.scalar(select(InstagramConnection).where(InstagramConnection.ig_account_id == ig_account_id))
    if connection is None:
        logger.warning("Received Instagram message for unknown ig_account_id=%s", ig_account_id)
        return
    agent = db.scalar(select(Agent).where(Agent.id == connection.agent_id, Agent.tenant_id == connection.tenant_id))
    if agent is None:
        logger.error("Instagram connection %s references a missing agent", connection.id)
        return

    tenant_id = connection.tenant_id
    conversation = _get_or_create_conversation(db, tenant_id, agent, visitor_id, "instagram")
    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="visitor", text=text))
    db.flush()
    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
    if lead is None:
        lead = Lead(tenant_id=tenant_id, conversation_id=conversation.id, channel="instagram", stage="New")
        db.add(lead)
        db.flush()
    else:
        lead.channel = "instagram"

    # Instagram never gives us a phone number directly -- the only way to get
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
                    logger.exception("CRM outbox enqueue failed for Instagram lead in conversation %s", conversation.id)

    # Meta requires channels to hand off to a human on request; same trigger as Messenger.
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
        logger.error("AI reply failed for Instagram message (agent %s): %s", agent.id, exc)
        db.commit()
        return
    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="agent", text=reply.text))
    db.add(TokenUsage(
        tenant_id=tenant_id, agent_id=agent.id, conversation_id=conversation.id, provider="openai",
        input_tokens=reply.usage.input_tokens, output_tokens=reply.usage.output_tokens,
    ))
    db.commit()
    _send_reply(connection, visitor_id, reply.text, agent.id)


def _send_reply(connection: InstagramConnection, visitor_id: str, text: str, agent_id: str) -> None:
    try:
        send_instagram_text(
            page_access_token=decrypt_token(connection.access_token), ig_account_id=connection.ig_account_id,
            recipient_id=visitor_id, text=text,
        )
    except (InstagramAPIError, EncryptionNotConfigured) as exc:
        logger.error("Failed to send Instagram reply for agent %s: %s", agent_id, exc)
