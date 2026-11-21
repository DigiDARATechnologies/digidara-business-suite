"""Pre-open the OpenAI Realtime WebSocket connection while a call is still
ringing, so the connect + session-negotiation cost that would otherwise run
serially after the customer answers instead overlaps with Plivo's own
ring/answer time.

Confirmed live (2026-08-28, both a local dev machine and a real deployed
server): this connect step alone takes ~1.9-2.1s, the same order of
magnitude in both places -- it's inherent to OpenAI's own connection
protocol, not a network-path problem, so the only way to remove it from
the customer-perceived timeline is to do it earlier, not faster.

`prewarm()` is called from wherever the outbound call is actually placed
(a synchronous, thread-pool-executed request handler -- it has no running
event loop of its own, hence the explicit `bind_event_loop()` handoff from
the app's startup event). The Plivo media-stream WebSocket handler in
`openai_realtime.py` then calls `claim()` with the same `correlation_id`
instead of always connecting fresh, falling back to a normal connect if
nothing was pre-warmed (inbound calls, a prewarm that failed, or a call
answered so fast the connection isn't ready -- `claim()` returns `None` in
every one of those cases rather than blocking).

Greeting pre-synthesis (added 2026-08-29): the connect step above is only
part of the customer-perceived silence -- generating the greeting reply and
synthesizing it through Sarvam adds another ~2s, and that has always run
live, after the customer already answered. `prewarm()` now ALSO opens a
second, throwaway OpenAI connection during the same ring window, asks it
for the greeting turn, and streams that text into a Sarvam session the same
way the live call bridge would -- but instead of playing the audio to a
Plivo stream that doesn't exist yet, it just buffers the raw chunks.
`claim_greeting()` hands that buffered (text, audio_chunks) pair to the
live handler once the customer actually answers, which plays it back
immediately instead of generating it live. This is deliberately a SEPARATE
connection from the one `claim()` hands back -- the live handler still
builds and sends its own full, correct session.update on ITS connection
exactly as before; this module never needs to replicate that (transcription
config, turn detection, tools, ...) for a one-shot greeting that gets
thrown away as soon as its text is known. Text-only Tamil+Sarvam only
(matches the live call's actual configuration) -- when Sarvam TTS isn't
enabled, `claim_greeting()` simply has nothing to hand back and the live
path generates the greeting live, exactly as it always has.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any, Dict, List, Optional

import websockets

from app.database.db import get_db_connection
from app.services.conversation_policy_service import build_greeting_instruction
from app.services.sarvam_tts_service import (
    SarvamSpeechSession,
    extract_complete_sentences,
    resolve_sarvam_speaker,
    sarvam_tts_enabled,
)
from app.services.google_tts_service import GoogleSpeechSession, google_tts_enabled
from app.services.elevenlabs_tts_service import (
    ElevenLabsSpeechSession,
    elevenlabs_tts_enabled,
)
from app.services.tamil_conversation_service import resolve_realtime_model
from app.services.tenant_credentials_service import resolve_openai_api_key

# Generous upper bound on how long a customer might take to answer. Well
# past this, holding the connection open serves no purpose -- close it
# rather than leak an unused Realtime session.
CLAIM_TIMEOUT_SECONDS = 45.0

# Default bound for claim_greeting()'s wait below. Measured directly (not
# guessed): synthesizing a real DigiDARA greeting line took 2.75s on
# "ritu" vs. 3.24s on "tanya" -- a real per-voice difference, confirmed
# live in call 120 where a fast-answered call outran a still-in-progress
# "tanya" greeting, reintroducing several seconds of dead air. A voice
# known to run this close to the default bound gets a wider one here
# instead, so it has a real chance to finish and still play instantly
# rather than timing out into the (slower) full-live-generation fallback.
_DEFAULT_GREETING_CLAIM_TIMEOUT_SECONDS = 3.0
_GREETING_CLAIM_TIMEOUT_OVERRIDES_SECONDS = {
    "tanya": 4.5,
}


def _greeting_claim_timeout_seconds() -> float:
    return _GREETING_CLAIM_TIMEOUT_OVERRIDES_SECONDS.get(
        resolve_sarvam_speaker(), _DEFAULT_GREETING_CLAIM_TIMEOUT_SECONDS
    )

_main_loop: Optional[asyncio.AbstractEventLoop] = None
_pending: Dict[str, Any] = {}


class PrewarmedGreeting:
    """Result of pre-generating one call's greeting during ring time."""

    def __init__(self) -> None:
        self.ready = asyncio.Event()
        self.text: str = ""
        self.audio_chunks: List[bytes] = []
        self.ok = False


_pending_greetings: Dict[str, PrewarmedGreeting] = {}


def _record_background_usage(
    tenant_id: int, correlation_id: str, provider: str, service: str,
    operation: str, result: str,
) -> None:
    """Write aggregate prewarm metering without retaining caller data."""
    db = None
    try:
        from app.services.shared_usage_service import record_shared_service_usage

        db = get_db_connection()
        record_shared_service_usage(
            db, tenant_id=tenant_id, provider=provider, service=service,
            operation=operation, quantity=1, unit="request",
            resource_type="call_correlation",
            resource_id=hashlib.sha256(correlation_id.encode("utf-8")).hexdigest(),
            result=result,
        )
    except Exception as exc:
        print(f"[RealtimePrewarm][Usage] unable to record {provider} usage: {type(exc).__name__}")
    finally:
        if db is not None:
            db.close()


def bind_event_loop(loop: asyncio.AbstractEventLoop) -> None:
    """Call once from the app's startup event, on the loop FastAPI runs on."""
    global _main_loop
    _main_loop = loop


async def _connect(url: str, headers: dict) -> Any:
    return await websockets.connect(
        url,
        additional_headers=headers,
        max_size=None,
        open_timeout=12,
        ping_interval=20,
        ping_timeout=20,
    )


async def _prewarm_and_expire(
    correlation_id: str, tenant_id: int, url: str, headers: dict,
) -> None:
    try:
        connection = await _connect(url, headers)
    except Exception as exc:
        await asyncio.to_thread(
            _record_background_usage, tenant_id, correlation_id,
            "openai", "realtime", "prewarm_connect", "failure",
        )
        print(f"[RealtimePrewarm] connect failed for {correlation_id}: {exc}")
        return
    await asyncio.to_thread(
        _record_background_usage, tenant_id, correlation_id,
        "openai", "realtime", "prewarm_connect", "success",
    )
    _pending[correlation_id] = connection
    await asyncio.sleep(CLAIM_TIMEOUT_SECONDS)
    if _pending.get(correlation_id) is connection:
        _pending.pop(correlation_id, None)
        try:
            await connection.close()
        except Exception:
            pass


def _load_greeting_context(customer_id: int, campaign_id: int, tenant_id: int) -> Optional[dict]:
    """Sync DB reads for the greeting -- run via asyncio.to_thread, with its
    own fresh connection since the request-scoped one that started this
    background task will already be closed by the time it runs."""
    db = get_db_connection()
    try:
        cursor = db.cursor()
        cursor.execute(
            "SELECT id, name, phone, language, investigated_course, internship_or_course "
            "FROM customers WHERE id=%s AND tenant_id=%s",
            (customer_id, tenant_id),
        )
        customer = cursor.fetchone()
        if not customer:
            return None
        cursor.execute("SELECT name FROM tenants WHERE id=%s", (tenant_id,))
        org_row = cursor.fetchone()
        tenant_name = (org_row or {}).get("name") or "DigiDara Technologies"
        cursor.execute(
            "SELECT campaign_name, objective FROM campaigns WHERE id=%s AND tenant_id=%s",
            (campaign_id, tenant_id),
        )
        campaign = cursor.fetchone() or {}
        return {"customer": customer, "tenant_name": tenant_name, "campaign": campaign}
    finally:
        db.close()


async def _generate_greeting(
    correlation_id: str, tenant_id: int, customer_id: int, campaign_id: int,
    api_key: str,
) -> None:
    result = PrewarmedGreeting()
    _pending_greetings[correlation_id] = result
    openai_requested = False
    tts_requested = False
    tts_provider = "google" if google_tts_enabled() else "elevenlabs" if elevenlabs_tts_enabled() else "sarvam"
    try:
        if not (sarvam_tts_enabled() or elevenlabs_tts_enabled() or google_tts_enabled()):
            # OpenAI's own native audio streams progressively as it
            # generates -- unlike an external TTS bridge, it doesn't need
            # this workaround, and buffering its audio deltas here would
            # duplicate that entire path for no latency benefit. Nothing
            # to pre-generate.
            return
        context = await asyncio.to_thread(
            _load_greeting_context, customer_id, campaign_id, tenant_id,
        )
        if context is None:
            return
        customer = context["customer"]
        tenant_name = context["tenant_name"]
        model = resolve_realtime_model("tamil")
        url = f"wss://api.openai.com/v1/realtime?model={model}"
        headers = {"Authorization": f"Bearer {api_key}"}
        greeting_text_parts: List[str] = []

        async def on_chunk(raw_bytes: bytes) -> None:
            result.audio_chunks.append(raw_bytes)

        if google_tts_enabled():
            sarvam_session = GoogleSpeechSession(on_chunk, lambda: True)
        elif elevenlabs_tts_enabled():
            sarvam_session = ElevenLabsSpeechSession(on_chunk, lambda: True)
        else:
            sarvam_session = SarvamSpeechSession(on_chunk, lambda: True)
        tts_requested = True
        await sarvam_session.start()
        try:
            openai_requested = True
            async with await _connect(url, headers) as openai_ws:
                await openai_ws.send(json.dumps({
                    "type": "session.update",
                    "session": {
                        "type": "realtime",
                        "model": model,
                        "output_modalities": ["text"],
                    },
                }))
                await openai_ws.send(json.dumps({
                    "type": "response.create",
                    "response": {
                        "output_modalities": ["text"],
                        "instructions": build_greeting_instruction(
                            "tamil", customer, customer.get("id") or 0, tenant_name,
                            context.get("campaign"),
                        ),
                    },
                }))
                sentence_buffer = ""
                async for raw_event in openai_ws:
                    event = json.loads(raw_event)
                    kind = event.get("type")
                    if kind == "response.output_text.delta":
                        delta = event.get("delta") or ""
                        greeting_text_parts.append(delta)
                        sentence_buffer += delta
                        sentences, sentence_buffer = extract_complete_sentences(sentence_buffer)
                        for sentence in sentences:
                            await sarvam_session.speak(sentence)
                    elif kind == "response.done":
                        break
                    elif kind == "error":
                        print(f"[RealtimePrewarm] greeting generation error for {correlation_id}: {event}")
                        return
                remaining = sentence_buffer.strip()
                if remaining:
                    await sarvam_session.speak(remaining)
        finally:
            await sarvam_session.finish()
        result.text = "".join(greeting_text_parts).strip()
        result.ok = bool(result.text and result.audio_chunks)
    except Exception as exc:
        print(f"[RealtimePrewarm] greeting pre-synthesis failed for {correlation_id}: {exc}")
    finally:
        if openai_requested:
            await asyncio.to_thread(
                _record_background_usage, tenant_id, correlation_id,
                "openai", "realtime", "prewarm_greeting", "success" if result.ok else "failure",
            )
        if tts_requested:
            await asyncio.to_thread(
                _record_background_usage, tenant_id, correlation_id,
                tts_provider, "speech_synthesis", "prewarm_greeting", "success" if result.ok else "failure",
            )
        result.ready.set()
        await asyncio.sleep(CLAIM_TIMEOUT_SECONDS)
        _pending_greetings.pop(correlation_id, None)


def prewarm(
    correlation_id: str, tenant_id: int, customer_id: int, campaign_id: int, db: Any,
    warm_greeting: bool = True,
) -> None:
    """Best-effort; never raises. Safe to call from a sync request handler.

    `warm_greeting` covers the connection prewarm only when False. Greeting
    pre-synthesis needs several real seconds of head start (see module
    docstring) to pay off -- worth it for outbound's ring window, but
    inbound's window (the round-trip between the /inbound webhook's
    <Redirect> and Plivo actually opening the media stream) is nowhere near
    long enough for it to ever be ready in time. Attempting it anyway doesn't
    just waste the work: claim_greeting() then *waits* up to its per-voice
    timeout (measured up to 4.5s) for a greeting that was never going to be
    ready, then falls back to live generation regardless -- paying the full
    wait AND the live-generation cost, worse than not prewarming the
    greeting at all. Confirmed live 2026-09-18: wiring plain prewarm() into
    the inbound path turned a ~4.3s time-to-first-audio into ~7.0s this way.
    """
    if _main_loop is None:
        return
    try:
        # Calls that will run on Gemini Live never touch OpenAI.
        from app.api.gemini_live import gemini_live_enabled_for

        if gemini_live_enabled_for(tenant_id, campaign_id, db):
            return
    except Exception as exc:
        print(f"[RealtimePrewarm] gemini check failed for {correlation_id}: {exc}")
    try:
        api_key = (resolve_openai_api_key(db, tenant_id) or "").strip()
        model = resolve_realtime_model("tamil")
    except Exception as exc:
        print(f"[RealtimePrewarm] could not resolve config for {correlation_id}: {exc}")
        return
    if not api_key:
        return
    url = f"wss://api.openai.com/v1/realtime?model={model}"
    headers = {"Authorization": f"Bearer {api_key}"}
    asyncio.run_coroutine_threadsafe(
        _prewarm_and_expire(correlation_id, tenant_id, url, headers), _main_loop,
    )
    if not warm_greeting:
        return
    asyncio.run_coroutine_threadsafe(
        _generate_greeting(correlation_id, tenant_id, customer_id, campaign_id, api_key),
        _main_loop,
    )


def claim(correlation_id: str) -> Optional[Any]:
    """Call only from a coroutine already running on the bound event loop."""
    return _pending.pop(correlation_id, None)


async def claim_greeting(
    correlation_id: str, timeout: Optional[float] = None,
) -> Optional[PrewarmedGreeting]:
    """Wait briefly for a still-in-flight greeting, then hand it over.

    A short wait (not an instant pop) matters: the customer answering
    quickly is exactly the case this can't fully cover, but a few hundred
    ms to a couple seconds of the greeting still being synthesized is
    common and worth a bounded wait rather than falling all the way back
    to a fully-live greeting. Returns None (never blocks past `timeout`)
    if nothing was pre-warmed, it failed, or it's still not ready in time.

    `timeout` defaults to `_greeting_claim_timeout_seconds()` (per-voice,
    see its own docstring) rather than a single fixed bound, since how
    long is worth waiting depends on how long the configured Sarvam voice
    actually takes to synthesize a greeting.
    """
    if timeout is None:
        timeout = _greeting_claim_timeout_seconds()
    result = _pending_greetings.get(correlation_id)
    if result is None:
        return None
    try:
        await asyncio.wait_for(result.ready.wait(), timeout=timeout)
    except asyncio.TimeoutError:
        return None
    _pending_greetings.pop(correlation_id, None)
    return result if result.ok else None
