"""Pre-generated campaign Q&A bank.

An LLM writes a bank of likely question/answer pairs once, when a campaign
is created or updated -- grounded only in that tenant's own approved
knowledge (never invented fees, dates, or guarantees, same rule as every
other prompt builder in this codebase). A live call matches the caller's
actual question against this bank (BM25, the same mechanism
app/livekit_agent/memory_kb.py already uses for knowledge retrieval) and
speaks the pre-written answer directly on a good match -- skipping live LLM
generation for exactly the questions a sales campaign sees over and over
(fees, duration, mode, syllabus, admission process, ...). Live generation
remains the fallback for anything that doesn't match well; this bank is
never the only path to an answer.
"""

from __future__ import annotations

import json
import os
import re
import threading
from typing import Any, Callable, Optional

import httpx

from app.livekit_agent.memory_kb import Document, _BM25Index, _tokenize
from app.livekit_agent.memory_kb import get_fast_context
from app.services.tenant_credentials_service import resolve_openai_api_key

QA_PAIRS_PER_CAMPAIGN = 12

# Re-tuned against a real call (117) that exposed the first threshold
# (1.0, from a small synthetic test corpus) as too permissive: three real
# customer questions that had nothing to do with the pair they matched
# still scored 3.008, 1.504, and 1.377 -- all comfortably above 1.0 -- and
# the bank confidently gave the wrong canned answer three separate times in
# one call, twice repeating the identical wrong answer even after the
# customer explicitly said it was wrong. Measured directly (not guessed)
# against this campaign's real 12-pair bank: two genuinely correct matches
# scored 5.373 (fees) and 1.940 (syllabus). 1.8 sits between the weaker two
# false matches (1.504, 1.377) and the weaker genuine match (1.940), so it
# removes those two false positives without losing either real match.
#
# It does NOT fully close this: the strongest false match (3.008, an
# "enrollment process"/"placement support" answer matched to an unrelated
# API/deployment question via shared English loanwords like "API" and
# "use") scores HIGHER than the genuine syllabus match (1.940) -- there is
# no single threshold that admits the weaker genuine match while excluding
# that particular false one, since BM25 has no notion of what the question
# actually MEANS, only which words it shares with the stored questions. A
# real fix for that case needs semantic (embedding-based) matching, not a
# threshold adjustment -- out of scope for now, and live generation still
# handles anything the bank doesn't confidently match.
MATCH_MIN_SCORE = 1.8

# A canned campaign answer is only safe when the caller is asking the same
# kind of repeatable campaign question. Contact-channel requests are a narrow
# but important exception: BM25 can overlap with generic Tamil function words
# and select an unrelated pair (Call 122: an email-ID request matched the
# syllabus question). Let the normal live-generation/RAG path handle these
# requests instead. A false positive here merely takes the safer, slower
# fallback; a false negative can speak a confidently wrong canned answer.
_CONTACT_REQUEST_RE = re.compile(
    r"\b(?:e[ -]?mail|mail(?:\s*(?:id|address))?|meyil|emailid)\b"
    r"|மெயில்|மின்னஞ்சல்",
    re.IGNORECASE,
)


def is_contact_request(transcript: str) -> bool:
    """Whether a turn asks for an email/contact channel, not campaign facts."""
    return bool(_CONTACT_REQUEST_RE.search(transcript or ""))


# General, not topic-specific: common Tamil/English function words that
# contribute to a BM25 score without indicating what the caller is actually
# asking about. Call 123 exposed a false match driven entirely by this kind
# of overlap (a "models/deployment" question scored 2.475 against an
# unrelated "Enrollment process" question -- the only shared token was the
# generic word "process"). This list intentionally has no course-specific
# terms in it (no "fees", "syllabus", etc.) -- adding those would just be
# another one-off keyword exception, which is the thing this check exists
# to avoid needing more of.
_MEANINGFUL_OVERLAP_STOPWORDS = frozenset({
    "என்ன", "இந்த", "அந்த", "எந்த", "எப்படி", "என்று", "அல்லது", "தான்",
    "போன்ற", "தெரிய", "வேண்டும்", "வேணும்", "பண்ண", "பண்ணனும்", "பண்ணும்",
    "இருக்கு", "இருக்கும்", "ஆ", "ஆக", "நான்", "நீங்க", "நீங்கள்", "உங்க",
    "உங்கள்", "எனக்கு", "உன்கிட்ட", "என்னென்ன", "கேட்டேன்", "கேட்டது",
    "கொள்ள", "கொள்ளணும்", "கொள்ளவேண்டும்", "தெரிந்துக்கணும்",
    "தெரிஞ்சுக்கணும்", "தெரிந்துகொள்ள", "அப்படின்னு", "சொல்ல", "முடியுமா",
    "what", "is", "this", "that", "which", "how", "or", "the", "do", "does",
    "need", "want", "know", "about", "you", "your", "can", "tell", "me",
    "please", "for", "to", "in", "on", "of", "a", "an", "i", "my",
})

# Evidence-based, not universally proven: measured directly against Call
# 122's and Call 123's real false-positive matches plus a handful of
# realistic rephrasings of this campaign's genuinely valid questions (fee,
# duration, placement, syllabus) -- see docs/AI_WORK_SESSION_LOG.md for the
# exact scores. The false matches shared 0-1 meaningful (non-stopword)
# tokens with the question they wrongly matched; every genuine match tested
# shared 2-3. A margin-based check (gap between the top-1 and top-2 BM25
# scores) was tried first and rejected: a genuine rephrased "duration"
# question had a SMALLER margin (0.311) than either false positive
# (0.536, 0.563), so margin alone cannot separate them.
# This threshold is a conservative heuristic from the current labeled
# evidence set, not a proven constant -- re-evaluate it as more real call
# transcripts are collected, the same way MATCH_MIN_SCORE above was
# re-tuned after call 117.
MINIMUM_MEANINGFUL_OVERLAP = 2


def _meaningful_term_overlap_count(query: str, matched_question: str) -> int:
    """How many non-generic words the caller's question and the matched
    bank question actually share. A high BM25 score can come entirely from
    common function words (see MINIMUM_MEANINGFUL_OVERLAP's comment) -- this
    checks whether the match is also grounded in real shared content."""
    query_terms = {t for t in _tokenize(query) if t not in _MEANINGFUL_OVERLAP_STOPWORDS}
    question_terms = {
        t for t in _tokenize(matched_question) if t not in _MEANINGFUL_OVERLAP_STOPWORDS
    }
    return len(query_terms & question_terms)


_QA_SYSTEM_PROMPT = (
    "You write a bank of realistic question-and-answer pairs for an AI "
    "voice sales agent's phone campaign. You will be given the campaign's "
    "objective, its sales script/instructions, and a set of APPROVED FACTS. "
    "Write {count} pairs covering the questions a real prospective customer "
    "in Tamil Nadu would actually ask about this campaign (fees, duration, "
    "mode of study, syllabus, admission process, placement support, etc., "
    "as relevant to the campaign). "
    "Use ONLY the approved facts given to you -- never invent a fee, date, "
    "guarantee, or placement/salary promise not explicitly present in them. "
    "If the approved facts don't cover a natural question (e.g. exact "
    "pricing), write an answer that honestly says it varies and directs "
    "the caller to contact the team, instead of inventing a number. "
    "For each pair, write FOUR fields: question_ta and question_en are the "
    "SAME question, phrased once in casual spoken Tamil/Tanglish (Tamil "
    "Unicode script, not romanized) and once in plain English, the way a "
    "real caller would actually ask it -- not a formal or written-register "
    "phrasing. answer_ta and answer_en are the SAME answer in the same two "
    "registers: one short, natural, conversational spoken sentence (12-30 "
    "words), matching how a real phone agent would say it, not a written "
    "paragraph. "
    "Respond with a JSON object: {{\"pairs\": [{{\"question_ta\": ..., "
    "\"question_en\": ..., \"answer_ta\": ..., \"answer_en\": ...}}, ...]}}."
)


def _openai_chat_json(api_key: str, system_prompt: str, user_prompt: str) -> Optional[dict]:
    model = (os.getenv("OPENAI_CHAT_MODEL") or "").strip()
    if not model or model.lower() == "default":
        model = "gpt-4.1-mini"
    with httpx.Client(timeout=60.0) as http:
        response = http.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.4,
                "max_tokens": 4000,
                "response_format": {"type": "json_object"},
            },
        )
        response.raise_for_status()
        payload = response.json()
    content = (payload.get("choices") or [{}])[0].get("message", {}).get("content") or "{}"
    return json.loads(content)


def _clean_pair(raw: dict) -> Optional[tuple[str, str, str, str]]:
    fields = tuple(
        str(raw.get(key) or "").strip()
        for key in ("question_ta", "question_en", "answer_ta", "answer_en")
    )
    if not all(fields):
        return None
    return fields  # type: ignore[return-value]


def generate_qa_bank(
    db: Any, tenant_id: int, campaign_id: int, campaign: dict,
    is_current: Optional[Callable[[], bool]] = None,
) -> bool:
    """Best-effort: never raises. Returns whether generation succeeded, so
    campaign create/update can proceed either way -- a campaign is fully
    usable (live generation only) with no Q&A bank at all.

    `is_current` (used by schedule_qa_bank) is checked after the slow LLM call:
    when a newer save or a delete has happened meanwhile, the result is dropped
    instead of overwriting the newer bank."""
    from app.services import gemini_engine

    gemini_key = gemini_engine.gemini_text_key(db, tenant_id)
    api_key = gemini_key or (resolve_openai_api_key(db, tenant_id) or "").strip()
    if not api_key:
        return False
    try:
        knowledge = get_fast_context("ta", tenant_id=tenant_id, db=db, campaign_id=campaign_id)
        user_prompt = (
            f"Campaign objective: {campaign.get('objective') or ''}\n\n"
            f"Campaign script/instructions: {campaign.get('ai_prompt') or ''}\n\n"
            f"APPROVED FACTS (use only these for any factual claim):\n{knowledge}"
        )
        system_prompt = _QA_SYSTEM_PROMPT.format(count=QA_PAIRS_PER_CAMPAIGN)
        if gemini_key:
            data = json.loads(gemini_engine.chat_text(
                gemini_key,
                [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                temperature=0.4, max_tokens=4000, response_format={"type": "json_object"},
            ) or "{}")
        else:
            data = _openai_chat_json(api_key, system_prompt, user_prompt)
        from app.services.shared_usage_service import record_shared_service_usage
        record_shared_service_usage(
            db, tenant_id=tenant_id, provider="google" if gemini_key else "openai", service="campaign_qa",
            operation="generate_bank", quantity=1, unit="request",
            resource_type="campaign", resource_id=str(campaign_id),
        )
        pairs = [p for p in (_clean_pair(raw) for raw in (data or {}).get("pairs") or []) if p]
        if not pairs:
            return False
    except Exception as exc:
        print(f"[CampaignQA] generation failed for campaign {campaign_id}: {exc}")
        return False

    if is_current is not None and not is_current():
        print(f"[CampaignQA] campaign {campaign_id} changed while generating; result discarded")
        return False
    try:
        cursor = db.cursor()
        cursor.execute(
            "DELETE FROM campaign_qa_pairs WHERE tenant_id=%s AND campaign_id=%s",
            (tenant_id, campaign_id),
        )
        cursor.executemany(
            "INSERT INTO campaign_qa_pairs "
            "(tenant_id, campaign_id, question_ta, question_en, answer_ta, answer_en) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            [(tenant_id, campaign_id, *pair) for pair in pairs],
        )
        db.commit()
    except Exception as exc:  # e.g. the campaign was deleted meanwhile
        print(f"[CampaignQA] could not store the bank for campaign {campaign_id}: {exc}")
        try:
            db.rollback()
        except Exception:
            pass
        return False
    # Self-invalidate rather than relying on every caller to remember to --
    # a real call caught this exact gap: a direct generate_qa_bank() call
    # (bypassing campaign_service.py's create/update path, which is the
    # only place that called invalidate_qa_index() separately) left a
    # long-running server process's cache pinned on "no pairs" from an
    # earlier lookup, so a freshly generated bank was silently never used.
    invalidate_qa_index(tenant_id, campaign_id)
    return True


# ---------------------------------------------------------------------------
# BUG-020: campaign create/update used to call generate_qa_bank() inline, so
# every save waited on a synchronous OpenAI request (up to 60 s) and could
# time out at the proxy. Saves now return immediately; the bank is generated
# in a background thread with its own DB connection. Only the newest save's
# result is kept: each schedule bumps a per-campaign version, and a run whose
# version is no longer current discards its result. Deleting a campaign
# cancels any run in flight the same way.
# ---------------------------------------------------------------------------
_GEN_LOCK = threading.Lock()
_GEN_VERSION: dict[tuple[int, int], int] = {}


def _bump_version(tenant_id: int, campaign_id: int) -> int:
    key = (tenant_id, campaign_id)
    with _GEN_LOCK:
        version = _GEN_VERSION.get(key, 0) + 1
        _GEN_VERSION[key] = version
        return version


def _version_is_current(tenant_id: int, campaign_id: int, version: int) -> bool:
    with _GEN_LOCK:
        return _GEN_VERSION.get((tenant_id, campaign_id)) == version


def cancel_qa_generation(tenant_id: int, campaign_id: int) -> None:
    """Make any in-flight generation for this campaign discard its result."""
    _bump_version(tenant_id, campaign_id)


def _run_scheduled(tenant_id: int, campaign_id: int, campaign: dict, version: int) -> None:
    from app.database.db import get_db_connection  # local: avoids an import cycle at startup

    try:
        db = get_db_connection()
    except Exception as exc:
        print(f"[CampaignQA] no DB connection for campaign {campaign_id}: {exc}")
        return
    try:
        generate_qa_bank(
            db, tenant_id, campaign_id, campaign,
            is_current=lambda: _version_is_current(tenant_id, campaign_id, version),
        )
    finally:
        try:
            db.close()
        except Exception:
            pass


def schedule_qa_bank(tenant_id: int, campaign_id: int, campaign: dict) -> threading.Thread:
    """Generate the campaign's Q&A bank in the background; returns immediately."""
    version = _bump_version(tenant_id, campaign_id)
    thread = threading.Thread(
        target=_run_scheduled,
        args=(tenant_id, campaign_id, dict(campaign or {}), version),
        name=f"campaign-qa-{tenant_id}-{campaign_id}",
        daemon=True,
    )
    thread.start()
    return thread


_INDEX_CACHE: dict[tuple[int, int], _BM25Index] = {}
_PAIRS_CACHE: dict[tuple[int, int], list[dict]] = {}


def invalidate_qa_index(tenant_id: int, campaign_id: int) -> None:
    key = (tenant_id, campaign_id)
    _INDEX_CACHE.pop(key, None)
    _PAIRS_CACHE.pop(key, None)


def _load_index(db: Any, tenant_id: int, campaign_id: int, language: str) -> Optional[_BM25Index]:
    key = (tenant_id, campaign_id)
    if key not in _PAIRS_CACHE:
        cursor = db.cursor()
        cursor.execute(
            "SELECT question_ta, question_en, answer_ta, answer_en "
            "FROM campaign_qa_pairs WHERE tenant_id=%s AND campaign_id=%s",
            (tenant_id, campaign_id),
        )
        _PAIRS_CACHE[key] = cursor.fetchall() or []
    pairs = _PAIRS_CACHE[key]
    if not pairs:
        return None
    field = "question_ta" if language == "tamil" else "question_en"
    corpus = [
        Document(str(i), row[field], "campaign_qa", {"index": i})
        for i, row in enumerate(pairs)
    ]
    _INDEX_CACHE[key] = _BM25Index(corpus)
    return _INDEX_CACHE[key]


# Call 327 (9 Oct 2026): the bank -- generated from a cautious campaign prompt --
# answered "what topics will I learn?" with "the counselor can provide the
# latest confirmed syllabus", spoken verbatim, while the knowledge base had the
# full syllabus; a loose match even played the fee deferral for "do you have
# any idea about Prompt Engineering?". A canned answer that only defers to the
# counsellor adds nothing live generation can't say, so it falls through to
# the model, which has the knowledge base (and still defers when it has no fact).
_DEFERRAL_MARKERS = (
    "counselor", "counsellor", "கவுன்சிலர்", "கவுன்சலர்", "கௌன்சிலர்",
)
_DEFERRAL_VERBS = (
    "can't", "cannot", "don't", "do not", "latest", "confirm", "not sure",
    "முடியாது", "தெரியாது", "confirm", "latest",
)


def is_deferral_answer(answer: str) -> bool:
    value = (answer or "").lower()
    return any(m in value for m in _DEFERRAL_MARKERS) and any(v in value for v in _DEFERRAL_VERBS)


def match_qa(
    db: Any, tenant_id: int, campaign_id: int, transcript: str, language: str,
) -> Optional[str]:
    """Returns the pre-written answer (in `language`) for the closest
    matching bank question, or None if there's no bank, no match, or the
    best match isn't confident enough -- callers must fall back to live
    generation in every one of those cases."""
    if is_contact_request(transcript):
        return None
    index = _load_index(db, tenant_id, campaign_id, language)
    if index is None:
        return None
    results = index.query(transcript, top_k=1)
    if not results:
        return None
    score, doc = results[0]
    if score < MATCH_MIN_SCORE:
        return None
    # Defense-in-depth alongside is_contact_request() above and
    # MATCH_MIN_SCORE: a high score can still come entirely from shared
    # function words (Call 123 -- see MINIMUM_MEANINGFUL_OVERLAP's comment).
    # Fail safe to live generation rather than speak a confidently wrong
    # canned answer when the match isn't grounded in real shared content.
    if _meaningful_term_overlap_count(transcript, doc.text) < MINIMUM_MEANINGFUL_OVERLAP:
        return None
    pairs = _PAIRS_CACHE.get((tenant_id, campaign_id)) or []
    pair_index = int(doc.id)
    if pair_index >= len(pairs):
        return None
    field = "answer_ta" if language == "tamil" else "answer_en"
    answer = pairs[pair_index][field]
    if is_deferral_answer(pairs[pair_index].get("answer_en") or "") or is_deferral_answer(answer):
        return None
    return answer
