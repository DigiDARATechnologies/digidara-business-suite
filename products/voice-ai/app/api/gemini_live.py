"""Call path: Plivo phone audio <-> Google Gemini Live (speech-to-speech).

One model listens, thinks and speaks, so there is no separate transcription
step or text-to-speech voice. 21 Nov 2026: this is the call path for every
workspace whenever a Gemini key is available (gemini_engine.py). The old
path (openai_realtime.py) is kept and used only with VOICE_CALL_ENGINE=openai
or when no Gemini key exists at all.

What this path keeps from production:
- the same signed stream token + active call-log check before accepting audio;
- the same campaign, customer, knowledge base and conversation rules
  (built by openai_realtime's own helpers, so both paths say the same things);
- do-not-call opt-outs written to customers + suppression_list exactly as the
  production path does (compliance-critical);
- the call log: transcript, conversation rows, status/duration, token counts,
  and usage cost (shared_service_usage provider='google', service='gemini_live').

Protocol: Gemini Live API over WebSocket (v1beta BidiGenerateContent), audio in
as 16-bit PCM (sent at Plivo's 8 kHz, which the service resamples), audio out
as 16-bit PCM at 24 kHz, downsampled here to 8 kHz mu-law for the phone line.
The Live API is labelled "preview" by Google.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import struct
import time
from typing import Any, Optional

import websockets
from fastapi import APIRouter, WebSocket

from app.database.db import get_db_connection
from app.services import call_log_service, campaign_service, gemini_engine, gemini_voices, suppression_service
from app.services.audio_utils import pcm2ulaw, ulaw2pcm
from app.services.conversation_service import save_conversation
from app.services.spoken_prices import spoken_prices
from app.services.plivo_stream import (
    checkpoint, clear_audio, media_payload, parse_start, play_audio,
    validate_stream_token, websocket_signature_url,
)
from app.services.telephony.factory import get_telephony_provider

router = APIRouter(tags=["Gemini Live"])

GEMINI_LIVE_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)
DEFAULT_MODEL = "gemini-3.8-live"
DEFAULT_VOICE = "Kore"
SETUP_TIMEOUT_SECONDS = 10.0
# After the goodbye finishes playing, wait this long so the caller hears the
# end of it before the line drops (matches production's trailing grace).
HANGUP_GRACE_SECONDS = 1.5
# Ending is requested but the goodbye never completes: hang up anyway.
HANGUP_MAX_WAIT_SECONDS = 10.0
INACTIVITY_HANGUP_SECONDS = 45.0
PCMU_BYTES_PER_MS = 8  # 8 kHz, 1 byte per sample
CALLER_SAMPLE_RATE = 8000  # Plivo caller audio, as sent to Gemini


# ---------------------------------------------------------------- settings

def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).split("#", 1)[0].strip()


def _id_set(name: str) -> set[int]:
    return {int(x) for x in _env(name).replace(" ", "").split(",") if x.isdigit()}


def gemini_live_enabled_for(tenant_id: Optional[int], campaign_id: Optional[int], db=None) -> bool:
    """On for every workspace whenever a Gemini key is available (see
    app/services/gemini_engine.py for which key). VOICE_CALL_ENGINE=openai
    turns it off except for workspaces/campaigns listed in
    GEMINI_LIVE_TENANT_IDS / GEMINI_LIVE_CAMPAIGN_IDS."""
    if tenant_id is None:
        return False
    if gemini_engine.gemini_engine_on():
        return bool(gemini_key_for_call(db, tenant_id))
    if not gemini_key_for_call(db, tenant_id):
        return False
    return int(tenant_id) in _id_set("GEMINI_LIVE_TENANT_IDS") or (
        campaign_id is not None and int(campaign_id) in _id_set("GEMINI_LIVE_CAMPAIGN_IDS")
    )


def gemini_key_for_call(db, tenant_id: Optional[int]) -> str:
    return gemini_engine.resolve_gemini_key(db, tenant_id)


def gemini_api_key() -> str:
    return gemini_engine.server_gemini_key()


def gemini_live_model() -> str:
    model = _env("GEMINI_LIVE_MODEL", DEFAULT_MODEL)
    return model if model.startswith("models/") else f"models/{model}"


def gemini_live_voice() -> str:
    """GEMINI_LIVE_VOICE, but only ever a female voice (male/unknown -> Kore)."""
    return gemini_voices.female_voice(_env("GEMINI_LIVE_VOICE", DEFAULT_VOICE))


def _int_env(name: str, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(_env(name, str(default)))))
    except ValueError:
        return default


def _choice_env(name: str, default: str, allowed: set[str]) -> str:
    value = _env(name, default).upper()
    return value if value in allowed else default


# USD per million tokens; set from Google's price page for the model in use.
# Left at 0 the call still records tokens, and cost shows as 0.
def _rate(name: str) -> float:
    try:
        return float(_env(name, "0"))
    except ValueError:
        return 0.0


def estimate_gemini_cost_usd(usage: dict[str, int]) -> float:
    return round(
        usage.get("input_audio", 0) * _rate("GEMINI_LIVE_AUDIO_INPUT_USD_PER_M") / 1e6
        + usage.get("input_text", 0) * _rate("GEMINI_LIVE_TEXT_INPUT_USD_PER_M") / 1e6
        + usage.get("output_audio", 0) * _rate("GEMINI_LIVE_AUDIO_OUTPUT_USD_PER_M") / 1e6
        + usage.get("output_text", 0) * _rate("GEMINI_LIVE_TEXT_OUTPUT_USD_PER_M") / 1e6,
        6,
    )


# ---------------------------------------------------------------- protocol

END_CALL_TOOL = {
    "name": "end_call",
    "description": (
        "Call this when it is clear the customer wants the phone call to end now: a goodbye, "
        "asking you to hang up, saying they are not interested, or asking not to be called. "
        "Do not call it for a thank-you, a question, unclear speech or silence. After calling "
        "it, say one short, polite goodbye in the customer's language."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {"reason": {"type": "STRING", "description": "Why the call is ending."}},
        "required": ["reason"],
    },
}

GEMINI_SPEAKING_RULES = (
    "You are on a live phone call. Speak naturally and briefly: one or two short sentences per "
    "reply, then let the customer talk. Speak Tamil unless the customer clearly asks for English. "
    "Never read out lists, links or long numbers digit by digit unless asked. If you could not "
    "hear the customer clearly, ask them to repeat in one short sentence. "
    "You are a woman: from the first word to the last, speak as the same warm female "
    "representative in the same voice. Never switch to a male voice, never imitate another "
    "person's voice, and keep your own voice even when repeating what someone else said. "
    "PRICES: say every price in English number words exactly as written in the knowledge, "
    "for example 'forty-five thousand rupees', even in a Tamil sentence. Say it slowly and "
    "clearly in its own short sentence, one price at a time. Never say a currency symbol, "
    "commas, '/-' or the digits one by one. If the caller asks the price again, repeat the "
    "same words more slowly."
)

# On the production path these rules reach the model with EVERY reply
# (openai_realtime._validated_turn_instruction). Gemini Live takes
# instructions once, at setup, so the same rules are given up front here.
# 21 Nov 2026: without them the first test calls connected fast but did not
# answer the caller's questions properly.
GEMINI_ANSWER_RULES = "\n".join((
    "HOW TO ANSWER EVERY TURN:",
    "- First work out exactly what the caller just asked. Answer that question in your first "
    "sentence, using the COMPLETE BUSINESS KNOWLEDGE above. Only then, if useful, add one short "
    "follow-up question.",
    "- The knowledge above is the approved truth for this business. Never say you don't have "
    "information that appears there. Never invent prices, dates, addresses or offers that are "
    "not there; for something truly not covered, say the team will confirm it, once.",
    "- Do not go back to the sales script or the opening pitch while a question is unanswered.",
    "- If the caller asks several things, answer each part briefly, in order.",
    "- The caller's latest words are authoritative. If they correct a number, date or name, use "
    "their version exactly. If unsure what they said, ask one short confirmation.",
    "- Never repeat a question they already answered or an answer you already gave, unless asked.",
    "- Never speak internal words like knowledge base, prompt, instructions or retrieval.",
    "- When their needs are collected, recap once, say the real next step, and ask if anything "
    "else is needed. If they say no or goodbye, call end_call and say one short goodbye.",
))


def input_transcription_config() -> dict:
    """Optional language hint for the caller's transcription, e.g.
    GEMINI_LIVE_INPUT_LANGUAGE_CODES=ta,en. Unset (default) = Gemini's
    automatic language detection, as before. The API documents languageCodes
    on AudioTranscriptionConfig but does not confirm the native-audio models
    honour it, so it stays opt-in until checked on a live call."""
    codes = [c for c in _env("GEMINI_LIVE_INPUT_LANGUAGE_CODES").replace(" ", "").split(",") if c]
    return {"languageCodes": codes} if codes else {}


def build_setup_message(instructions: str, *, model: str, voice: str) -> dict:
    """The first message on the Live socket (see module docstring)."""
    generation_config: dict[str, Any] = {
        "responseModalities": ["AUDIO"],
        # Always set, always female: without a voice the model picks its own.
        "speechConfig": {
            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": gemini_voices.female_voice(voice)}},
        },
    }
    return {
        "setup": {
            "model": model,
            "generationConfig": generation_config,
            "systemInstruction": {"parts": [{"text": instructions}]},
            "tools": [{"functionDeclarations": [END_CALL_TOOL]}],
            "realtimeInputConfig": {
                "automaticActivityDetection": {
                    # LOW start sensitivity: the AI's own voice leaking back
                    # down a phone line should not count as the caller talking.
                    "startOfSpeechSensitivity": _choice_env(
                        "GEMINI_LIVE_START_SENSITIVITY", "START_SENSITIVITY_LOW",
                        {"START_SENSITIVITY_LOW", "START_SENSITIVITY_HIGH"},
                    ),
                    "endOfSpeechSensitivity": _choice_env(
                        "GEMINI_LIVE_END_SENSITIVITY", "END_SENSITIVITY_HIGH",
                        {"END_SENSITIVITY_LOW", "END_SENSITIVITY_HIGH"},
                    ),
                    "prefixPaddingMs": _int_env("GEMINI_LIVE_PREFIX_PADDING_MS", 200, 20, 1000),
                    "silenceDurationMs": _int_env("GEMINI_LIVE_SILENCE_MS", 600, 300, 2000),
                },
            },
            "inputAudioTranscription": input_transcription_config(),
            "outputAudioTranscription": {},
        }
    }


def audio_input_message(mulaw: bytes) -> dict:
    """Plivo's 8 kHz mu-law -> 16-bit PCM at 8 kHz (the service resamples)."""
    return {
        "realtimeInput": {
            "audio": {"data": base64.b64encode(ulaw2pcm(mulaw)).decode("ascii"), "mimeType": "audio/pcm;rate=8000"},
        }
    }


def speak_first_message(text: str) -> dict:
    return {"clientContent": {"turns": [{"role": "user", "parts": [{"text": text}]}], "turnComplete": True}}


def tool_response_message(call_id: str, name: str, result: str) -> dict:
    return {"toolResponse": {"functionResponses": [{"id": call_id, "name": name, "response": {"result": result}}]}}


class TranscriptAssembler:
    """Builds the call transcript from Gemini's transcription stream.

    Gemini sends the caller's transcription (inputTranscription) "independently
    of the other server messages" with "no guaranteed ordering" (Live API
    reference), so the end of what the caller said can arrive AFTER the
    model's turnComplete. Saving the caller's line at turnComplete cut those
    words off and glued them onto the start of the caller's NEXT line.

    A finished turn is therefore held, and caller words arriving while it is
    held are placed by the best signal available:
    1. the chunk's startOffset (where in the caller audio it was spoken):
       before the turn finished -> late words of the held turn; after -> new;
    2. otherwise a server voiceActivity ACTIVITY_START (caller began a new
       sentence) closes the held turn at once;
    3. otherwise the held turn is saved after a short grace period.
    """

    def __init__(self, grace_seconds: float) -> None:
        self.grace_seconds = grace_seconds
        self.user_text = ""
        self.assistant_text = ""
        self._pending_assistant: Optional[str] = None
        self._pending_deadline = 0.0
        self._pending_cut: Optional[float] = None
        self._offsets_seen = False

    def add_user(self, text: str, start_offset: Optional[float] = None) -> list[tuple[str, str]]:
        """Adds caller words; returns the held turn's lines if these words
        are proven to start a new turn (spoken after the held turn ended)."""
        lines: list[tuple[str, str]] = []
        if start_offset is not None:
            self._offsets_seen = True
            if self._pending_cut is not None and start_offset >= self._pending_cut:
                lines = self._flush_pending()
        self.user_text += text or ""
        return lines

    def add_assistant(self, text: str) -> None:
        self.assistant_text += text or ""

    def caller_started_speaking(self) -> list[tuple[str, str]]:
        """Server voiceActivity ACTIVITY_START. Offsets, when the model sends
        them, are more exact (a late tail can still arrive after this)."""
        return [] if self._offsets_seen else self._flush_pending()

    def turn_complete(self, now: float, caller_audio_seconds: Optional[float] = None) -> list[tuple[str, str]]:
        """Holds this turn; returns the previous held turn's lines, if any."""
        lines = self._flush_pending()
        self._pending_assistant, self.assistant_text = self.assistant_text, ""
        self._pending_deadline = now + self.grace_seconds
        self._pending_cut = caller_audio_seconds
        return lines

    def due(self, now: float) -> list[tuple[str, str]]:
        """The held turn's lines once its grace period is over."""
        if self._pending_assistant is not None and now >= self._pending_deadline:
            return self._flush_pending()
        return []

    def flush_all(self) -> list[tuple[str, str]]:
        """Everything still unsaved, in order (call ending)."""
        lines = self._flush_pending()
        lines += self._lines(self.user_text, self.assistant_text)
        self.user_text = self.assistant_text = ""
        return lines

    def _flush_pending(self) -> list[tuple[str, str]]:
        if self._pending_assistant is None:
            return []
        lines = self._lines(self.user_text, self._pending_assistant)
        self.user_text, self._pending_assistant, self._pending_cut = "", None, None
        return lines

    @staticmethod
    def _lines(user: str, assistant: str) -> list[tuple[str, str]]:
        return [(who, text.strip()) for who, text in (("user", user), ("assistant", assistant)) if text.strip()]


def duration_seconds(value: Any) -> Optional[float]:
    """Protobuf Duration as JSON ("1.250s") or {"seconds", "nanos"} -> seconds."""
    try:
        if isinstance(value, str) and value.endswith("s"):
            return float(value[:-1])
        if isinstance(value, dict):
            return float(value.get("seconds") or 0) + float(value.get("nanos") or 0) / 1e9
    except (TypeError, ValueError):
        pass
    return None


def transcript_grace_seconds() -> float:
    return _int_env("GEMINI_LIVE_TRANSCRIPT_GRACE_MS", 1000, 0, 5000) / 1000


GEMINI_OUTPUT_RATE = 24000  # Gemini Live's documented audio output rate


def pcm_rate(mime_type: str | None, default: int = GEMINI_OUTPUT_RATE) -> int:
    """'audio/pcm;rate=24000' -> 24000. The caller must hear the voice at its
    real pitch: converting audio at the wrong rate makes a female voice sound
    deep and male, so the rate Gemini reports is used, not assumed."""
    match = re.search(r"rate=(\d+)", mime_type or "")
    rate = int(match.group(1)) if match else default
    return rate if 8000 <= rate <= 48000 else default


class Downsampler24kTo8k:
    """16-bit PCM -> 8 kHz for the phone. Each output sample averages the
    input samples it covers (a simple low-pass, so high frequencies don't fold
    back as hiss). Position carries over between chunks so nothing is dropped
    and the pitch stays exact for any input rate (24 kHz normally)."""

    def __init__(self) -> None:
        self._carry: tuple[int, ...] = ()
        self._rate = GEMINI_OUTPUT_RATE
        self._pos = 0.0

    def feed(self, pcm: bytes, rate: int = GEMINI_OUTPUT_RATE) -> bytes:
        if rate != self._rate:
            self._carry, self._pos, self._rate = (), 0.0, rate
        count = len(pcm) // 2
        samples = self._carry + struct.unpack(f"<{count}h", pcm[: count * 2])
        if rate == 8000:
            self._carry = ()
            return struct.pack(f"<{len(samples)}h", *samples)
        step = rate / 8000
        out = []
        pos = self._pos
        while pos + step <= len(samples):
            start, end = int(pos), max(int(pos + step), int(pos) + 1)
            group = samples[start:end]
            out.append(int(sum(group) / len(group)))
            pos += step
        keep = int(pos)
        self._carry = samples[keep:]
        self._pos = pos - keep
        return struct.pack(f"<{len(out)}h", *out)


def usage_from_metadata(meta: dict) -> dict[str, int]:
    """Gemini usageMetadata -> the token buckets call_logs already has."""
    usage = {"input_audio": 0, "input_text": 0, "output_audio": 0, "output_text": 0}

    def add(details: Any, audio_key: str, text_key: str) -> int:
        seen = 0
        for item in details or []:
            n = int(item.get("tokenCount") or item.get("token_count") or 0)
            modality = str(item.get("modality") or "").upper()
            usage[audio_key if modality == "AUDIO" else text_key] += n
            seen += n
        return seen

    if not add(meta.get("promptTokensDetails"), "input_audio", "input_text"):
        usage["input_text"] += int(meta.get("promptTokenCount") or 0)
    if not add(meta.get("responseTokensDetails"), "output_audio", "output_text"):
        usage["output_audio"] += int(meta.get("responseTokenCount") or 0)
    return usage


# ---------------------------------------------------------------- the call

def _validate_context(customer_id: int, campaign_id: int, correlation_id: str) -> Optional[int]:
    """Same checks as the production path: recent, active, Plivo call log."""
    db = get_db_connection()
    try:
        cur = db.cursor()
        cur.execute(
            """SELECT id,tenant_id FROM call_logs
               WHERE correlation_id=%s AND customer_id=%s AND campaign_id=%s
                 AND provider='plivo'
                 AND COALESCE(call_status,status) IN ('queued','initiated','ringing','in-progress')
                 AND created_at >= NOW() - INTERVAL 30 MINUTE
               ORDER BY id DESC LIMIT 1""",
            (correlation_id, customer_id, campaign_id),
        )
        row = cur.fetchone()
        return int(row["tenant_id"]) if row and row.get("tenant_id") else None
    finally:
        db.close()


def _build_instructions(db, customer: dict, campaign_id: int, correlation_id: str) -> tuple[str, str]:
    """Same knowledge and rules as production (via its own helpers) + phone rules."""
    from app.api import openai_realtime as rt

    language = "tamil"
    tenant_id = int(customer["tenant_id"])
    cur = db.cursor()
    cur.execute("SELECT name FROM tenants WHERE id=%s", (tenant_id,))
    tenant_name = (cur.fetchone() or {}).get("name") or "the business"
    campaign = campaign_service.get_campaign_by_id(db, campaign_id, tenant_id) or {}
    cur.execute(
        """SELECT r.business_name,r.greeting,r.allowed_languages FROM call_logs l
           JOIN receptionists r ON r.id=l.receptionist_id AND r.tenant_id=l.tenant_id
           WHERE l.correlation_id=%s AND l.tenant_id=%s""",
        (correlation_id, tenant_id),
    )
    receptionist = cur.fetchone() or {}
    tenant_name = receptionist.get("business_name") or tenant_name
    memory = rt.build_memory_context(rt.get_memory(db, int(customer["id"])))
    # Gemini Live has a 128k context and no per-question knowledge lookup here,
    # so it gets the whole knowledge base (production caps it at 16k tokens
    # and looks the rest up per question).
    full = rt.get_full_knowledge(
        "ta", tenant_id=tenant_id, db=db, campaign_id=campaign_id,
        max_tokens=_int_env("GEMINI_LIVE_KNOWLEDGE_MAX_TOKENS", 60000, 0, 100000),
    )
    knowledge = rt.speakable_links(
        full if full is not None
        else rt.get_core_facts("ta", tenant_id=tenant_id, db=db, campaign_id=campaign_id)
    )
    print(f"[GeminiLive] knowledge | {'full knowledge base' if full is not None else 'overview only (too large)'} "
          f"chars={len(knowledge)}")
    instructions = rt._instructions(customer, campaign, language, memory, knowledge, tenant_name)
    instructions += "\n\n" + rt.build_language_guardrail(
        rt.normalize_allowed_languages(receptionist.get("allowed_languages"))
    )
    instructions += "\n\n" + rt.CALLBACK_GUARDRAIL + "\n\n" + rt.build_call_repair_policy()
    if not receptionist:
        instructions += "\n" + rt.OUTBOUND_NUMBER_GUARDRAIL
    instructions += "\n\n" + GEMINI_SPEAKING_RULES
    instructions += "\n\n" + GEMINI_ANSWER_RULES
    instructions += "\n" + rt.NO_CHECK_PROMISE_RULE
    instructions += "\n" + rt.tamil_register_instruction("")
    greeting =rt._greeting_instruction(
        customer, language, tenant_name, str(receptionist.get("greeting") or "").strip(), campaign,
    )
    # Gemini speaks this text directly: prices must already be in spoken words.
    return spoken_prices(instructions), spoken_prices(greeting)


def record_opt_out(db, *, tenant_id: int, customer_id: int, phone: str, call_sid: str) -> None:
    """Identical writes to the production path's do-not-call handling."""
    cur = db.cursor()
    cur.execute(
        """UPDATE call_logs SET conversation_end_reason='customer_do_not_call' WHERE call_sid=%s""",
        (call_sid,),
    )
    cur.execute(
        """UPDATE customers SET do_not_call=TRUE, is_active=FALSE, customer_status='do_not_call'
           WHERE id=%s""",
        (customer_id,),
    )
    digits = re.sub(r"\D+", "", phone or "")
    if digits:
        cur.execute(
            """INSERT INTO suppression_list (tenant_id,phone_hash,reason,source)
               VALUES (%s,%s,'customer_opt_out','gemini_live')
               ON DUPLICATE KEY UPDATE reason=VALUES(reason),source=VALUES(source)""",
            (tenant_id, suppression_service.suppression_hash(digits)),
        )
    db.commit()


@router.websocket("/ws/plivo/gemini")
async def gemini_live_call(
    websocket: WebSocket, customer_id: int, campaign_id: int, correlation_id: str, token: str,
):
    from app.api import openai_realtime as rt
    from app.services.conversation_policy_service import is_do_not_call_intent
    from app.services.shared_usage_service import record_shared_service_usage

    if not validate_stream_token(token, customer_id, campaign_id, correlation_id):
        await websocket.close(code=1008, reason="Invalid stream token")
        return
    tenant_id = await asyncio.to_thread(_validate_context, customer_id, campaign_id, correlation_id)
    if tenant_id is None:
        await websocket.close(code=1008, reason="Invalid or expired stream context")
        return
    # Same Plivo V3 signature check as the production path (on by default).
    if _env("PLIVO_VALIDATE_WEBSOCKET_SIGNATURES", "true").lower() in {"1", "true", "yes", "on"}:
        base = _env("PLIVO_STREAM_BASE_URL").rstrip("/")
        signed_url = websocket_signature_url(base, websocket.url.path, websocket.url.query) if base else str(websocket.url)
        sig_db = get_db_connection()
        try:
            provider = get_telephony_provider(sig_db, tenant_id)
        finally:
            sig_db.close()
        if not provider.validate_callback(
            method="GET", url=signed_url,
            nonce=websocket.headers.get("X-Plivo-Signature-V3-Nonce", ""),
            signature=websocket.headers.get("X-Plivo-Signature-V3", ""),
            params=dict(websocket.query_params),
        ):
            await websocket.close(code=1008, reason="Invalid Plivo V3 signature")
            return
    db = get_db_connection()
    api_key = gemini_key_for_call(db, tenant_id)
    if not api_key:
        db.close()
        await websocket.close(code=1011, reason="No Gemini key for this workspace")
        return
    await websocket.accept()
    started_at = time.monotonic()
    customer = rt._load_stream_customer(db, customer_id, tenant_id)
    if not customer or not customer.get("tenant_id"):
        db.close()
        await websocket.close(code=1008, reason="Customer context is unavailable")
        return
    customer = {**customer, "id": customer_id}
    instructions, greeting = _build_instructions(db, customer, campaign_id, correlation_id)
    model, voice = gemini_live_model(), gemini_live_voice()
    print(f"[GeminiLive] call starting | model={model} voice={voice} tenant={tenant_id} "
          f"instructions_chars={len(instructions)}")

    state: dict[str, Any] = {
        "call_sid": None, "stream_sid": None, "ending": False, "end_reason": None,
        "ending_since": None, "hangup_done": False, "audio_sent_bytes": 0,
        "first_audio_at": None, "last_caller_activity": time.monotonic(),
        "greeted": False, "caller_audio_samples": 0,
    }
    usage = {"input_audio": 0, "input_text": 0, "output_audio": 0, "output_text": 0}
    transcript: list[str] = []
    lines_in = TranscriptAssembler(transcript_grace_seconds())
    downsampler = Downsampler24kTo8k()

    def save_line(speaker: str, text: str) -> None:
        text = text.strip()
        if not text:
            return
        transcript.append(f"{speaker}: {text}")
        if state["call_sid"]:
            try:
                save_conversation(db, customer_id, speaker, text, call_sid=state["call_sid"])
            except Exception as exc:
                print(f"[GeminiLive] conversation save failed: {exc}")

    def save_lines(lines: list[tuple[str, str]]) -> None:
        for speaker, text in lines:
            save_line(speaker, text)
            # Checked on the caller's complete line, late words included.
            if speaker == "user" and state["call_sid"] and is_do_not_call_intent(text):
                record_opt_out(db, tenant_id=tenant_id, customer_id=customer_id,
                               phone=str(customer.get("phone") or ""), call_sid=state["call_sid"])

    async def save_held_turn() -> None:
        await asyncio.sleep(lines_in.grace_seconds)
        save_lines(lines_in.due(time.monotonic()))

    async def hang_up(reason: str) -> None:
        if state["hangup_done"] or not state["call_sid"]:
            return
        state["hangup_done"] = True
        try:
            cur = db.cursor()
            cur.execute(
                "UPDATE call_logs SET conversation_end_reason=COALESCE(conversation_end_reason,%s) WHERE call_sid=%s",
                (reason, state["call_sid"]),
            )
            db.commit()
            await asyncio.to_thread(
                get_telephony_provider(db, tenant_id).terminate_call,
                call_id=state["call_sid"], request_id=None,
            )
            print(f"[GeminiLive] hung up | call={state['call_sid']} reason={reason}")
        except Exception as exc:
            print(f"[GeminiLive] hangup failed | call={state['call_sid']} error={type(exc).__name__}")

    async def hang_up_after_playback(reason: str) -> None:
        # Phone audio is sent faster than it plays; wait for what was sent to finish.
        played_for = time.monotonic() - (state["first_audio_at"] or time.monotonic())
        remaining = state["audio_sent_bytes"] / PCMU_BYTES_PER_MS / 1000 - played_for
        await asyncio.sleep(max(0.0, min(remaining, HANGUP_MAX_WAIT_SECONDS)) + HANGUP_GRACE_SECONDS)
        await hang_up(reason)

    url = f"{GEMINI_LIVE_URL}?key={api_key}"
    try:
        async with websockets.connect(url, max_size=None, open_timeout=12, ping_interval=20, ping_timeout=20) as gemini:
            await gemini.send(json.dumps(build_setup_message(instructions, model=model, voice=voice)))
            first = json.loads(await asyncio.wait_for(gemini.recv(), timeout=SETUP_TIMEOUT_SECONDS))
            if "setupComplete" not in first:
                print(f"[GeminiLive] setup rejected: {str(first)[:300]}")
                await websocket.close(code=1011, reason="Gemini setup failed")
                return
            print(f"[GeminiLive] setup complete in {time.monotonic() - started_at:.2f}s")

            async def from_plivo() -> None:
                async for raw in websocket.iter_text():
                    event = json.loads(raw)
                    kind = event.get("event")
                    if kind == "start":
                        state["call_sid"], state["stream_sid"] = parse_start(event)
                        if state["call_sid"] and state["stream_sid"]:
                            cur = db.cursor()
                            cur.execute(
                                """UPDATE call_logs SET provider_call_id=%s,call_sid=%s,
                                   provider_stream_id=%s,stream_sid=%s
                                   WHERE correlation_id=%s
                                     AND (provider_stream_id IS NULL OR provider_stream_id=%s)""",
                                (state["call_sid"], state["call_sid"], state["stream_sid"],
                                 state["stream_sid"], correlation_id, state["stream_sid"]),
                            )
                            db.commit()
                        if not state["greeted"]:
                            state["greeted"] = True
                            await gemini.send(json.dumps(speak_first_message(greeting)))
                    elif kind == "media":
                        payload = media_payload(event)
                        if payload:
                            mulaw = base64.b64decode(payload)
                            state["caller_audio_samples"] += len(mulaw)  # 1 byte per 8 kHz sample
                            await gemini.send(json.dumps(audio_input_message(mulaw)))
                    elif kind == "stop":
                        return

            async def from_gemini() -> None:
                async for raw in gemini:
                    msg = json.loads(raw)
                    if "usageMetadata" in msg:
                        for key, value in usage_from_metadata(msg["usageMetadata"]).items():
                            usage[key] += value
                    if "toolCall" in msg:
                        for call in msg["toolCall"].get("functionCalls") or []:
                            if call.get("name") == "end_call":
                                state["ending"] = True
                                state["ending_since"] = time.monotonic()
                                state["end_reason"] = (call.get("args") or {}).get("reason") or "customer_end_request"
                                await gemini.send(json.dumps(tool_response_message(
                                    call.get("id", ""), "end_call", "ok: say one short goodbye now",
                                )))
                    if "goAway" in msg:
                        print(f"[GeminiLive] server goAway: {msg['goAway']}")
                    if (msg.get("voiceActivity") or {}).get("type") == "ACTIVITY_START":
                        save_lines(lines_in.caller_started_speaking())
                    content = msg.get("serverContent")
                    if not content:
                        continue
                    if content.get("inputTranscription"):
                        heard = content["inputTranscription"]
                        save_lines(lines_in.add_user(
                            heard.get("text") or "", duration_seconds(heard.get("startOffset")),
                        ))
                        state["last_caller_activity"] = time.monotonic()
                    if content.get("outputTranscription"):
                        lines_in.add_assistant(content["outputTranscription"].get("text") or "")
                    if content.get("interrupted") and state["stream_sid"]:
                        await websocket.send_json(clear_audio(state["stream_sid"]))
                        state["audio_sent_bytes"] = 0
                        state["first_audio_at"] = None
                    for part in (content.get("modelTurn") or {}).get("parts") or []:
                        inline = part.get("inlineData") or {}
                        data = inline.get("data")
                        if not data or not state["stream_sid"]:
                            continue
                        mulaw = pcm2ulaw(downsampler.feed(
                            base64.b64decode(data), pcm_rate(inline.get("mimeType"))))
                        if not mulaw:
                            continue
                        if state["first_audio_at"] is None:
                            state["first_audio_at"] = time.monotonic()
                        await websocket.send_json(play_audio(base64.b64encode(mulaw).decode("ascii")))
                        state["audio_sent_bytes"] += len(mulaw)
                    if content.get("turnComplete"):
                        save_lines(lines_in.turn_complete(
                            time.monotonic(), state["caller_audio_samples"] / CALLER_SAMPLE_RATE,
                        ))
                        asyncio.create_task(save_held_turn())
                        if state["stream_sid"]:
                            await websocket.send_json(checkpoint(state["stream_sid"], f"gemini_turn_{len(transcript)}"))
                        if state["ending"]:
                            asyncio.create_task(hang_up_after_playback("customer_end_request"))

            async def watchdog() -> None:
                while not state["hangup_done"]:
                    await asyncio.sleep(1)
                    now = time.monotonic()
                    if state["ending"] and state["ending_since"] and now - state["ending_since"] > HANGUP_MAX_WAIT_SECONDS:
                        await hang_up("customer_end_request")
                    elif state["greeted"] and now - state["last_caller_activity"] > INACTIVITY_HANGUP_SECONDS:
                        await hang_up("inactivity_timeout")

            tasks = [asyncio.create_task(t()) for t in (from_plivo, from_gemini, watchdog)]
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in pending:
                task.cancel()
            for task in done:
                if task.exception():
                    print(f"[GeminiLive] task ended with error: {task.exception()!r}")
    except Exception as exc:
        print(f"[GeminiLive] call error: {type(exc).__name__}: {exc}")
    finally:
        try:
            save_lines(lines_in.flush_all())
        except Exception as exc:
            print(f"[GeminiLive] final transcript save failed: {type(exc).__name__}: {exc}")
        await asyncio.to_thread(_finalize, state["call_sid"], customer_id, tenant_id, model, voice,
                                transcript, usage, int(time.monotonic() - started_at), record_shared_service_usage)
        db.close()


def _finalize(call_sid, customer_id, tenant_id, model, voice, transcript, usage, duration, record_usage) -> None:
    if not call_sid:
        return
    conn = get_db_connection()
    try:
        call_log_service.finalize_call_log(
            conn=conn, call_sid=call_sid, status="completed", duration=duration,
            transcript="\n".join(transcript), customer_id=customer_id,
        )
        cost = estimate_gemini_cost_usd(usage)
        cur = conn.cursor()
        cur.execute(
            "UPDATE call_logs SET call_path='gemini_live', language='tamil', voice_provider='gemini', "
            "stt_provider='gemini', llm_provider='gemini', tts_provider='gemini', realtime_model=%s, "
            "realtime_voice=%s, input_audio_tokens=%s, output_audio_tokens=%s, input_text_tokens=%s, "
            "output_text_tokens=%s WHERE call_sid=%s",
            (model.replace("models/", ""), voice, usage["input_audio"], usage["output_audio"],
             usage["input_text"], usage["output_text"], call_sid),
        )
        cur.execute("SELECT id FROM call_logs WHERE call_sid=%s ORDER BY id DESC LIMIT 1", (call_sid,))
        row = cur.fetchone()
        conn.commit()
        if row:
            record_usage(
                conn, tenant_id=tenant_id, provider="google", service="gemini_live", operation="call",
                quantity=sum(usage.values()), unit="token", estimated_cost_usd=cost,
                resource_type="call_log", resource_id=str(row["id"]),
            )
        print(f"[GeminiLive] call finalized | call={call_sid} duration={duration}s usage={usage} cost_usd={cost}")
    except Exception as exc:
        print(f"[GeminiLive] finalize failed | call={call_sid} error={exc}")
    finally:
        conn.close()
