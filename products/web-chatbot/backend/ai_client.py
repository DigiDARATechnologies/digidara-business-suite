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
