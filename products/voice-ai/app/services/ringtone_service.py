"""Synthetic ringback tone streamed directly into a live Plivo call.

Added 2026-09-18 to cover inbound greeting latency: even with the connection
prewarm (see realtime_prewarm.py), the caller still waits through real work
after the media stream opens -- session negotiation, then the LLM composing
the greeting and TTS speaking it (~1.5-3s on real calls, confirmed via
[CallStartLatency]/[TurnLatency] traces). That wait was previously silence,
which reads as a broken call. This plays a standard ringback tone through
the SAME live WebSocket the real audio uses (Plivo's playAudio event, see
plivo_stream.play_audio) starting the instant the stream opens, and gets cut
the instant the real greeting's first audio chunk is ready -- not a fixed
guessed duration, the actual moment audio exists to replace it with.

Deliberately isolated from the main call-handling state in openai_realtime.py:
this module only ever sends playAudio/clearAudio frames it built itself, never
touches response_item_id/first_audio_at/turn_latencies/etc, so it cannot
corrupt the existing latency measurements or barge-in logic. Call direction
gating (inbound only -- outbound already avoids this wait via full prewarm)
is the caller's responsibility, not this module's.
"""

from __future__ import annotations

import asyncio
import audioop  # stdlib, deprecated since 3.13 but present and correct on
                # the 3.11 runtime this project pins; if that ever changes,
                # replace lin2ulaw with a hand-written G.711 mu-law encoder.
import base64
import math
from typing import Optional

from fastapi import WebSocket

from app.services.plivo_stream import clear_audio, play_audio

SAMPLE_RATE_HZ = 8000
CHUNK_MS = 20
CHUNK_BYTES = SAMPLE_RATE_HZ * CHUNK_MS // 1000  # 160 bytes/chunk at 8kHz mu-law

# A plain, recognizable ring cadence: 1s tone on, 3s silence, repeating --
# not a precise regional PSTN replica, just something that reads as "ringing,
# not broken" to a caller. 425Hz sits in the middle of common ring-tone
# frequencies (India ~400-425Hz, many others 425-480Hz) and is unremarkable
# played back through an 8kHz telephony channel.
_TONE_HZ = 425.0
_TONE_ON_SECONDS = 1.0
_TONE_OFF_SECONDS = 3.0
_AMPLITUDE = 8000  # of a signed-16-bit range (+-32767) -- comfortably loud
                    # without clipping or sounding harsh over a phone line.

_cached_cycle_mulaw: Optional[bytes] = None


def _build_ringtone_cycle_mulaw() -> bytes:
    """One on+off cycle, pre-encoded to G.711 mu-law. Computed once and
    cached at module level -- deterministic, no reason to regenerate it
    per call."""
    global _cached_cycle_mulaw
    if _cached_cycle_mulaw is not None:
        return _cached_cycle_mulaw

    on_samples = int(SAMPLE_RATE_HZ * _TONE_ON_SECONDS)
    off_samples = int(SAMPLE_RATE_HZ * _TONE_OFF_SECONDS)
    pcm = bytearray()
    for i in range(on_samples):
        # A short linear fade in/out (~5ms) avoids an audible click at the
        # start/end of each tone burst.
        fade_samples = SAMPLE_RATE_HZ * 5 // 1000
        envelope = 1.0
        if i < fade_samples:
            envelope = i / fade_samples
        elif i > on_samples - fade_samples:
            envelope = (on_samples - i) / fade_samples
        value = int(_AMPLITUDE * envelope * math.sin(2 * math.pi * _TONE_HZ * i / SAMPLE_RATE_HZ))
        pcm += value.to_bytes(2, byteorder="little", signed=True)
    pcm += b"\x00\x00" * off_samples

    encoded = audioop.lin2ulaw(bytes(pcm), 2)
    _cached_cycle_mulaw = encoded
    return encoded


async def stream_ringtone(websocket: WebSocket, stop_event: asyncio.Event) -> None:
    """Stream the ringback tone as playAudio frames until stop_event is set.

    Best-effort: any failure here (a closed socket, a send error) just ends
    the loop quietly -- this is a UX cover-up, never allowed to affect call
    handling. Paced at real-time (one chunk per CHUNK_MS) via the same
    wait_for-on-the-stop-event used elsewhere in this call's lifecycle, so
    a stop request is picked up within one chunk instead of waiting out a
    separate sleep.
    """
    try:
        cycle = _build_ringtone_cycle_mulaw()
        cycle_len = len(cycle)
        offset = 0
        chunk_seconds = CHUNK_MS / 1000
        while not stop_event.is_set():
            end = offset + CHUNK_BYTES
            if end <= cycle_len:
                chunk = cycle[offset:end]
            else:
                # Wrap around the cycle boundary rather than sending a short
                # final chunk, so playback duration stays exactly on-pace.
                chunk = cycle[offset:] + cycle[: end - cycle_len]
            offset = end % cycle_len
            await websocket.send_json(
                play_audio(base64.b64encode(chunk).decode("ascii"))
            )
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=chunk_seconds)
            except asyncio.TimeoutError:
                pass
    except Exception:
        # Socket closed mid-call, event loop shutting down, etc. -- never
        # raise out of a background task into the main call handler.
        pass


async def stop_ringtone(
    websocket: WebSocket, stream_sid: Optional[str],
    stop_event: asyncio.Event, task: Optional[asyncio.Task],
) -> None:
    """Signal the loop to stop and flush any tone audio Plivo has already
    buffered, so the real greeting starts cleanly with no tail of ringing
    overlapping it. Never blocks the caller on the background task actually
    exiting -- it will on its own next chunk boundary (<=CHUNK_MS away)."""
    stop_event.set()
    if stream_sid:
        try:
            await websocket.send_json(clear_audio(stream_sid))
        except Exception:
            pass
    if task is not None and not task.done():
        task.cancel()
