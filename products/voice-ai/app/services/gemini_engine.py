"""Gemini as the AI engine for every workspace (21 Nov 2026).

Calls run on Gemini Live (app/api/gemini_live.py) and the text features
(dashboard assistant, campaign Q&A bank, post-call analysis, Playground,
greeting preview) run on Gemini's OpenAI-compatible endpoint, so no OpenAI
key is needed anywhere.

Which Gemini key a workspace uses, first match wins:
  1. the workspace's own key saved in Integrations (provider 'gemini');
  2. the server key: GEMINI_LIVE_API_KEY / GEMINI_API_KEY / GOOGLE_API_KEY /
     first of GEMINI_API_KEYS;
  3. the key saved on DigiDARA's own workspace (PLATFORM_ADMIN_TENANT_IDS),
     so one key entered in the platform admin covers every workspace.

VOICE_CALL_ENGINE=openai puts everything back on the old OpenAI path (and if
no Gemini key exists at all, the old path is used too, so calls never die).
"""
from __future__ import annotations

import os
import time
from typing import Any, Optional

GEMINI_OPENAI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
DEFAULT_TEXT_MODEL = "gemini-flash-latest"


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).split("#", 1)[0].strip()


def gemini_engine_on() -> bool:
    return _env("VOICE_CALL_ENGINE", "gemini").lower() != "openai"


def server_gemini_key() -> str:
    for name in ("GEMINI_LIVE_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        value = _env(name)
        if value:
            return value
    keys = [k.strip() for k in _env("GEMINI_API_KEYS").replace(";", ",").split(",") if k.strip()]
    return keys[0] if keys else ""


def _stored(db, tenant_id: Optional[int]) -> str:
    if db is None or tenant_id is None:
        return ""
    from app.services.tenant_credentials_service import resolve_gemini_api_key

    try:
        return resolve_gemini_api_key(db, int(tenant_id)) or ""
    except Exception as exc:  # undecryptable / missing table
        print(f"[GeminiEngine] stored key unavailable for tenant {tenant_id}: {type(exc).__name__}")
        return ""


def resolve_gemini_key(db, tenant_id: Optional[int]) -> str:
    """See module docstring for the order."""
    key = _stored(db, tenant_id) or server_gemini_key()
    if key or db is None:
        return key
    from app.api.platform_admin import platform_tenant_ids

    for platform_id in sorted(platform_tenant_ids()):
        if platform_id != tenant_id:
            key = _stored(db, platform_id)
            if key:
                return key
    return ""


def text_model() -> str:
    return _env("GEMINI_TEXT_MODEL", DEFAULT_TEXT_MODEL)


def gemini_text_key(db=None, tenant_id: Optional[int] = None) -> str:
    """The Gemini key for a text feature, or '' when the old OpenAI path applies."""
    if not gemini_engine_on():
        return ""
    if db is None and tenant_id is None:
        return server_gemini_key() or _platform_key_without_db()
    return resolve_gemini_key(db, tenant_id)


_SHARED_KEY_TTL_SECONDS = 60.0
_shared_key_cache: tuple[float, str] = (0.0, "")


def _platform_key_without_db() -> str:
    """For callers without a DB connection (e.g. post-call analysis): the
    DigiDARA workspace's key, looked up on a connection of its own and
    remembered for a minute so busy paths don't query it every time."""
    global _shared_key_cache
    expires, cached = _shared_key_cache
    if time.monotonic() < expires:
        return cached
    key = ""
    try:
        from app.database.db import get_db_connection

        conn = get_db_connection()
        try:
            key = resolve_gemini_key(conn, None)
        finally:
            conn.close()
    except Exception as exc:
        print(f"[GeminiEngine] shared key lookup failed: {type(exc).__name__}")
    _shared_key_cache = (time.monotonic() + _SHARED_KEY_TTL_SECONDS, key)
    return key


def chat_completion(api_key: str, payload: dict[str, Any], timeout: float = 60.0) -> dict:
    """POST an OpenAI-style chat-completions payload to Gemini; returns the JSON.

    Gemini models think before answering, and thinking tokens count against
    max_tokens, so headroom is added and thinking kept low; a reply that would
    have fit on OpenAI is not cut short here."""
    import httpx

    body = {**payload, "model": text_model()}
    if "max_tokens" in body:
        body["max_tokens"] = int(body["max_tokens"]) + 1500
    effort = _env("GEMINI_TEXT_REASONING_EFFORT", "low")
    if effort:
        body["reasoning_effort"] = effort
    response = httpx.post(
        GEMINI_OPENAI_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=body, timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def chat_text(api_key: str, messages: list[dict], timeout: float = 60.0, **extra: Any) -> str:
    data = chat_completion(api_key, {"messages": messages, **extra}, timeout=timeout)
    return ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
