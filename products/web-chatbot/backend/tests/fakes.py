"""Test doubles for the LLM layer. Tests patch `ai_engine.llm_complete` (the single
non-streaming entry point) so no real OpenAI call is ever made."""
from contextlib import contextmanager
from unittest.mock import patch

from ai_client import ChatUsage, Completion, ToolCall

# Lead capture is opt-in; tests that exercise leads give their agent these fields (all optional,
# so a plain chat is never blocked by the details form).
LEAD_FIELDS = [
    {"key": "name", "label": "Name", "type": "text", "mode": "optional"},
    {"key": "email", "label": "Email", "type": "email", "mode": "optional"},
    {"key": "phone", "label": "Phone", "type": "phone", "mode": "optional"},
]


def completion(text: str = "ok", *, tool_calls: list[tuple[str, dict]] | None = None, tokens: tuple[int, int] = (10, 5)) -> Completion:
    calls = [ToolCall(id=f"call_{i}", name=name, arguments=args) for i, (name, args) in enumerate(tool_calls or [])]
    return Completion(text=text, tool_calls=calls, usage=ChatUsage(*tokens), model="fake")


@contextmanager
def fake_llm(*responses: Completion):
    """Yields the mock; each LLM call returns the next response (the last one repeats)."""
    queue = list(responses) or [completion()]

    def _next(messages, tools):
        return queue.pop(0) if len(queue) > 1 else queue[0]

    with patch("ai_engine.llm_complete", side_effect=_next) as mock, \
            patch("knowledge_service.rewrite_query", return_value=("rewritten", ChatUsage(3, 1))):
        yield mock


def fake_embed(texts: list[str]) -> list[list[float]]:
    """Deterministic bag-of-words embedding (64 dims) so retrieval tests are real
    similarity searches without calling OpenAI."""
    import hashlib
    import re

    vectors = []
    for text in texts:
        vec = [0.0] * 64
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % 64] += 1.0
        vectors.append(vec)
    return vectors
