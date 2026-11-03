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
import media_policy
from channel_runtime import MediaRef, ReplyJob, answer_jobs_now, arm_job, non_text_marker, register_channel, run_reply_jobs
from crm_outbox_service import enqueue_lead
from crypto_utils import EncryptionNotConfigured, decrypt_token, encrypt_token
from database import get_db
from models import Agent, Lead, Message, Tenant, WhatsAppConnection, WhatsAppOptOut
from prompt_builder import VisitorProfile
from routers.agents import _get_owned_agent
from schemas import WhatsAppConnectRequest, WhatsAppConnectionOut
from webhook_idempotency import claim_webhook_event
from whatsapp_client import (
    WhatsAppAPIError, download_whatsapp_photo,
    exchange_code_for_long_lived_token,
    fetch_display_phone_number,
    send_whatsapp_text,
    send_whatsapp_typing,
    subscribe_app_to_waba,
)

logger = logging.getLogger("digidara.whatsapp")

router = APIRouter(tags=["whatsapp"])

# Standard WhatsApp opt-out/opt-in keywords (matched case-insensitively,
# whole-message only -- "please stop calling me" should not trigger this).
# WhatsApp Business policy requires honoring an opt-out until the visitor
# explicitly opts back in. Deliberately NOT "cancel" / "end" / "quit": those are
# ordinary things a customer says ("cancel my booking") and must reach the AI.
_OPT_OUT_KEYWORDS = {"stop", "unsubscribe", "stopall"}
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
# Full public URL of /webhooks/whatsapp. Optional: derived from the incoming request when unset.
WEBHOOK_PUBLIC_URL = os.environ.get("WHATSAPP_WEBHOOK_PUBLIC_URL", "")


def _public_webhook_url(request: Request) -> str:
    if WEBHOOK_PUBLIC_URL:
        return WEBHOOK_PUBLIC_URL
    url = request.url.replace(path="/webhooks/whatsapp", query="")
    # Behind the reverse proxy the app sees plain http; Meta only accepts an https callback.
    if url.hostname not in ("localhost", "127.0.0.1"):
        url = url.replace(scheme="https")
    return str(url)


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
    request: Request,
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
        if body.app_secret:
            # The token belongs to the customer's own Meta app, whose webhook is not ours: point this
            # one WhatsApp account at our webhook so its messages reach us.
            subscribe_app_to_waba(
                body.waba_id,
                access_token,
                override_callback_uri=_public_webhook_url(request),
                verify_token=WEBHOOK_VERIFY_TOKEN,
            )
        else:
            subscribe_app_to_waba(body.waba_id, access_token)
    except WhatsAppAPIError as exc:
        logger.error("WhatsApp connect failed for agent %s: %s", agent.id, exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    try:
        encrypted = encrypt_token(access_token)
        encrypted_secret = encrypt_token(body.app_secret) if body.app_secret else None
    except EncryptionNotConfigured as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    connection = db.scalar(select(WhatsAppConnection).where(WhatsAppConnection.agent_id == agent.id))
    if connection:
        connection.phone_number_id = body.phone_number_id
        connection.waba_id = body.waba_id
        connection.access_token = encrypted
        connection.app_secret = encrypted_secret
        connection.display_phone_number = display_number
    else:
        connection = WhatsAppConnection(
            tenant_id=user.tenant_id,
            agent_id=agent.id,
            phone_number_id=body.phone_number_id,
            waba_id=body.waba_id,
            access_token=encrypted,
            app_secret=encrypted_secret,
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


def _verify_own_app_signature(db: Session, raw_body: bytes, signature_header: str | None) -> bool:
    """Accept a call signed with a customer's OWN Meta app secret (bring-your-own-app connections).

    Only when every message in the payload is for one phone number, and only against that number's
    own stored secret: a customer's secret can never authorise events for anyone else's number.
    """
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    try:
        payload = json.loads(raw_body)
        phone_ids = {
            change["value"]["metadata"]["phone_number_id"]
            for entry in payload.get("entry", [])
            for change in entry.get("changes", [])
            if isinstance(change.get("value"), dict) and change["value"].get("metadata", {}).get("phone_number_id")
        }
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    if len(phone_ids) != 1:
        return False
    connection = db.scalar(select(WhatsAppConnection).where(WhatsAppConnection.phone_number_id == phone_ids.pop()))
    if connection is None or not connection.app_secret:
        return False
    try:
        secret = decrypt_token(connection.app_secret)
    except Exception:  # noqa: BLE001 -- an undecryptable secret must simply fail verification
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.split("=", 1)[1])


@router.post("/webhooks/whatsapp", status_code=status.HTTP_200_OK)
async def receive_webhook(request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)) -> dict:
    raw_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")
    if not _verify_meta_signature(raw_body, signature) and not await run_in_threadpool(
        _verify_own_app_signature, db, raw_body, signature
    ):
        logger.warning("Rejected WhatsApp webhook call with invalid/missing signature.")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid signature")

    payload = await request.json()

    # Only this shared Meta app is trusted by CRM. Other customers' own-app
    # signatures remain handled locally and are never forwarded to this CRM.
    if _verify_meta_signature(raw_body, signature):
        from whatsapp_status_relay import relay_statuses
        try:
            await run_in_threadpool(relay_statuses, payload, raw_body, signature)
        except RuntimeError:
            # Before inbound message claims/jobs: a Meta retry must not lose an
            # AI reply through idempotency. Do not acknowledge lost status events.
            logger.warning("CRM delivery status relay unavailable; requesting Meta retry")
            raise HTTPException(status_code=503, detail="Status relay temporarily unavailable")

    # Meta expects a fast 200 regardless of what we do with the payload --
    # any non-2xx response makes it retry the same delivery on a backoff
    # schedule, so processing errors are caught and logged, never raised.
    # Only the fast, deterministic part runs here; the AI reply is produced
    # after the response (channel_runtime.run_reply_jobs).
    try:
        jobs = await run_in_threadpool(_process_webhook_payload, payload, db)
    except Exception:
        logger.exception("Error processing WhatsApp webhook payload")
        jobs = []
    if jobs:
        background_tasks.add_task(run_reply_jobs, jobs)
    return {"status": "ok"}


def _process_webhook_payload(payload: dict, db: Session) -> list[ReplyJob]:
    """Records inbound messages and handles compliance keywords; returns the
    reply jobs to run afterwards (see channel_runtime)."""
    jobs: list[ReplyJob] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            phone_number_id = value.get("metadata", {}).get("phone_number_id")
            if not phone_number_id:
                continue
            names = {
                c.get("wa_id"): (c.get("profile") or {}).get("name")
                for c in value.get("contacts", [])
                if c.get("wa_id")
            }
            for message in value.get("messages", []):
                # Meta's per-message id (wamid) is unique per WhatsApp account --
                # claim it before processing so a retried delivery of the same
                # message is a no-op instead of a second AI reply/lead/charge.
                if not claim_webhook_event(db, "whatsapp", message.get("id", "")):
                    continue
                job = _handle_inbound_message(db, phone_number_id, message, names.get(message.get("from")))
                if job is not None:
                    jobs.append(job)
    return jobs


def _process_and_reply(payload: dict, db: Session) -> list[str | None]:
    """Process a payload and answer immediately (no debounce, same session):
    what the background task does, for tests and the eval harness."""
    return answer_jobs_now(_process_webhook_payload(payload, db), db)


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


def _message_text(message: dict) -> str | None:
    """The text of an inbound message, or a marker for an attachment we can't
    read (so the AI can answer naturally instead of the customer being ignored).
    None for events that are not customer messages (reactions, system notices)."""
    kind = message.get("type", "")
    if kind == "text":
        return (message.get("text") or {}).get("body", "").strip() or None
    if kind == "interactive":
        interactive = message.get("interactive") or {}
        reply = interactive.get("button_reply") or interactive.get("list_reply") or {}
        return (reply.get("title") or "").strip() or None
    if kind == "button":
        return (message.get("button") or {}).get("text", "").strip() or None
    if kind in ("reaction", "system", "ephemeral", "request_welcome", "unknown"):
        return None
    return non_text_marker(kind)


def _handle_inbound_message(
    db: Session, phone_number_id: str, message: dict, profile_name: str | None = None
) -> ReplyJob | None:
    visitor_number = message.get("from")
    kind = str(message.get("type", "")).lower()
    text = _message_text(message)
    if not visitor_number or (not text and kind != "reaction"):
        return None  # a reaction is looked at below, once we know whose bot received it

    # This lookup is the entire tenant-isolation boundary: phone_number_id is
    # unique per WhatsAppConnection row, so whichever agent/tenant owns it is
    # the only one that can ever see or reply to this message.
    connection = db.scalar(
        select(WhatsAppConnection).where(WhatsAppConnection.phone_number_id == phone_number_id)
    )
    if connection is None:
        logger.warning("Received WhatsApp message for unknown phone_number_id=%s", phone_number_id)
        return None

    agent = db.scalar(
        select(Agent).where(Agent.id == connection.agent_id, Agent.tenant_id == connection.tenant_id)
    )
    if agent is None:
        logger.error("WhatsApp connection %s references a missing agent", connection.id)
        return None

    tenant_id = connection.tenant_id

    # One tenant reads photos and stickers, understands contact cards and reactions, and answers other
    # attachments with a fixed message (see media_policy).
    handling = media_policy.treatment(kind) if kind not in ("text", "interactive", "button") and media_policy.rule_applies(db, tenant_id) else None
    media: MediaRef | None = None
    if handling == "image":
        picture = message.get("sticker") if kind == "sticker" else message.get("image")
        picture = picture or {}
        if picture.get("id"):
            media = MediaRef(kind="sticker" if kind == "sticker" else "image", ref=str(picture["id"]), caption=str(picture.get("caption") or ""))
        else:
            handling = None
    elif handling == "text":
        text = media_policy.attachment_text(kind, message)
        handling = None
    elif handling == "reply":
        text = media_policy.rich_marker(kind, message) or text  # keeps the place or file name for the Conversations page
    if not text and media is None:
        return None  # e.g. a reaction for a bot that does not use them, or one that was taken back

    conversation = get_or_create_conversation(db, tenant_id, agent, visitor_number, "whatsapp")

    if media is None:  # a photo is stored once it has been read, just before the reply
        db.add(Message(conversation_id=conversation.id, tenant_id=tenant_id, sender="visitor", text=text))
    db.flush()

    lead = db.scalar(select(Lead).where(Lead.conversation_id == conversation.id))
    if lead is None:
        # The sender's phone number is already known on WhatsApp.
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

    # WhatsApp Business policy: honour the standard opt-out keywords. Only the
    # EXACT messages below count ("cancel my booking" or "cancel" is a normal
    # customer message and is answered by the AI).
    normalized_text = text.strip().lower()
    if normalized_text in _OPT_OUT_KEYWORDS:
        if not _is_opted_out(db, tenant_id, visitor_number):
            db.add(WhatsAppOptOut(tenant_id=tenant_id, visitor_number=visitor_number))
        _send_fixed_reply(db, tenant_id, conversation.id, phone_number_id, connection, visitor_number, _OPT_OUT_CONFIRMATION)
        return None

    if normalized_text in _OPT_IN_KEYWORDS:
        db.query(WhatsAppOptOut).filter(
            WhatsAppOptOut.tenant_id == tenant_id, WhatsAppOptOut.visitor_number == visitor_number
        ).delete()
        _send_fixed_reply(db, tenant_id, conversation.id, phone_number_id, connection, visitor_number, _OPT_IN_CONFIRMATION)
        return None

    if _is_opted_out(db, tenant_id, visitor_number):
        # This visitor has opted out and has not sent an opt-in keyword --
        # WhatsApp Business policy requires sending them nothing further,
        # not even an AI reply. The inbound message/lead above are still
        # recorded for the business's own records; only outbound stops.
        db.commit()
        return None

    if handling == "reply":
        reply = media_policy.fixed_reply(kind)
        if media_policy.recently_sent(db, conversation.id, reply):
            db.commit()
        else:
            _send_fixed_reply(db, tenant_id, conversation.id, phone_number_id, connection, visitor_number, reply)
        return None

    db.commit()
    return arm_job(
        ReplyJob(
            channel="whatsapp",
            conversation_id=conversation.id,
            tenant_id=tenant_id,
            agent_id=agent.id,
            visitor_id=visitor_number,
            connection_id=connection.id,
            profile=VisitorProfile(name=profile_name, phone=visitor_number),
            message_id=str(message.get("id", "")),
            media=[media] if media else [],
        )
    )


def _send_whatsapp(db: Session, job: ReplyJob, text: str) -> None:
    connection = db.get(WhatsAppConnection, job.connection_id)
    if connection is None or connection.tenant_id != job.tenant_id:
        raise WhatsAppAPIError(f"WhatsApp connection {job.connection_id} no longer exists")
    send_whatsapp_text(
        phone_number_id=connection.phone_number_id,
        access_token=decrypt_token(connection.access_token),
        to=job.visitor_id,
        text=text,
    )


def _typing_whatsapp(db: Session, job: ReplyJob) -> None:
    connection = db.get(WhatsAppConnection, job.connection_id)
    if connection is None or connection.tenant_id != job.tenant_id or not job.message_id:
        return
    send_whatsapp_typing(
        phone_number_id=connection.phone_number_id,
        access_token=decrypt_token(connection.access_token),
        message_id=job.message_id,
    )


def _fetch_whatsapp_photo(db: Session, job: ReplyJob, ref: MediaRef) -> tuple[bytes, str]:
    connection = db.get(WhatsAppConnection, job.connection_id)
    if connection is None or connection.tenant_id != job.tenant_id:
        raise WhatsAppAPIError(f"WhatsApp connection {job.connection_id} no longer exists")
    return download_whatsapp_photo(media_id=ref.ref, access_token=decrypt_token(connection.access_token))


register_channel("whatsapp", _send_whatsapp, None, _typing_whatsapp, media_fetcher=_fetch_whatsapp_photo)
