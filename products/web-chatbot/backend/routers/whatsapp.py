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
from models import Agent, Lead, Message, Tenant, TokenUsage, WhatsAppConnection, WhatsAppOptOut
from routers.agents import _get_owned_agent
from routers.chat import (
    _build_system_prompt, _get_or_create_conversation, _load_history, _missing_required_lead_fields,
    _retrieve_knowledge, _update_lead_intelligence,
)
from schemas import WhatsAppConnectRequest, WhatsAppConnectionOut
from webhook_idempotency import claim_webhook_event
from whatsapp_client import (
    WhatsAppAPIError,
    exchange_code_for_long_lived_token,
    fetch_display_phone_number,
    send_whatsapp_text,
    subscribe_app_to_waba,
)

logger = logging.getLogger("digidara.whatsapp")

router = APIRouter(tags=["whatsapp"])

# Standard SMS/WhatsApp opt-out/opt-in keywords (matched case-insensitively,
# whole-message only -- "please stop calling me" should not trigger this).
# WhatsApp Business policy requires honoring an opt-out until the visitor
# explicitly opts back in.
_OPT_OUT_KEYWORDS = {"stop", "unsubscribe", "cancel", "end", "quit"}
_OPT_IN_KEYWORDS = {"start", "unstop", "subscribe"}
_OPT_OUT_CONFIRMATION = (
    "You've been unsubscribed and won't receive further messages here. "
    "Reply START to resume."
)
_OPT_IN_CONFIRMATION = "You're resubscribed. How can we help?"


def _is_opted_out(db: Session, tenant_id: str, visitor_number: str) -> bool:
    return (
        db.scalar(
            select(WhatsAppOptOut).where(
                WhatsAppOptOut.tenant_id == tenant_id,
                WhatsAppOptOut.visitor_number == visitor_number,
            )
        )
        is not None
    )


WEBHOOK_VERIFY_TOKEN = os.environ.get("WHATSAPP_WEBHOOK_VERIFY_TOKEN", "")
META_APP_SECRET = os.environ.get("META_APP_SECRET", "")


# --------------------------------------------------------------------------
# Dashboard-facing connect / status / disconnect (authenticated)
# --------------------------------------------------------------------------


@router.post(
    "/api/agents/{agent_id}/whatsapp/connect",
    response_model=WhatsAppConnectionOut,
    status_code=status.HTTP_201_CREATED,
)
def connect_whatsapp(
    agent_id: str,
    body: WhatsAppConnectRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> WhatsAppConnectionOut:
    agent = _get_owned_agent(db, user, agent_id)

    # phone_number_id is globally unique in Meta's system, so if it's already
    # linked to a *different* agent this can only be a mistake (or an attempt
    # to hijack someone else's number) — never silently re-point it.
    existing_by_number = db.scalar(
        select(WhatsAppConnection).where(WhatsAppConnection.phone_number_id == body.phone_number_id)
    )
    if existing_by_number and existing_by_number.agent_id != agent.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This WhatsApp number is already connected to a different agent.",
        )

    try:
        if body.code:
            access_token = exchange_code_for_long_lived_token(body.code)
        else:
            access_token = body.access_token  # manual/test-number path
        display_number = body.display_phone_number or fetch_display_phone_number(
            body.phone_number_id, access_token
        )
        subscribe_app_to_waba(body.waba_id, access_token)
    except WhatsAppAPIError as exc:
        logger.error("WhatsApp connect failed for agent %s: %s", agent.id, exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    try:
        encrypted = encrypt_token(access_token)
    except EncryptionNotConfigured as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    connection = db.scalar(select(WhatsAppConnection).where(WhatsAppConnection.agent_id == agent.id))
    if connection:
        connection.phone_number_id = body.phone_number_id
        connection.waba_id = body.waba_id
        connection.access_token = encrypted
        connection.display_phone_number = display_number
    else:
        connection = WhatsAppConnection(
            tenant_id=user.tenant_id,
            agent_id=agent.id,
            phone_number_id=body.phone_number_id,
            waba_id=body.waba_id,
            access_token=encrypted,
            display_phone_number=display_number,
        )
        db.add(connection)

    db.commit()
    db.refresh(connection)

    return WhatsAppConnectionOut(
        connected=True,
        display_phone_number=connection.display_phone_number,
        phone_number_id=connection.phone_number_id,
        waba_id=connection.waba_id,
        connected_at=connection.connected_at,
    )


@router.get("/api/agents/{agent_id}/whatsapp/connection", response_model=WhatsAppConnectionOut)
def get_whatsapp_connection(
    agent_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> WhatsAppConnectionOut:
    agent = _get_owned_agent(db, user, agent_id)
    connection = db.scalar(select(WhatsAppConnection).where(WhatsAppConnection.agent_id == agent.id))
    if connection is None:
        return WhatsAppConnectionOut(connected=False)
    return WhatsAppConnectionOut(
        connected=True,
        display_phone_number=connection.display_phone_number,
        phone_number_id=connection.phone_number_id,
        waba_id=connection.waba_id,
        connected_at=connection.connected_at,
    )


@router.delete("/api/agents/{agent_id}/whatsapp/connect", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_whatsapp(
    agent_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> None:
    agent = _get_owned_agent(db, user, agent_id)
    db.query(WhatsAppConnection).filter(WhatsAppConnection.agent_id == agent.id).delete()
    db.commit()


# --------------------------------------------------------------------------
# Meta-facing webhook (public — no dashboard auth, verified via Meta's own
# signature scheme instead)
# --------------------------------------------------------------------------


@router.get("/webhooks/whatsapp")
def verify_webhook(
    hub_mode: str = Query(alias="hub.mode", default=""),
    hub_verify_token: str = Query(alias="hub.verify_token", default=""),
    hub_challenge: str = Query(alias="hub.challenge", default=""),
):
    """Meta's one-time handshake when you register the webhook URL in the
    App Dashboard: it must echo back hub.challenge exactly, but only after
    confirming hub.verify_token matches what you configured there.
    """
    token_ok = bool(WEBHOOK_VERIFY_TOKEN) and hmac.compare_digest(hub_verify_token, WEBHOOK_VERIFY_TOKEN)
    if hub_mode == "subscribe" and token_ok:
        return int(hub_challenge) if hub_challenge.isdigit() else hub_challenge
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verification failed")


def _verify_meta_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not META_APP_SECRET:
        # No app secret configured (local/dev without a real Meta app) —
        # skip verification rather than hard-failing every webhook call.
        # META_APP_SECRET MUST be set before this goes live in production.
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(META_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    provided = signature_header.split("=", 1)[1]
    return hmac.compare_digest(expected, provided)


@router.post("/webhooks/whatsapp", status_code=status.HTTP_200_OK)
async def receive_webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    raw_body = await request.body()
    if not _verify_meta_signature(raw_body, request.headers.get("X-Hub-Signature-256")):
        logger.warning("Rejected WhatsApp webhook call with invalid/missing signature.")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid signature")

    payload = await request.json()

    # Meta expects a fast 200 regardless of what we do with the payload —
    # any non-2xx response makes it retry the same delivery on a backoff
    # schedule, so processing errors are caught and logged, never raised.
    try:
        _process_webhook_payload(payload, db)
    except Exception:
        logger.exception("Error processing WhatsApp webhook payload")
    return {"status": "ok"}


def _process_webhook_payload(payload: dict, db: Session) -> None:
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            phone_number_id = value.get("metadata", {}).get("phone_number_id")
            if not phone_number_id:
                continue
            for message in value.get("messages", []):
                # Meta's per-message id (wamid) is unique per WhatsApp account --
                # claim it before processing so a retried delivery of the same
                # message is a no-op instead of a second AI reply/lead/charge.
                if not claim_webhook_event(db, "whatsapp", message.get("id", "")):
                    continue
                _handle_inbound_message(db, phone_number_id, message)


def _send_fixed_reply(
    db: Session,
    tenant_id: str,
    conversation_id: str,
    phone_number_id: str,
    connection: WhatsAppConnection,
    visitor_number: str,
    text: str,
) -> None:
    """Send a fixed (non-AI-generated) confirmation message -- used for
    opt-out/opt-in acknowledgements, which must be sent regardless of
    whether the AI/knowledge pipeline is configured or working."""
    db.add(Message(conversation_id=conversation_id, tenant_id=tenant_id, sender="agent", text=text))
    db.commit()
    try:
        send_whatsapp_text(
            phone_number_id=phone_number_id,
            access_token=decrypt_token(connection.access_token),
            to=visitor_number,
            text=text,
        )
    except (WhatsAppAPIError, EncryptionNotConfigured) as exc:
        logger.error("Failed to send WhatsApp opt-out/opt-in confirmation for tenant %s: %s", tenant_id, exc)


def _handle_inbound_message(db: Session, phone_number_id: str, message: dict) -> None:
    if message.get("type") != "text":
        # Non-text message types (image, audio, location, ...) aren't
        # handled yet — silently ignored rather than erroring.
        return

    visitor_number = message.get("from")
    text = (message.get("text") or {}).get("body", "").strip()
    if not visitor_number or not text:
        return

    # This lookup is the entire tenant-isolation boundary: phone_number_id is
    # unique per WhatsAppConnection row, so whichever agent/tenant owns it is
    # the only one that can ever see or reply to this message.
    connection = db.scalar(
        select(WhatsAppConnection).where(WhatsAppConnection.phone_number_id == phone_number_id)
    )
    if connection is None:
        logger.warning("Received WhatsApp message for unknown phone_number_id=%s", phone_number_id)
        return

    agent = db.scalar(
        select(Agent).where(Agent.id == connection.agent_id, Agent.tenant_id == connection.tenant_id)
    )
    if agent is None:
        logger.error("WhatsApp connection %s references a missing agent", connection.id)
        return

    tenant_id = connection.tenant_id
    conversation = _get_or_create_conversation(db, tenant_id, agent, visitor_number, "whatsapp")

    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="visitor", text=text))
    db.flush()

    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
    if lead is None:
        lead = Lead(
            tenant_id=tenant_id,
            conversation_id=conversation.id,
            channel="whatsapp",
            stage="New",
            phone=visitor_number,
        )
        db.add(lead)
        db.flush()
        tenant = db.get(Tenant, tenant_id)
        if tenant is not None:
            try:
                enqueue_lead(db, tenant, lead)
            except Exception:
                logger.exception("CRM outbox enqueue failed for WhatsApp lead in conversation %s", conversation.id)

    normalized_text = text.strip().lower()
    if normalized_text in _OPT_OUT_KEYWORDS:
        if not _is_opted_out(db, tenant_id, visitor_number):
            db.add(WhatsAppOptOut(tenant_id=tenant_id, visitor_number=visitor_number))
        _send_fixed_reply(db, tenant_id, conversation.id, phone_number_id, connection, visitor_number, _OPT_OUT_CONFIRMATION)
        return

    if normalized_text in _OPT_IN_KEYWORDS:
        db.query(WhatsAppOptOut).filter(
            WhatsAppOptOut.tenant_id == tenant_id, WhatsAppOptOut.visitor_number == visitor_number
        ).delete()
        _send_fixed_reply(db, tenant_id, conversation.id, phone_number_id, connection, visitor_number, _OPT_IN_CONFIRMATION)
        return

    if _is_opted_out(db, tenant_id, visitor_number):
        # This visitor has opted out and has not sent an opt-in keyword --
        # WhatsApp Business policy requires sending them nothing further,
        # not even an AI reply. The inbound message/lead above are still
        # recorded for the business's own records; only outbound stops.
        db.commit()
        return

    _update_lead_intelligence(db, agent, lead, conversation.id)

    # No human handoff on WhatsApp by design (product decision) -- the AI
    # keeps answering rather than claiming to escalate to a person.

    # Same retrieval + system-prompt + generation path the website widget
    # uses — one AI "brain" behind every channel.
    missing_lead_fields = _missing_required_lead_fields(agent, lead)
    knowledge_chunks = [] if missing_lead_fields else _retrieve_knowledge(db, agent, text)
    system_prompt = _build_system_prompt(agent, knowledge_chunks, missing_lead_fields)
    history = _load_history(db, conversation.id)

    try:
        reply = generate_reply(system_prompt=system_prompt, history=history)
    except (
        openai.RateLimitError,
        openai.AuthenticationError,
        openai.NotFoundError,
        RuntimeError,
        openai.APIConnectionError,
        openai.APIStatusError,
    ) as exc:
        logger.error("AI reply failed for WhatsApp message (agent %s): %s", agent.id, exc)
        db.commit()  # keep the inbound message + lead even though the reply failed
        return

    db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="agent", text=reply.text))
    db.add(
        TokenUsage(
            tenant_id=tenant_id,
            agent_id=agent.id,
            conversation_id=conversation.id,
            provider="openai",
            input_tokens=reply.usage.input_tokens,
            output_tokens=reply.usage.output_tokens,
        )
    )
    db.commit()

    try:
        send_whatsapp_text(
            phone_number_id=phone_number_id,
            access_token=decrypt_token(connection.access_token),
            to=visitor_number,
            text=reply.text,
        )
    except (WhatsAppAPIError, EncryptionNotConfigured) as exc:
        logger.error("Failed to send WhatsApp reply for agent %s: %s", agent.id, exc)
