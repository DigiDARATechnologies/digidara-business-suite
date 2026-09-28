import json
import os
from dataclasses import dataclass

from openai import OpenAI

# This app runs entirely on OpenAI for chat replies (embeddings are OpenAI-only
# too — see embeddings.py). Override the model via CHAT_MODEL if needed.
DEFAULT_CHAT_MODEL = "gpt-4o-mini"

# Default ceiling on response tokens to prevent unbounded output while leaving
# sufficient budget for conversational answers and model reasoning tokens.
DEFAULT_MAX_RESPONSE_TOKENS = int(os.environ.get("MAX_RESPONSE_TOKENS", 600))


@dataclass(frozen=True)
class ChatUsage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class ChatReply:
    text: str
    usage: ChatUsage


_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY must be configured to use the chat assistant.")
        _client = OpenAI(api_key=api_key)
    return _client


def generate_reply(
    *,
    system_prompt: str,
    history: list[dict[str, str]],
    max_tokens: int | None = None,
) -> ChatReply:
    """Send the conversation to OpenAI and return the assistant's reply text
    plus token usage.

    `history` must start with a user-role message and alternate roles.
    `max_tokens` caps the completion output (defaults to DEFAULT_MAX_RESPONSE_TOKENS).
    """
    client = _get_client()
    # `or` handles empty-but-present env vars properly
    model = os.environ.get("CHAT_MODEL") or DEFAULT_CHAT_MODEL
    effective_max_tokens = max_tokens if max_tokens is not None else DEFAULT_MAX_RESPONSE_TOKENS

    response = client.chat.completions.create(
        model=model,
        max_tokens=effective_max_tokens,
        messages=[{"role": "system", "content": system_prompt}, *history],
    )
    text = (response.choices[0].message.content or "").strip()
    usage = response.usage
    return ChatReply(
        text=text,
        usage=ChatUsage(
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
        ),
    )


_VALID_LEAD_SCORES = {"Hot", "Warm", "Cold"}


@dataclass(frozen=True)
class LeadIntel:
    # Newly-volunteered values for the agent's configured lead-capture
    # fields (key -> value), found by reading the conversation so far.
    fields: dict[str, str]
    score: str | None
    reason: str | None


def extract_lead_intelligence(
    *, agent_fields: list[dict], known_fields: dict[str, str], transcript: str,
) -> LeadIntel:
    """One cheap completion that both (1) pulls out any contact/qualifying
    details the visitor has volunteered in free-text conversation (no
    pre-chat form exists on WhatsApp/Messenger/Instagram, unlike the website
    widget), and (2) classifies purchase intent as Hot/Warm/Cold. Combined
    into one call to keep the extra cost to one short completion per
    inbound message, instead of two.
    """
    client = _get_client()
    model = os.environ.get("CHAT_MODEL") or DEFAULT_CHAT_MODEL

    field_desc = "\n".join(
        f"- {f['key']} ({f.get('type', 'text')}): {f.get('label', f['key'])}" for f in agent_fields
    ) or "(none configured)"
    known_desc = "\n".join(f"- {k}: {v}" for k, v in known_fields.items()) or "(none yet)"

    prompt = (
        "You analyze a business's customer conversation to (1) extract contact/qualifying "
        "details the visitor has volunteered, and (2) classify their purchase intent.\n\n"
        f"Fields this business wants to capture:\n{field_desc}\n\n"
        "Already known about this visitor (do not contradict these unless the visitor clearly "
        f"corrects them):\n{known_desc}\n\n"
        "Extraction rules -- follow strictly:\n"
        "- Only extract a value from a message that is actually ANSWERING that field, never from "
        "a question the visitor asked or an unrelated remark. If the visitor asked a question "
        "instead of answering (e.g. the bot asked for their address and they asked something "
        "else), return null for that field -- do not store the question as the answer.\n"
        "- A \"name\" field's value must look like a person's name (contains letters), never a "
        "bare phone number or other digits-only text.\n"
        "- An \"email\" field's value must look like a real email address (user@domain.tld), "
        "with the domain itself containing letters, not just the TLD (e.g. \"987654321@23.com\" "
        "is NOT a valid email -- the domain \"23\" has no letters).\n"
        "- A \"phone\" field's value must be a plausible phone number (mostly digits, optionally "
        "with +, spaces, dashes, or parentheses), never letters or a name.\n\n"
        "Purchase-intent rubric:\n"
        "- Hot: clear buying intent — asking about price/booking/availability with urgency, "
        "saying they want to proceed, or explicitly asking to be contacted.\n"
        "- Warm: engaged and asking relevant questions, but no urgency or commitment yet.\n"
        "- Cold: casual browsing, small talk, or questions unrelated to buying.\n\n"
        "Respond ONLY with JSON of this exact shape:\n"
        '{"fields": {"<key>": "<value found in the conversation, or null if not mentioned>"}, '
        '"lead_score": "Hot" | "Warm" | "Cold", "reason": "<one short sentence>"}'
    )

    response = client.chat.completions.create(
        model=model,
        max_tokens=300,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"Conversation transcript:\n{transcript}"},
        ],
    )
    try:
        data = json.loads(response.choices[0].message.content or "{}")
    except json.JSONDecodeError:
        return LeadIntel(fields={}, score=None, reason=None)

    raw_fields = data.get("fields") if isinstance(data.get("fields"), dict) else {}
    fields = {k: str(v).strip() for k, v in raw_fields.items() if v}
    score = data.get("lead_score")
    if score not in _VALID_LEAD_SCORES:
        score = None
    reason = data.get("reason")
    return LeadIntel(fields=fields, score=score, reason=reason if isinstance(reason, str) else None)
