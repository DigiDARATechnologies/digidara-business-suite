"""Deterministic validation for Realtime telephone input turns."""

import math
import re
from dataclasses import dataclass
from typing import Iterable

from app.services.audio_utils import MULAW_TO_PCM


TAMIL_TURN_GATE_PROFILE = "tamil_fast_semantic_barge_in_v4"

_TOKEN_RE = re.compile(r"[A-Za-z0-9_\u0B80-\u0BFF]+", re.UNICODE)
_NON_SPEECH_TRANSCRIPTS = {
    "",
    "music",
    "background music",
    "silence",
    "noise",
    "inaudible",
    "unintelligible",
}


@dataclass
class TurnAudioStats:
    duration_ms: int = 0
    peak_rms: float = 0.0
    average_rms: float = 0.0
    voiced_frames: int = 0
    total_frames: int = 0


def mulaw_rms(audio: bytes) -> float:
    if not audio:
        return 0.0
    return math.sqrt(
        sum(MULAW_TO_PCM[byte] * MULAW_TO_PCM[byte] for byte in audio) / len(audio)
    )


def caller_perceived_latency_ms(last_voiced_at: float, first_audio_at: float) -> int:
    """Measure response delay from the caller's last voiced audio frame."""
    return max(0, int((first_audio_at - last_voiced_at) * 1000))


def _tokens(text: str) -> list[str]:
    return [token.lower() for token in _TOKEN_RE.findall(text or "")]


# A genuine echo is the assistant's own sentence coming back through the
# caller's microphone, so it repeats the assistant's words IN ORDER. A caller
# answering a question ("thirty minutes", "yes, Monday 11 AM works") reuses the
# same words but not the same sequence. Word-set overlap alone cannot tell
# those apart -- real call 205 (2026-09-19) had three genuine caller answers
# (1.6-2.3s of clear, loud speech each) thrown away as "echo" that way, which
# left the caller unanswered until the 15s silence reprompt fired.
ECHO_MIN_TOKENS = 3
ECHO_UNIGRAM_OVERLAP = 0.80
ECHO_BIGRAM_OVERLAP = 0.50


def _bigrams(tokens: list[str]) -> set[tuple[str, str]]:
    return set(zip(tokens, tokens[1:]))


def assistant_echo_overlap(
    transcript: str, assistant_text: str,
) -> tuple[int, float, float]:
    """Return (caller token count, word overlap, in-order word-pair overlap)
    of a caller transcript against the assistant's recent text."""
    heard_list = _tokens(transcript)
    spoken_list = _tokens(assistant_text)
    heard = set(heard_list)
    if not heard or not spoken_list:
        return len(heard_list), 0.0, 0.0
    unigram = len(heard & set(spoken_list)) / len(heard)
    heard_pairs = _bigrams(heard_list)
    bigram = (
        len(heard_pairs & _bigrams(spoken_list)) / len(heard_pairs)
        if heard_pairs else 0.0
    )
    return len(heard_list), unigram, bigram


# Call 322 (9 Oct 2026, inbound): the caller said nothing, yet "வணக்கம்."
# twice -- the agent's own first word, leaking back from the handset -- was
# taken as a turn and answered. One or two words that the agent itself just
# said are echo unless they are a normal short answer to it.
SHORT_REPLY_WORDS = {
    "yes", "no", "ok", "okay", "sure", "hello", "hi", "hmm", "ஆமா", "ஆம்", "சரி",
    "சரிங்க", "இல்ல", "இல்லை", "ஓகே", "ஹலோ", "வேண்டாம்", "வேணாம்", "நன்றி",
    # Call 477: one-word closings/acks must never be mistaken for a cough.
    "thanks", "thank", "super", "done", "fine", "good", "great", "right", "bye",
    "நன்றிங்க", "தேங்க்ஸ்", "தேங்க்யூ", "சூப்பர்", "ஓகேங்க", "ஆமாங்க", "பை", "டன்",
}


def looks_like_assistant_echo(transcript: str, assistant_text: str) -> bool:
    """Reject a caller-side transcription that is mostly the playing assistant.

    Needs BOTH a high word overlap and a high in-order word-pair overlap, and
    at least ECHO_MIN_TOKENS words: a two-word reply is far more likely a real
    short answer than a whole turn of leaked assistant audio.
    """
    count, unigram, bigram = assistant_echo_overlap(transcript, assistant_text)
    if count < ECHO_MIN_TOKENS:
        # Only a lone word equal to one of the agent's first two words (its
        # opening "வணக்கம்" leaking back): "30 minutes", "thank you" or a
        # one-word answer like "Monday" that reuses the question stay turns.
        heard = _tokens(transcript)
        opening = _tokens(assistant_text)[:2]
        return (
            len(heard) == 1 and heard[0] in opening
            and heard[0] not in SHORT_REPLY_WORDS and not heard[0].isdigit()
        )
    return unigram >= ECHO_UNIGRAM_OVERLAP and bigram >= ECHO_BIGRAM_OVERLAP


def validate_turn(
    transcript: str,
    stats: TurnAudioStats,
    recent_assistant_text: str = "",
    *,
    minimum_duration_ms: int = 240,
    minimum_peak_rms: float = 240.0,
    minimum_voiced_frames: int = 3,
    max_words_per_second: float = 4.0,
) -> tuple[bool, str]:
    """Return whether a committed VAD turn contains credible customer speech."""
    normalized = " ".join(_tokens(transcript))
    if normalized in _NON_SPEECH_TRANSCRIPTS:
        return False, "empty_or_non_speech_transcript"
    if stats.duration_ms < minimum_duration_ms:
        return False, "turn_too_short"
    if stats.peak_rms < minimum_peak_rms:
        return False, "audio_below_speech_level"
    if stats.voiced_frames < minimum_voiced_frames:
        return False, "insufficient_voiced_audio"
    if looks_like_assistant_echo(transcript, recent_assistant_text):
        return False, "assistant_echo"
    if looks_like_cough_or_blip(transcript, stats):
        return False, "probable_cough_or_blip"
    # gpt-4o-transcribe is LLM-based, not a pure acoustic model -- on a short
    # or weak audio clip it can fabricate a fluent, contextually-plausible
    # full sentence instead of admitting uncertainty (confirmed against two
    # separate real calls: a ~1s "seri" transcribed as a fabricated 10-word
    # sentence about emailing support, and a "hello? hello?" transcribed as
    # a fabricated 9-word question about course certification -- both
    # verified false by re-transcribing the real recording with full
    # context). A transcript implying far more words than the audio could
    # plausibly contain is a reliable, deterministic tell for this failure
    # mode -- unlike trying to prompt the model out of it, which was tested
    # live and made real transcriptions worse (collapsed to a random single
    # sentence).
    #
    # This must be measured against actual VOICED time, not stats.duration_ms
    # (OpenAI's own start-of-speech to end-of-speech window for the whole
    # turn): the "hello? hello?" case had a real pause between the two
    # words, which stats.duration_ms includes and voiced_frames does not --
    # using raw duration_ms let that fabrication slip under the threshold
    # undetected on the call where it actually happened. Each frame is one
    # Plivo media event (20ms of 8kHz mulaw audio), the same per-frame unit
    # minimum_voiced_frames above is already counted in. Longer, clearly
    # voiced turns get more allowance -- see plausible_word_limit.
    if len(_tokens(transcript)) > plausible_word_limit(stats, max_words_per_second):
        return False, "transcript_implausibly_long_for_audio"
    return True, "accepted"


MS_PER_VOICED_FRAME = 20
# Below this much voiced audio a turn is the short/weak clip the fabrication
# check exists for, so only voiced time counts.
CREDIBLE_SPEECH_VOICED_FRAMES = 25
# Call 236 (2026-10-05): five real 1.0-1.4s turns of 3-6 words (11-35 voiced
# frames, 19-30% of the window voiced) were dropped as fabrications. A short
# turn that is mostly voice is credible too; the "hello? ... hello?"
# fabrication was only 7% voiced across a long pause, so it stays measured
# on voiced time alone.
SHORT_CREDIBLE_VOICED_FRAMES = 10
SHORT_CREDIBLE_VOICED_SHARE = 0.15
CREDIBLE_SPEECH_DURATION_SHARE = 0.6
SUSTAINED_SPEECH_VOICED_MS = 2000
SUSTAINED_SPEECH_RATE_FACTOR = 1.25


def plausible_word_limit(stats: TurnAudioStats, max_words_per_second: float = 4.0) -> float:
    """Most words a turn's audio could plausibly hold.

    Voiced frames undercount quiet phone speech: real call 226 (2026-10-01)
    lost a clear 2.2s "Okay, can you speak in English?" (45 voiced frames ->
    5.6 words allowed for 6 spoken) and an 8.1s course question, leaving the
    caller unanswered for 17s. Once a turn has credible voicing, most of its
    VAD window is speech, and sustained speech carries faster-than-voiced
    word rates. The short fabricated clips stay measured on voiced time alone.
    """
    voiced_ms = stats.voiced_frames * MS_PER_VOICED_FRAME
    speech_ms = voiced_ms
    short_but_credible = (
        stats.voiced_frames >= SHORT_CREDIBLE_VOICED_FRAMES
        and voiced_ms >= stats.duration_ms * SHORT_CREDIBLE_VOICED_SHARE
    )
    if stats.voiced_frames >= CREDIBLE_SPEECH_VOICED_FRAMES or short_but_credible:
        speech_ms = max(voiced_ms, stats.duration_ms * CREDIBLE_SPEECH_DURATION_SHARE)
    rate = max_words_per_second
    if voiced_ms >= SUSTAINED_SPEECH_VOICED_MS:
        rate *= SUSTAINED_SPEECH_RATE_FACTOR
    return (speech_ms / 1000) * rate + 3


def build_turn_stats(
    rms_frames: Iterable[float],
    duration_ms: int,
    voiced_threshold: float,
) -> TurnAudioStats:
    frames = list(rms_frames)
    return TurnAudioStats(
        duration_ms=max(0, int(duration_ms)),
        peak_rms=max(frames, default=0.0),
        average_rms=(sum(frames) / len(frames)) if frames else 0.0,
        voiced_frames=sum(value >= voiced_threshold for value in frames),
        total_frames=len(frames),
    )


# A lone word from under this much voiced audio is a cough/blip that the
# LLM-based transcriber turned into a word (call 473: "நவம்பர்", "பயணிக்கு").
COUGH_MAX_VOICED_FRAMES = 18
# Call 477: a 1.36 s, peak-11466 turn with 12 voiced frames was dropped as a
# cough although it was almost certainly a spoken word. A cough is short; a
# turn that long and that loud is treated as speech.
COUGH_MAX_DURATION_MS = 1200


def looks_like_cough_or_blip(transcript: str, stats: TurnAudioStats) -> bool:
    tokens = _tokens(transcript)
    return (
        len(tokens) == 1
        and stats.voiced_frames < COUGH_MAX_VOICED_FRAMES
        and stats.duration_ms < COUGH_MAX_DURATION_MS
        and tokens[0] not in SHORT_REPLY_WORDS
        and not tokens[0].isdigit()
    )


def is_credible_barge_in(
    rms_frames: Iterable[float],
    *,
    voiced_threshold: float = 220.0,
    minimum_peak_rms: float = 260.0,
    minimum_voiced_frames: int = 3,
) -> bool:
    """Validate a short live audio window before interrupting Tamil playback.

    This intentionally uses audio only: the transcript is not available while
    the caller is still speaking. Full turn validation remains responsible for
    deciding whether the model should answer after the caller stops.
    """
    frames = list(rms_frames)
    if not frames or max(frames) < minimum_peak_rms:
        return False
    # Reject isolated bursts surrounded by silence: peak energy alone can
    # come from a click/cough. Keep sustained quiet speech eligible.
    voiced = sum(value >= voiced_threshold for value in frames)
    return voiced >= minimum_voiced_frames and voiced / len(frames) >= 0.60
