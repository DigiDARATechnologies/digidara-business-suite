"""Call-local observation of provider VAD after input noise reduction.

This is a resumption veto, never an independent authorisation to hang up.
The model tool AND the separate caller-audio intent check still authorise ends.
"""
import json
import time

from app.services.realtime_input_gate import looks_like_assistant_echo


class FilteredSpeechActivity:
    def __init__(self):
        self.started = {}
        self.active_item = None
        self.last_credible_start = None
        self.pending_transcripts = {}

    def observe(self, event: dict, now: float, assistant_text: str = "") -> None:
        item = event.get("item_id")
        kind = event.get("type")
        if not item:
            return
        if kind == "input_audio_buffer.speech_started":
            # Bounded per-call state; no tenant/customer/global cache.
            if len(self.started) >= 64:
                old = next(iter(self.started))
                self.started.pop(old)
                self.pending_transcripts.pop(old, None)
            self.started[item] = (now, event.get("audio_start_ms", 0))
            self.active_item = item
        elif kind == "input_audio_buffer.speech_stopped":
            if self.active_item == item:
                self.active_item = None
            start = self.started.get(item)
            if start and event.get("audio_end_ms", 0) - start[1] >= 240:
                self.pending_transcripts[item] = start[0]
        elif kind == "conversation.item.input_audio_transcription.completed":
            start = self.started.get(item)
            self.pending_transcripts.pop(item, None)
            text = (event.get("transcript") or "").strip()
            if start and text and text.casefold() not in {
                "noise", "music", "silence", "inaudible", "unintelligible",
            } and not looks_like_assistant_echo(text, assistant_text):
                self.last_credible_start = start[0]

    def resumed_since(self, since: float, now: float) -> bool:
        if self.last_credible_start is not None and self.last_credible_start > since:
            return True
        if any(start > since for start in self.pending_transcripts.values()):
            # Fail closed while a new VAD segment still awaits transcription.
            return True
        active = self.started.get(self.active_item)
        # Do not cut off the first syllable of a genuine new question just
        # because its final transcript or 240ms duration has not arrived yet.
        return bool(active and active[0] > since and now >= active[0])


async def receive_filtered_events(socket, events, activity, assistant_text):
    """Observe speech independently while the response consumer awaits checks."""
    async for raw in socket:
        event = json.loads(raw)
        activity.observe(event, time.monotonic(), assistant_text())
        await events.put(event)
