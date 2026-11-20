"""Signed Plivo Voice callbacks and Plivo XML answer flow."""

from __future__ import annotations
from app.services.telephony.plivo_provider import automatic_machine_hangup_enabled

import asyncio
import hmac
import time
import threading
import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from html import escape
import re

import pymysql
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.database.db import get_db
from app.services import call_log_service
from app.services.language_prompt_audio import normalize_language_prompt_wav
from app.services.plivo_stream import _stream_secret, build_answer_xml, build_language_prompt_xml, stream_token
from app.services import realtime_prewarm
from app.services.telephony import get_telephony_provider
from app.services.telephony.status import map_plivo_status
from app.services import receptionist_service
from app.api.request_limits import rate_limit

router = APIRouter(prefix="/api/plivo", tags=["Plivo"])

TERMINAL = {"completed", "busy", "no-answer", "canceled", "failed"}

_LANGUAGE_PROMPT_TEXT = "For English, press 1. தமிழுக்கு, இரண்டை அழுத்தவும்."
_LANGUAGE_PROMPT_PATH = (
    Path(__file__).resolve().parents[2] / "static" / "language_prompt_v3.wav"
)


# BUG-019: the clip is a paid ElevenLabs render. It used to be synthesized by ANY
# anonymous GET when the file was missing -- once per container, on every deploy
# (Dockerfile never copied static/, *.wav is gitignored), and again on every
# request while ElevenLabs was failing. Now: serve the file if it exists;
# synthesize only for a signed URL (the one we hand Plivo), one render at a time,
# with a cooldown after a failure. Ship the clip once with
# scripts/generate_language_prompt.py, or mount LANGUAGE_PROMPT_DIR as a volume.
_PROMPT_LOCK = threading.Lock()
_PROMPT_FAILURE_COOLDOWN_SECONDS = 300
_prompt_failed_at: float | None = None


def _language_prompt_path() -> Path:
    override = (os.getenv("LANGUAGE_PROMPT_DIR") or "").strip()
    return Path(override) / _LANGUAGE_PROMPT_PATH.name if override else _LANGUAGE_PROMPT_PATH


def language_prompt_token() -> str:
    """Signature carried by the URL we give Plivo; empty when no secret is set."""
    return stream_token(0, 0, "language-prompt-v3") if _stream_secret() else ""


def _valid_language_prompt_token(token: str) -> bool:
    expected = language_prompt_token()
    return bool(expected) and hmac.compare_digest(expected, token or "")


def _ensure_language_prompt_audio(allow_synthesis: bool = True) -> Path:
    """Return the cached DTMF-menu clip, rendering it via ElevenLabs only if allowed.

    Plivo's own <Speak> engine has no Tamil voice, so this clip is played
    back with <Play> instead of relying on provider-native TTS.
    """
    global _prompt_failed_at
    path = _language_prompt_path()
    if path.exists() and path.stat().st_size > 0:
        return path
    if not allow_synthesis:
        raise FileNotFoundError(path.name)
    with _PROMPT_LOCK:  # one paid render at a time; a waiter re-checks the file first
        if path.exists() and path.stat().st_size > 0:
            return path
        if _prompt_failed_at is not None and time.monotonic() - _prompt_failed_at < _PROMPT_FAILURE_COOLDOWN_SECONDS:
            raise RuntimeError("language prompt synthesis recently failed; cooling down")
        try:
            from app.services.elevenlabs_service import text_to_speech_elevenlabs_wav
            audio = text_to_speech_elevenlabs_wav(_LANGUAGE_PROMPT_TEXT, language="tamil")
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_bytes(normalize_language_prompt_wav(audio))
            temporary.replace(path)  # atomic: a reader never sees a half-written clip
        except Exception:
            _prompt_failed_at = time.monotonic()
            raise
        _prompt_failed_at = None
        return path


@router.get("/language-prompt.mp3", include_in_schema=False, dependencies=[Depends(rate_limit("language-prompt", 60))])
@router.get("/language-prompt-v2.wav", dependencies=[Depends(rate_limit("language-prompt", 60))])
async def language_prompt_audio(t: str = "") -> Response:
    try:
        path = await asyncio.to_thread(_ensure_language_prompt_audio, _valid_language_prompt_token(t))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Language prompt audio is not available")
    except Exception:
        raise HTTPException(status_code=503, detail="Language prompt audio is temporarily unavailable")
    return Response(path.read_bytes(), media_type="audio/wav")


def _callback_url(request: Request) -> str:
    base = (os.getenv("WEBHOOK_BASE_URL") or "").strip().rstrip("/")
    if base:
        query = f"?{request.url.query}" if request.url.query else ""
        return f"{base}{request.url.path}{query}"
    return str(request.url)


def _tenant_id_for_correlation(db: Any, correlation_id: str | None) -> int | None:
    """Resolve which tenant a webhook belongs to before validating its signature.

    Each webhook is signed with the Plivo account that placed the call. If a
    tenant has its own stored Plivo credentials, its callbacks must be
    validated against that tenant's signing key, not the shared .env one.
    """
    if not correlation_id:
        return None
    cursor = db.cursor()
    cursor.execute(
        "SELECT tenant_id FROM call_logs WHERE correlation_id=%s", (correlation_id,)
    )
    row = cursor.fetchone()
    return int(row["tenant_id"]) if row and row.get("tenant_id") else None


def _signing_tenant_hint(db: Any, form: dict[str, Any]) -> int | None:
    """Which tenant's Plivo account signed a callback that carries no correlation_id.

    Inbound calls use an application-level hangup/status URL with no query
    string, so the signature was checked against the shared account and
    failed (403) for a tenant's own number -- the call was never closed and
    stayed "Live" forever (7 Oct 2026, calls 282/285). Only picks the key;
    the signature itself is still verified."""
    try:
        for key in ("CallUUID", "RequestUUID"):
            if form.get(key):
                log = call_log_service.get_call_log_by_sid(db, str(form[key]))
                if log and log.get("tenant_id"):
                    return int(log["tenant_id"])
        receptionist = receptionist_service.get_receptionist_by_number(db, form.get("To"))
        if receptionist:
            return int(receptionist["tenant_id"])
        # A number the tenant owns but hasn't linked to an inbound campaign yet
        # (8 Oct 2026: tenant 42 had only outbound campaigns). Without this the
        # call was checked against the shared account and rejected with 403,
        # instead of the caller hearing "inbound calling is not configured".
        to_digits = "".join(ch for ch in str(form.get("To") or "") if ch.isdigit())
        if to_digits:
            cursor = db.cursor()
            cursor.execute(
                """SELECT tenant_id FROM plivo_compliance_applications
                   WHERE provisioned_number=%s ORDER BY id DESC LIMIT 1""",
                (to_digits,),
            )
            owner = cursor.fetchone()
            if owner and owner.get("tenant_id"):
                return int(owner["tenant_id"])
    except Exception as exc:
        print(f"[Plivo] signing tenant lookup failed: {type(exc).__name__}")
    return None


async def _signed_form(request: Request, db: Any = None, tenant_id: int | None = None) -> dict[str, Any]:
    form = (
        dict(await request.form())
        if request.method.upper() == "POST"
        else dict(request.query_params)
    )
    validate = (os.getenv("PLIVO_VALIDATE_SIGNATURES") or "true").lower() in {
        "1", "true", "yes", "on",
    }
    dev = (os.getenv("ENVIRONMENT") or "development").lower() == "development"
    if validate or not dev:
        resolved_tenant_id = tenant_id if tenant_id is not None else (
            _tenant_id_for_correlation(db, form.get("correlation_id") or request.query_params.get("correlation_id"))
            if db is not None else None
        )
        if resolved_tenant_id is None and db is not None:
            resolved_tenant_id = _signing_tenant_hint(db, form)
        provider = get_telephony_provider(db, resolved_tenant_id) if resolved_tenant_id else get_telephony_provider()
        valid = provider.validate_callback(
            method=request.method,
            url=_callback_url(request),
            nonce=request.headers.get("X-Plivo-Signature-V3-Nonce", ""),
            signature=request.headers.get("X-Plivo-Signature-V3", ""),
            params=form,
        )
        if not valid:
            raise HTTPException(status_code=403, detail="Invalid Plivo V3 signature")
    return form


def _claim_event(
    db: pymysql.Connection, event_type: str, event_key: str, call_log_id: int | None,
    payload: dict[str, Any],
) -> bool:
    safe_payload = {
        key: payload.get(key)
        for key in (
            "Event", "CallStatus", "HangupCause", "HangupCauseName",
            "CallUUID", "RequestUUID", "StreamID", "RecordingID",
            "Duration", "BillDuration", "RecordingDuration", "Timestamp",
            "Direction", "StatusReason",
        )
        if payload.get(key) is not None
    }
    cursor = db.cursor()
    cursor.execute(
        """INSERT IGNORE INTO provider_callback_events
           (provider,event_type,event_key,call_log_id,payload)
           VALUES ('plivo',%s,%s,%s,%s)""",
        (event_type, event_key, call_log_id, json.dumps(safe_payload, ensure_ascii=False)),
    )
    db.commit()
    return cursor.rowcount == 1


def _bind(db: pymysql.Connection, correlation_id: str, data: dict[str, Any]) -> dict[str, Any] | None:
    call_id = data.get("CallUUID") or data.get("call_uuid")
    request_id = data.get("RequestUUID") or data.get("request_uuid")
    if call_id and correlation_id:
        return call_log_service.bind_provider_call(
            db, correlation_id, str(call_id), str(data.get("CallStatus") or "")
        )
    if call_id:
        return call_log_service.get_call_log_by_sid(db, str(call_id))
    if request_id:
        return call_log_service.get_call_log_by_sid(db, str(request_id))
    return None


@router.api_route("/inbound", methods=["GET", "POST"])
async def inbound(
    request: Request, db: pymysql.Connection = Depends(get_db),
) -> Response:
    """Resolve a receiving DID to a tenant receptionist and start its call."""
    unsigned = dict(await request.form()) if request.method.upper() == "POST" else dict(request.query_params)
    receptionist = receptionist_service.get_receptionist_by_number(db, unsigned.get("To"))
    # The receiving number is only used to choose the signing key. It is not
    # trusted until this second pass has verified Plivo's V3 signature.
    data = await _signed_form(
        request, db, int(receptionist["tenant_id"]) if receptionist else None,
    )
    if receptionist:
        return await _start_inbound_receptionist(request, db, data, receptionist)

    # Compatibility only for a previously configured single-number rollout.
    # New production receptionists must use DID routing above.
    campaign_id_raw = (os.getenv("PLIVO_INBOUND_CAMPAIGN_ID") or "").strip()
    if not campaign_id_raw.isdigit():
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?><Response>'
            "<Speak>Sorry, inbound calling is not configured yet.</Speak><Hangup/>"
            "</Response>"
        )
        return Response(xml, media_type="application/xml", status_code=503)
    campaign_id = int(campaign_id_raw)
    cursor = db.cursor()
    cursor.execute(
        "SELECT id,tenant_id FROM campaigns WHERE id=%s", (campaign_id,)
    )
    campaign = cursor.fetchone()
    if not campaign:
        return Response(
            '<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>',
            media_type="application/xml",
            status_code=503,
        )

    tenant_id = int(campaign["tenant_id"])
    receptionist = {"tenant_id": tenant_id, "campaign_id": campaign_id, "id": None,
                    "default_language": (os.getenv("PLIVO_INBOUND_LANGUAGE") or "tamil").strip().lower()}
    return await _start_inbound_receptionist(request, db, data, receptionist)


async def _start_inbound_receptionist(
    request: Request, db: pymysql.Connection, data: dict[str, Any], receptionist: dict[str, Any],
) -> Response:
    """Create the inbound caller/log after signed DID routing has succeeded."""
    tenant_id = int(receptionist["tenant_id"])
    campaign_id = int(receptionist["campaign_id"])
    cursor = db.cursor()
    if receptionist.get("campaign_tenant_id") not in (None, tenant_id):
        raise HTTPException(status_code=503, detail="Invalid receptionist campaign ownership")
    phone = str(data.get("From") or "").strip()
    digits = re.sub(r"\D", "", phone)
    cursor.execute(
        """SELECT id FROM customers
           WHERE tenant_id=%s
             AND REPLACE(REPLACE(REPLACE(phone,'+',''),' ',''),'-','')=%s
           ORDER BY id DESC LIMIT 1""",
        (tenant_id, digits),
    )
    customer = cursor.fetchone()
    if customer:
        customer_id = int(customer["id"])
    else:
        email = f"inbound_{digits or os.urandom(6).hex()}@phone.local"
        language = str(receptionist.get("default_language") or "english").strip().lower()
        if language not in {"english", "tamil"}:
            language = "tamil"
        cursor.execute(
            """INSERT INTO customers(tenant_id,name,email,phone,language,source)
               VALUES (%s,'Inbound caller',%s,%s,%s,'inbound')""",
            (tenant_id, email, phone or None, language),
        )
        db.commit()
        customer_id = int(cursor.lastrowid)

    call_id = str(data.get("CallUUID") or "")
    correlation_id = f"in_{call_id or os.urandom(16).hex()}"
    existing = call_log_service.get_call_log_by_sid(db, call_id) if call_id else None
    if not existing:
        log = call_log_service.create_call_log(
            db, tenant_id, customer_id, campaign_id,
            call_id or correlation_id, "in-progress",
            provider="plivo", provider_call_id=call_id or None,
            provider_request_id=str(data.get("RequestUUID") or "") or None,
            correlation_id=correlation_id,
        )
        cursor.execute(
            """UPDATE call_logs SET call_direction='inbound',
               receptionist_id=%s, answered_at=COALESCE(answered_at,NOW()) WHERE id=%s""",
            (receptionist.get("id"), log["id"]),
        )
        db.commit()
        # Outbound calls already hide the ~2.3s OpenAI Realtime connect cost by
        # prewarming during Plivo's ring window (see start_outbound_call).
        # Inbound has an equivalent window: this response tells Plivo to
        # <Redirect> to /answer, which round-trips before the media WebSocket
        # opens -- start the same connection prewarm here so a caller isn't
        # sitting in dead air for it. warm_greeting=False: that round-trip is
        # nowhere near long enough for greeting pre-synthesis to finish (it
        # needs several real seconds, see realtime_prewarm.py) -- attempting
        # it made things worse (confirmed live: ~4.3s -> ~7.0s), since
        # claim_greeting() then blocks waiting on a greeting that was never
        # going to be ready. Best-effort, never blocks or fails this webhook.
        realtime_prewarm.prewarm(correlation_id, tenant_id, customer_id, campaign_id, db, warm_greeting=False)
    else:
        correlation_id = existing.get("correlation_id") or correlation_id

    base = (os.getenv("WEBHOOK_BASE_URL") or str(request.base_url)).strip().rstrip("/")
    redirect_query = urlencode({
        "customer_id": customer_id,
        "campaign_id": campaign_id,
        "correlation_id": correlation_id,
    })
    redirect_url = f"{base}/api/plivo/answer?{redirect_query}"
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?><Response>'
        f'<Redirect method="POST">{escape(redirect_url, quote=False)}</Redirect>'
        "</Response>"
    )
    return Response(xml, media_type="application/xml")


def _media_path(db, campaign_id: int, correlation_id: str) -> str:
    """Production media path, or the opt-in Gemini Live test path for workspaces/
    campaigns listed in GEMINI_LIVE_TENANT_IDS / GEMINI_LIVE_CAMPAIGN_IDS
    (both empty by default, so every call keeps the production path)."""
    if db is None:
        return "/ws/plivo/media"
    try:
        from app.api.gemini_live import gemini_live_enabled_for

        cur = db.cursor()
        cur.execute(
            "SELECT tenant_id FROM call_logs WHERE correlation_id=%s ORDER BY id DESC LIMIT 1",
            (correlation_id,),
        )
        row = cur.fetchone() or {}
        if gemini_live_enabled_for(row.get("tenant_id"), campaign_id, db):
            return "/ws/plivo/gemini"
    except Exception as exc:  # never let the experiment break a call
        print(f"[Plivo] gemini routing check failed, using production path: {exc}")
    return "/ws/plivo/media"


def _stream_urls(
    request: Request, customer_id: int, campaign_id: int, correlation_id: str, db=None,
) -> tuple[str, str, str]:
    base = (os.getenv("WEBHOOK_BASE_URL") or str(request.base_url)).strip().rstrip("/")
    ws_base = (os.getenv("PLIVO_STREAM_BASE_URL") or base).replace("https://", "wss://").replace("http://", "ws://")
    token = stream_token(customer_id, campaign_id, correlation_id)
    query = urlencode({
        "customer_id": customer_id,
        "campaign_id": campaign_id,
        "correlation_id": correlation_id,
        "token": token,
    })
    stream_url = f"{ws_base}{_media_path(db, campaign_id, correlation_id)}?{query}"
    record_url = f"{base}/api/plivo/recording?correlation_id={correlation_id}"
    stream_status_url = f"{base}/api/plivo/stream-status?correlation_id={correlation_id}"
    return stream_url, record_url, stream_status_url


def _skip_language_prompt() -> bool:
    """Opt-in, reversible testing convenience: skip the English/Tamil DTMF
    menu entirely and go straight into the stream, using whatever language
    is already on the customer record (unchanged fallback to English if
    that's unset -- see `language` resolution in openai_realtime.py). Off by
    default so every other tenant's calls are unaffected; this does
    NOT overwrite any customer's stored language preference."""
    return (os.getenv("SKIP_LANGUAGE_PROMPT") or "").strip().lower() in {"1", "true", "yes", "on"}


@router.api_route("/answer", methods=["GET", "POST"])
async def answer(
    request: Request, customer_id: int, campaign_id: int, correlation_id: str,
    db: pymysql.Connection = Depends(get_db),
) -> Response:
    data = await _signed_form(request, db)
    log = _bind(db, correlation_id, data)
    call_id = str(data.get("CallUUID") or (log or {}).get("provider_call_id") or "")
    base = (os.getenv("WEBHOOK_BASE_URL") or str(request.base_url)).strip().rstrip("/")
    stream_url, record_url, stream_status_url = _stream_urls(
        request, customer_id, campaign_id, correlation_id, db
    )
    if _skip_language_prompt():
        xml = build_answer_xml(stream_url, record_url, stream_status_url)
    else:
        action_query = urlencode({
            "customer_id": customer_id, "campaign_id": campaign_id, "correlation_id": correlation_id,
        })
        action_url = f"{base}/api/plivo/language-select?{action_query}"
        prompt_token = language_prompt_token()
        play_url = f"{base}/api/plivo/language-prompt-v2.wav" + (f"?t={prompt_token}" if prompt_token else "")
        # No provider <Speak>: the DTMF menu is a pre-rendered clip, and OpenAI
        # Realtime owns the single greeting/voice once the stream connects.
        xml = build_language_prompt_xml(action_url, play_url, stream_url, record_url, stream_status_url)
    if log and str(data.get("Machine") or "").lower() == "true" and automatic_machine_hangup_enabled(log["tenant_id"]):
        cur = db.cursor()
        cur.execute("UPDATE call_logs SET conversation_end_reason='voicemail_detected' WHERE id=%s AND tenant_id=%s", (log["id"], log["tenant_id"]))
        db.commit()
        return Response('<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>', media_type="application/xml")
    if call_id:
        call_log_service.update_call_log_status(db, call_id, "in-progress")
    return Response(xml, media_type="application/xml")


@router.post("/language-select")
async def language_select(
    request: Request, customer_id: int, campaign_id: int, correlation_id: str,
    db: pymysql.Connection = Depends(get_db),
) -> Response:
    """Handle the customer's English/Tamil keypress and start the AI stream."""
    data = await _signed_form(request, db)
    log = _bind(db, correlation_id, data)
    call_id = str(data.get("CallUUID") or (log or {}).get("provider_call_id") or "")
    digit = str(data.get("Digits") or "").strip()
    language = {"1": "english", "2": "tamil"}.get(digit)
    if language and log:
        call_log_service.update_selected_language(
            db,
            int(log["id"]),
            int(log["tenant_id"]),
            customer_id,
            language,
        )
    stream_url, record_url, stream_status_url = _stream_urls(
        request, customer_id, campaign_id, correlation_id, db
    )
    xml = build_answer_xml(stream_url, record_url, stream_status_url)
    if call_id:
        call_log_service.update_call_log_status(db, call_id, "in-progress")
    return Response(xml, media_type="application/xml")


@router.post("/ring")
async def ring(
    request: Request, correlation_id: str, db: pymysql.Connection = Depends(get_db),
) -> dict[str, str]:
    data = await _signed_form(request, db)
    log = _bind(db, correlation_id, data)
    call_id = str(data.get("CallUUID") or "")
    key = call_id or str(data.get("RequestUUID") or correlation_id)
    if log and _claim_event(db, "ring", key, log["id"], data):
        call_log_service.update_call_log_status(db, key, "ringing")
    return {"status": "ok"}


@router.post("/hangup")
async def hangup(
    request: Request, correlation_id: str | None = None, db: pymysql.Connection = Depends(get_db),
) -> dict[str, str]:
    data = await _signed_form(request, db)
    # Application-level Plivo hangup URLs have no per-call query string;
    # bind through the signed CallUUID in that case.
    log = _bind(db, correlation_id or "", data)
    call_id = str(data.get("CallUUID") or (log or {}).get("provider_call_id") or "")
    status = map_plivo_status(
        data.get("CallStatus") or data.get("DialStatus") or "completed",
        data.get("HangupCause") or data.get("HangupCauseName"),
    )
    try:
        duration = int(data.get("BillDuration") or data.get("Duration") or 0)
    except (TypeError, ValueError):
        duration = 0
    if log and call_id:
        if str(data.get("Machine") or "").lower() == "true" and automatic_machine_hangup_enabled(log["tenant_id"]):
            cur = db.cursor()
            cur.execute("UPDATE call_logs SET conversation_end_reason='voicemail_detected' WHERE id=%s AND tenant_id=%s", (log["id"], log["tenant_id"]))
            db.commit()
        if log.get("conversation_end_reason") == "carrier_busy_tone":
            status = "busy"
        claimed = _claim_event(db, "hangup", call_id, log["id"], data)
        if claimed:
            await asyncio.to_thread(
                call_log_service.finalize_call_log, db, call_id, status, duration
            )
        # Preserve the signed terminal cause even when the CDR is not ready.
        cause = str(data.get("HangupCauseName") or data.get("HangupCause") or "unknown")[:160]
        db.cursor().execute(
            "UPDATE call_logs SET conversation_end_reason=COALESCE(conversation_end_reason,%s) WHERE id=%s AND tenant_id=%s",
            ("provider_hangup:" + cause, log["id"], log["tenant_id"]),
        )
        db.commit()
        # CDR data may lag the first hangup callback. Retried callbacks are
        # allowed to fill billing fields without repeating CRM side effects.
        try:
            hangup_provider = get_telephony_provider(db, log.get("tenant_id"))
            details = await asyncio.to_thread(hangup_provider.get_call, call_id)
            cursor = db.cursor()
            cursor.execute(
                """UPDATE call_logs SET estimated_telephony_cost_usd=%s,
                   provider_bill_duration_seconds=%s,
                   conversation_end_reason=CASE WHEN conversation_end_reason IS NULL OR conversation_end_reason='provider_hangup:unknown' THEN %s ELSE conversation_end_reason END
                   WHERE id=%s AND tenant_id=%s""",
                (details.cost_usd, details.billed_duration_seconds,
                 "provider_hangup:" + str(data.get("HangupCauseName") or data.get("HangupCause") or details.metadata.get("hangup_cause") or "unknown")[:160],
                 log["id"], log["tenant_id"]),
            )
            db.commit()
        except Exception as exc:
            print(f"[Plivo] CDR not ready call={call_id}: {type(exc).__name__}")
    return {"status": "ok"}


@router.post("/recording")
async def recording(
    request: Request, correlation_id: str, db: pymysql.Connection = Depends(get_db),
) -> dict[str, str]:
    data = await _signed_form(request, db)
    log = _bind(db, correlation_id, data)
    recording_id = str(data.get("RecordingID") or "")
    if log and recording_id and _claim_event(
        db, "recording", recording_id, log["id"], data
    ):
        cursor = db.cursor()
        cursor.execute(
            """UPDATE call_logs SET provider_recording_id=%s, recording_sid=%s,
               recording_status='completed', recording_duration_seconds=%s,
               recording_channels=2 WHERE id=%s""",
            (
                recording_id,
                recording_id,
                int(float(data.get("RecordingDuration") or 0)),
                log["id"],
            ),
        )
        db.commit()
    return {"status": "ok"}


@router.post("/stream-status")
async def stream_status(
    request: Request, correlation_id: str, db: pymysql.Connection = Depends(get_db),
) -> dict[str, str]:
    data = await _signed_form(request, db)
    log = _bind(db, correlation_id, data)
    stream_id = str(data.get("StreamID") or "")
    event = str(data.get("Event") or "unknown").lower()
    if log and stream_id and _claim_event(
        db, f"stream:{event}", f"{stream_id}:{event}", log["id"], data
    ):
        cursor = db.cursor()
        cursor.execute(
            """UPDATE call_logs SET provider_stream_id=%s, stream_sid=%s,
               stream_status=%s,
               failure_reason=CASE WHEN %s IN ('failed','droppedstream')
                 THEN COALESCE(%s,failure_reason) ELSE failure_reason END
               WHERE id=%s""",
            (
                stream_id, stream_id, event, event,
                data.get("StatusReason") or data.get("Error"), log["id"],
            ),
        )
        db.commit()
    return {"status": "ok"}


@router.post("/fallback")
async def fallback(
    request: Request, correlation_id: str | None = None, db: pymysql.Connection = Depends(get_db),
) -> Response:
    """Plivo lands here when it could not reach /answer at all (e.g. a dead
    tunnel at the moment of pickup). Without this, the call_logs row and the
    campaign sheet row would be stuck at a non-terminal status forever,
    blocking this lead from ever being retried and stalling the queue.
    """
    data = await _signed_form(request, db)
    log = _bind(db, correlation_id or "", data)
    call_id = str(data.get("CallUUID") or (log or {}).get("provider_call_id") or "")
    if log and call_id:
        claimed = _claim_event(db, "fallback", call_id, log["id"], data)
        if claimed:
            updated = await asyncio.to_thread(
                call_log_service.finalize_call_log, db, call_id, "failed", 0,
            )
            record = updated or log
            sheet_url = record.get("sheet_url")
            sheet_row = record.get("sheet_row")
            campaign_id = record.get("campaign_id")
            if sheet_url and sheet_row and campaign_id:
                await asyncio.to_thread(
                    call_log_service.update_feedback_and_trigger_next,
                    sheet_url,
                    int(sheet_row),
                    {
                        "status": "failed",
                        "summary": "Call could not be connected (answer webhook unreachable).",
                    },
                    campaign_id,
                )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?><Response>'
        "<Speak>Sorry, the voice assistant is temporarily unavailable. "
        "Our counsellor will call you back.</Speak><Hangup/></Response>"
    )
    return Response(xml, media_type="application/xml")


@router.post("/compliance-webhook")
async def compliance_webhook(
    request: Request, tenant: int | None = None, token: str = "",
    db: pymysql.Connection = Depends(get_db),
) -> dict[str, str]:
    """Plivo calls this when a submitted KYC compliance application is
    approved or rejected (see plivo_provisioning_service.submit_compliance_application).

    Authentication (BUG-006): the Compliance API documents no callback
    signature, so the callback URL we register with Plivo carries a per-tenant
    HMAC token (plivo_provisioning_service.compliance_callback_token). Requests
    without a valid token for the tenant in the URL are refused, and a valid
    token can only ever update that tenant's own application.
    """
    from app.services import plivo_provisioning_service

    if not plivo_provisioning_service.verify_compliance_callback(tenant, token):
        raise HTTPException(status_code=403, detail="Invalid compliance webhook token")

    try:
        payload = await request.json()
    except Exception:
        payload = dict(await request.form())
    plivo_provisioning_service.handle_compliance_webhook(db, payload, tenant_id=tenant)
    return {"status": "ok"}
