import os

import numpy as np
from openai import OpenAI

# EMBEDDING_PROVIDER selects which service generates text embeddings for RAG.
# Default is "openai" using text-embedding-3-small.
EMBEDDING_PROVIDER = (os.environ.get("EMBEDDING_PROVIDER") or "openai").lower()
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL") or os.environ.get("OPENAI_EMBEDDING_MODEL") or "text-embedding-3-small"
_client: OpenAI | None = None


class EmbeddingsNotConfigured(RuntimeError):
    pass


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        if EMBEDDING_PROVIDER != "openai":
            raise EmbeddingsNotConfigured(
                f"Unsupported EMBEDDING_PROVIDER '{EMBEDDING_PROVIDER}'. Currently only 'openai' is supported."
            )
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise EmbeddingsNotConfigured(
                "OPENAI_API_KEY must be configured to use the knowledge base (EMBEDDING_PROVIDER=openai)."
            )
        _client = OpenAI(api_key=api_key)
    return _client


# OpenAI caps a single embeddings request at 2048 inputs and a per-request
# token budget; a large knowledge-base upload can easily produce more chunks
# than that, so batch transparently instead of sending them all in one call.
_MAX_BATCH_SIZE = 200


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of strings via OpenAI, batching as needed. Returns one vector per input, in order."""
    if not texts:
        return []
    client = _get_client()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), _MAX_BATCH_SIZE):
        batch = texts[start : start + _MAX_BATCH_SIZE]
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=batch)
        vectors.extend(item.embedding for item in response.data)
    return vectors


def cosine_similarity(a: list[float], b: list[float]) -> float:
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0.0:
        return 0.0
    return float(np.dot(va, vb) / denom)
