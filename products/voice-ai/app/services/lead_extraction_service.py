"""
Structured lead extraction and scoring.

Extends the existing call-analysis step (app/services/groq_service.py ->
analyze_conversation) with a dedicated extraction pass that pulls out the
specific structured fields requested for lead qualification:
    name, phone, company, requirement, budget, timeline
plus a 0-100 lead score and a human-readable qualification tier.

This is intentionally a SEPARATE function (not merged into
analyze_conversation) so it can be called independently — e.g. from the
text-chat Playground, or re-run later on an existing transcript — without
re-running the full call summary/follow-up-date analysis.
"""

import json
import re
from typing import Any, Dict, Optional

from groq import Groq

from app.services.groq_service import ANALYSIS_MODEL, api_key  # placeholder unless VOICE_AI_USE_GROQ=1

client = Groq(api_key=api_key) if api_key and api_key != "mock_key_placeholder" else None

EXTRACTION_PROMPT = """
You are a lead-qualification assistant. Read the phone call transcript below
and extract ONLY information that was explicitly stated by the customer.
Never guess, infer, or invent a value that wasn't actually said.

Return ONLY a raw JSON object (no markdown, no code fences) with exactly
these fields:

{
  "name": "Customer's name if mentioned, else null",
  "phone": "Phone number if mentioned in the conversation, else null",
  "company": "Company or organization name if mentioned, else null",
  "requirement": "A short phrase describing what the customer is interested in (course, service, internship, etc.), else null",
  "budget": "Any budget or pricing constraint the customer mentioned, else null",
  "timeline": "When the customer wants to start/join/be contacted, else null",
  "lead_score": 0,
  "qualification": "One of: hot, warm, cold, unqualified"
}

Scoring guide for lead_score (0-100):
- 80-100 (hot): explicitly confirmed interest AND a concrete timeline/joining date.
- 50-79 (warm): genuine interest expressed but timeline/budget still undecided.
- 20-49 (cold): lukewarm interest, lots of hesitation, or asked to be called back much later.
- 0-19 (unqualified): explicitly not interested, wrong number, or no answer.

Rules:
- If a field was never mentioned, use null (not an empty string, not a guess).
- Do not fabricate a phone number, company, or budget that wasn't said.
- Base lead_score strictly on what's in the transcript, not on assumptions.
"""


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```")[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    return cleaned


def extract_lead_fields(conversation_text: str) -> Dict[str, Any]:
    """
    Runs structured lead-field extraction over a conversation transcript.
    Returns a dict matching the schema above. On any failure (missing API
    key, malformed JSON, API error), returns a safe all-null/zero default
    instead of raising — this must never crash call finalization.
    """
    default: Dict[str, Any] = {
        "name": None,
        "phone": None,
        "company": None,
        "requirement": None,
        "budget": None,
        "timeline": None,
        "lead_score": 0,
        "qualification": "unqualified",
    }

    if not conversation_text or not conversation_text.strip():
        return default

    messages = [
        {"role": "system", "content": EXTRACTION_PROMPT},
        {"role": "user", "content": conversation_text},
    ]
    try:
        raw = None
        if client is not None:
            try:
                response = client.chat.completions.create(
                    model=ANALYSIS_MODEL, messages=messages, temperature=0.1,
                )
                raw = response.choices[0].message.content or "{}"
            except Exception as exc:
                # Call 341 (2026-10-16): Groq's tokens-per-minute limit (429)
                # left the lead record empty. Use OpenAI instead.
                print(f"[LeadExtraction] Groq failed, using OpenAI: {type(exc).__name__}: {str(exc)[:160]}")
        if raw is None:
            from app.services.groq_service import _chat_completion_via_openai
            raw = _chat_completion_via_openai(messages) or "{}"
        parsed = json.loads(_strip_json_fences(raw))

        result = {**default, **{k: v for k, v in parsed.items() if k in default}}

        # Defensive normalization
        try:
            result["lead_score"] = max(0, min(100, int(result.get("lead_score") or 0)))
        except (TypeError, ValueError):
            result["lead_score"] = 0

        if result.get("qualification") not in ("hot", "warm", "cold", "unqualified"):
            result["qualification"] = tier_from_score(result["lead_score"])

        # Marks a real model rating, so callers can tell it apart from the
        # all-zero default returned on failure.
        result["extracted"] = True
        return result
    except Exception as e:
        print(f"[LeadExtraction] Failed to extract lead fields: {e}")
        return default


def tier_from_score(score: int) -> str:
    if score >= 80:
        return "hot"
    if score >= 50:
        return "warm"
    if score >= 20:
        return "cold"
    return "unqualified"
