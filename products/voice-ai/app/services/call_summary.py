"""Defensive parsing and clear fallback summaries for completed voice calls."""

import json
import re
from typing import Any, Dict, Tuple
from app.services.conversation_dates import past_date_mentions


_UNKNOWN = {"", "n/a", "na", "none", "null", "unknown", "not applicable"}
_ACKNOWLEDGEMENTS = {
    "yes", "yeah", "ok", "okay", "sure", "no", "thanks", "thank you",
    "ஆம்", "ஆமா", "சரி", "ஓகே", "இல்ல", "இல்லை", "நன்றி",
}


def parse_analysis_response(raw: str) -> Dict[str, Any]:
    """Extract the first valid JSON object even when a provider adds fences/text."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    decoder = json.JSONDecoder()
    for index, character in enumerate(text):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text[index:])
            return value if isinstance(value, dict) else {}
        except json.JSONDecodeError:
            continue
    return {}


def _clean(value: Any) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    cleaned = re.sub(r"\s+", " ", str(value)).strip()
    return "" if cleaned.lower() in _UNKNOWN else cleaned


def _speaker_turns(transcript: str, speakers: str) -> list[str]:
    turns: list[str] = []
    seen: set[str] = set()
    for raw_line in (transcript or "").splitlines():
        match = re.match(rf"\s*(?:{speakers})\s*:\s*(.+)", raw_line, re.IGNORECASE)
        if not match:
            continue
        text = re.sub(r"\s+", " ", match.group(1)).strip()
        normalized = text.casefold()
        if text and normalized not in seen:
            seen.add(normalized)
            turns.append(text)
    return turns


def _is_meaningful(text: str) -> bool:
    normalized = text.casefold().strip().rstrip(".!?")
    if not normalized or normalized in _ACKNOWLEDGEMENTS:
        return False
    closing_words = {"bye", "goodbye", "okay bye", "ok bye", "thank you bye", "thanks bye"}
    return normalized not in closing_words


def _shorten(text: str, limit: int = 300) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip(" ,;:-") + "…"


def _fallback_next_action(customer_turns: list[str]) -> str:
    joined = " ".join(customer_turns).casefold()
    if "visit" in joined:
        return "Review the requested visit details with this workspace's team."
    if "contact" in joined or "team" in joined:
        return "The team should review the customer's requested information."
    if "callback" in joined or "call back" in joined:
        return "Review the callback request and the requested details; scheduling is not confirmed."
    return "No confirmed follow-up was captured; review the call before scheduling the next contact."


def fallback_summary(
    transcript: str, status: str, failure_reason: str | None = None,
) -> Tuple[str, str]:
    """Create a factual summary without inventing intent when analysis is unavailable."""
    customer_turns = _speaker_turns(transcript, "user|customer")
    assistant_turns = _speaker_turns(transcript, "assistant|ai assistant|ai")
    meaningful = [turn for turn in customer_turns if _is_meaningful(turn)]
    clean_status = _clean(status).replace("-", " ") or "completed"
    if not meaningful:
        if clean_status == "failed":
            reason = _clean(failure_reason) or "Provider did not supply a failure reason."
            summary = (
                "Call outcome: The call did not connect.\n"
                f"Failure reason: {reason}\n"
                "Next action: Correct the issue and retry the call if appropriate."
            )
            return summary, f"Call failed: {_shorten(reason, 145)}"
        summary = (
            "Customer need: No meaningful customer response was captured.\n"
            f"Outcome: Call status was {clean_status}.\n"
            "Next action: Review the recording or retry the call if appropriate."
        )
        return summary, "No meaningful customer response captured"

    need = max(meaningful, key=len)
    assistant_details = [
        turn for turn in assistant_turns
        if _is_meaningful(turn) and not turn.casefold().startswith(("welcome", "hello", "hi "))
    ]
    lines = [f"Customer need: {_shorten(need)}"]
    if assistant_details:
        lines.append(f"Discussion: {_shorten(max(assistant_details, key=len))}")
    final_position = meaningful[-1]
    if final_position == need:
        lines.append(f"Outcome: Call status was {clean_status}; no separate final decision was captured.")
    else:
        lines.append(f"Outcome: {_shorten(final_position)}")
    lines.append(f"Next action: {_fallback_next_action(customer_turns)}")
    summary = "\n".join(lines[:4])
    quick = f"Customer discussed: {_shorten(need, 145)}"
    return summary, quick[:180]


def build_call_summary(
    analysis: Dict[str, Any], transcript: str, status: str,
    failure_reason: str | None = None,
    *, reference_date=None,
) -> Tuple[str, str]:
    """Return three or four short, factual details for the History page."""
    fallback_full, fallback_quick = fallback_summary(transcript, status, failure_reason)
    customer_need = _clean(analysis.get("customer_need"))
    discussion = _clean(analysis.get("discussion"))
    unresolved = _clean(analysis.get("unresolved_requests"))
    if unresolved:
        discussion = (discussion + "; " if discussion else "") + "Unresolved: " + unresolved
    outcome = _clean(analysis.get("outcome"))
    legacy_summary = _clean(analysis.get("summary"))
    quick = _clean(analysis.get("quick_summary"))
    next_action = _clean(analysis.get("next_action"))
    # Model/template output must not turn an absent date into a scheduled task.
    if re.search(r"(?i)(?<!\w)(?:n\s*/\s*a|yyyy-mm-dd|unknown|null)(?!\w)", next_action):
        next_action = ""

    # A re-finalized call passes its stored summary back in as "summary"; it is
    # already formatted, and wrapping it again produced call 226's
    # "Customer need: Customer need: ..." with a duplicated outcome.
    already_formatted = legacy_summary.casefold().startswith(("customer need:", "call outcome:"))
    if (
        not customer_need and len(legacy_summary) >= 20
        and not legacy_summary.startswith("{") and not already_formatted
    ):
        customer_need = legacy_summary
    if customer_need:
        clean_status = _clean(status).replace("-", " ") or "completed"
        outcome_detail = outcome or f"Call status was {clean_status}."
        details = [f"Customer need: {customer_need}"]
        if discussion:
            details.append(f"Discussion: {discussion}")
        details.append(f"Outcome: {outcome_detail}")
        details.append(
            f"Next action: {next_action or 'No confirmed follow-up was captured.'}"
        )
        summary = "\n".join(details[:4])
    else:
        summary = fallback_full
    if len(quick) < 8 or quick.startswith("{"):
        quick = outcome or fallback_quick
    # Analysis sees conversation only, not an appointment tool result.
    # Appointment confirmations are appended separately by the caller.
    def request_wording(text):
        text = re.sub(r"(?i)\b(scheduled|arranged|booked|set|confirmed)\s+(a\s+)?callback\b", "requested a callback", text)
        text = re.sub(r"(?i)\bcallback\s+(?:was\s+|is\s+)?(scheduled|arranged|booked|set|confirmed)\b", "callback requested", text)
        return text
    summary, quick = request_wording(summary), request_wording(quick)
    need_line = next((line for line in summary.splitlines() if line.startswith("Customer need:")), "")
    if need_line and past_date_mentions(need_line, today=reference_date):
        # Preserve quoted historical requirements, but never present a past
        # booking period as a usable future booking date. Compare at call time,
        # not the day an old call happens to be re-finalized.
        warning = " [Date check: past dates mentioned; preserve as historical and clarify the intended future date before a new booking.]"
        if "[Date check:" not in need_line:
            summary = summary.replace(need_line, need_line + warning, 1)
        if not quick.startswith("Past dates mentioned:"):
            quick = "Past dates mentioned: " + quick
    return summary[:4000], quick[:180]
