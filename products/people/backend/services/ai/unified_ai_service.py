import re
import logging
from datetime import date, datetime
from typing import Optional, Dict, Any, List, Tuple
from difflib import SequenceMatcher

from db import get_db_connection
from services.ai.providers import get_provider_registry, BaseProvider, stem_token

logger = logging.getLogger(__name__)


def _normalize_text(text: str) -> str:
    """Normalize text for fuzzy matching."""
    import unicodedata
    text = text.lower().strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s']", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _tokenize(text: str) -> List[str]:
    """Split text into meaningful tokens."""
    stop_words = {
        "what", "does", "our", "the", "company", "show", "about", "with",
        "from", "is", "are", "can", "how", "do", "i", "me", "my", "please",
        "tell", "give", "list", "display", "share", "get", "find", "for",
        "of", "in", "on", "at", "to", "a", "an", "this", "that", "it", "its"
    }
    tokens = re.findall(r"[a-z0-9]{3,}", text.lower())
    return [t for t in tokens if t not in stop_words]


def _parse_datetime(raw) -> Optional[datetime]:
    """Parse metadata date fields (datetime, date, or common string formats)."""
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=None) if raw.tzinfo else raw
    if isinstance(raw, date):
        return datetime(raw.year, raw.month, raw.day)
    if not raw:
        return None
    candidate = str(raw).strip().replace("T", " ")
    if not candidate:
        return None
    for fmt in (None, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            parsed = datetime.fromisoformat(candidate) if fmt is None else datetime.strptime(candidate, fmt)
        except ValueError:
            continue
        return parsed.replace(tzinfo=None) if parsed.tzinfo else parsed
    return None


class UnifiedAIService:
    """
    Unified AI Gateway for DigiDARA.
    Single endpoint for all natural-language questions across all modules.
    Retrieval fans out to every registered provider (P2.2); a central ranker
    (P2.1) orders the aggregated chunks and sources are attributed per chunk
    (P2.3). No embeddings or vector search yet (P2.4+).
    """
    
    INTENT_LIST_POLICIES = "LIST_POLICIES"
    INTENT_LIST_ANNOUNCEMENTS = "LIST_ANNOUNCEMENTS"
    INTENT_SEARCH_POLICY = "SEARCH_POLICY"
    INTENT_SEARCH_LEAVE = "SEARCH_LEAVE"
    INTENT_SEARCH_ATTENDANCE = "SEARCH_ATTENDANCE"
    INTENT_SEARCH_PAYROLL = "SEARCH_PAYROLL"
    INTENT_SEARCH_RECRUITMENT = "SEARCH_RECRUITMENT"
    INTENT_SEARCH_PERFORMANCE = "SEARCH_PERFORMANCE"
    INTENT_SEARCH_TRAINING = "SEARCH_TRAINING"
    INTENT_SEARCH_BENEFITS = "SEARCH_BENEFITS"
    INTENT_SEARCH_TASKS = "SEARCH_TASKS"
    INTENT_SEARCH_EMPLOYEE = "SEARCH_EMPLOYEE"
    INTENT_SEARCH_ANNOUNCEMENT = "SEARCH_ANNOUNCEMENT"
    INTENT_SEARCH_DOCUMENT = "SEARCH_DOCUMENT"
    INTENT_GENERAL = "GENERAL"
    
    SEMANTIC_INTENTS = {
        INTENT_LIST_POLICIES: [
            "show all policies", "list company policies", "share the policies",
            "what are the hr policies", "company rules and guidelines",
            "latest policy updates", "recent policy changes", "policy documents",
            "hr policies", "company guidelines", "recent policies", "latest policies",
            "company rules", "policy updates", "recent policies", "latest policies",
            "company rules", "company guidelines", "policy documents", "hr policies",
        ],
        INTENT_LIST_ANNOUNCEMENTS: [
            "show latest announcements", "recent announcements", "newest announcements",
            "company updates", "what is new", "any new announcements", "recent updates",
            "what changed recently", "latest company updates", "any announcements",
            "any updates", "recently added announcements", "show announcements",
        ],
        INTENT_SEARCH_LEAVE: [
            "how many leaves do i have", "apply for leave", "leave balance",
            "leave request", "approve leave", "leave policy", "casual leave",
            "sick leave", "earned leave", "leave types", "leave approval",
        ],
        INTENT_SEARCH_ATTENDANCE: [
            "my attendance", "attendance summary", "check in", "check out",
            "who is absent today", "attendance report", "working hours",
            "attendance timings", "late arrival", "overtime",
        ],
        INTENT_SEARCH_PAYROLL: [
            "my salary", "payroll summary", "salary slip", "payslip",
            "salary breakdown", "net pay", "gross pay", "deductions",
            "payroll history", "salary payment",
        ],
        INTENT_SEARCH_RECRUITMENT: [
            "open positions", "job openings", "hiring", "recruitment",
            "new jobs", "career opportunities", "join our team",
        ],
        INTENT_SEARCH_PERFORMANCE: [
            "performance review", "my performance", "review period",
            "rating", "performance appraisal", "feedback",
        ],
        INTENT_SEARCH_TRAINING: [
            "training courses", "learning", "upcoming training",
            "skill development", "certification", "workshop",
        ],
        INTENT_SEARCH_BENEFITS: [
            "health insurance", "medical coverage", "benefits",
            "employee benefits", "medical claims", "insurance",
        ],
        INTENT_SEARCH_TASKS: [
            "my tasks", "pending tasks", "task list",
            "assignments", "to do", "deadline",
        ],
        INTENT_SEARCH_EMPLOYEE: [
            "employee directory", "find employee", "who is", "employee details",
            "staff list", "team members", "colleague", "contact",
        ],
        INTENT_SEARCH_POLICY: [
            "what is the policy", "policy details", "policy information",
            "specific policy", "policy about", "policy on",
        ],
        INTENT_SEARCH_ANNOUNCEMENT: [
            "announcement details", "specific announcement",
            "announcement about", "announcement on",
        ],
        INTENT_SEARCH_DOCUMENT: [
            "employee handbook", "document", "upload", "download",
            "file", "pdf", "policy document", "attachment",
        ],
    }
    
    def __init__(self):
        self._providers = get_provider_registry()

    @classmethod
    def detect_intent_semantic(cls, message: str) -> Tuple[str, float]:
        """Score similarity of message against intent reference phrases."""
        normalized = _normalize_text(message)
        msg_lower = message.lower().strip()
        scores = {}
        for intent, phrases in cls.SEMANTIC_INTENTS.items():
            best_score = 0.0
            for phrase in phrases:
                ratio = SequenceMatcher(None, normalized, _normalize_text(phrase)).ratio()
                if ratio > best_score:
                    best_score = ratio
            scores[intent] = min(1.0, best_score)
        keyword_patterns = {
            cls.INTENT_LIST_POLICIES: r"\b(show|share|list|get|display|give)\s+(all\s+)?(the\s+)?(company\s+)?polic(y|ies)\b",
            cls.INTENT_LIST_ANNOUNCEMENTS: r"\b(show|share|list|get|display|give)\s+(all\s+)?(the\s+)?(latest\s+|recent\s+|new\s+)?announcements?\b",
            cls.INTENT_SEARCH_LEAVE: r"\b(leave|pto|time off|vacation)\b",
            cls.INTENT_SEARCH_ATTENDANCE: r"\b(attendance|checkin|check-in|check out|check-out|absent|present|late|overtime)\b",
            cls.INTENT_SEARCH_PAYROLL: r"\b(salary|payroll|payslip|pay slip|net pay|gross pay|deduction|ctc)\b",
            cls.INTENT_SEARCH_EMPLOYEE: r"\b(employee|staff|colleague|team member|directory)\b",
            cls.INTENT_SEARCH_RECRUITMENT: r"\b(recruit|hiring|job opening|position|candidate|vacanc)\b",
            cls.INTENT_SEARCH_PERFORMANCE: r"\b(performance|review|rating|appraisal|feedback)\b",
            cls.INTENT_SEARCH_TRAINING: r"\b(training|learning|course|certification|workshop|skill)\b",
            cls.INTENT_SEARCH_BENEFITS: r"\b(benefit|insurance|medical|healthcare|coverage|claim)\b",
            cls.INTENT_SEARCH_TASKS: r"\b(task|assignment|todo|to-do|deadline|pending)\b",
            cls.INTENT_SEARCH_POLICY: r"\b(policy)\b",
            cls.INTENT_SEARCH_ANNOUNCEMENT: r"\b(announcement)\b",
            cls.INTENT_SEARCH_DOCUMENT: r"\b(document|handbook|pdf|attachment|file|upload|download)\b",
        }
        for intent, pattern in keyword_patterns.items():
            if re.search(pattern, msg_lower):
                scores[intent] = max(scores.get(intent, 0), 0.9)
        best_intent = max(scores, key=scores.get)
        best_score = scores[best_intent]
        if best_score < 0.25:
            best_intent = cls.INTENT_GENERAL
            best_score = max(best_score, 0.4)
        logger.info("Detected semantic intent: %s (confidence: %.2f)", best_intent, best_score)
        logger.info("Semantic classification received message_length=%s", len(message))
        return best_intent, best_score

    def _get_relevant_providers(self, intent: str):
        """Return ALL registered providers (P2.2 fan-out retrieval).

        Retrieval is no longer gated by the detected intent: every provider
        contributes candidate chunks and the central ranker decides what
        survives. ``intent`` stays in the signature for observability and
        backward compatibility (tests patch this method to inject providers).
        """
        return list(self._providers.values())

    def _recency_bonus(self, metadata: Dict[str, Any]) -> float:
        """Recency bonus from metadata timestamps: <=7d 0.10, <=30d 0.05, <=90d 0.02."""
        for key in ("updated_at", "published_at", "created_at", "uploaded_at", "date"):
            parsed = _parse_datetime(metadata.get(key))
            if parsed is None:
                continue
            days = (datetime.now() - parsed).days
            if days <= 7:
                return 0.10
            if days <= 30:
                return 0.05
            if days <= 90:
                return 0.02
            return 0.0
        return 0.0

    def _phrase_bonus(self, query_norm: str, query_tokens: List[str], text_norm: str) -> float:
        """Exact-phrase bonus: full query phrase 0.25; longest query n-gram (n>=2) up to 0.20."""
        if not query_tokens or not text_norm:
            return 0.0
        if query_norm and query_norm in text_norm:
            return 0.25
        total = len(query_tokens)
        for size in range(min(total, 4), 1, -1):
            for start in range(0, total - size + 1):
                gram = " ".join(query_tokens[start:start + size])
                if gram in text_norm:
                    return min(0.20, 0.08 * (size - 1))
        return 0.0

    def _score_chunk(self, query_tokens: List[str], query_norm: str, chunk: Dict[str, Any]):
        """Composite score = keyword_overlap + exact_phrase_bonus + recency_bonus.

        Returns ``(score, rank_key)``: ``score`` is the capped composite used for
        reporting/confidence; ``rank_key = (keyword_overlap, bonuses)`` is used
        for ordering so content relevance dominates — bonuses only break ties
        between equally relevant chunks (keyword overlap saturates at the 1.0
        cap, so a scalar alone cannot express tie-breaking).
        """
        metadata = chunk.get("metadata") or {}
        title = str(metadata.get("title") or metadata.get("name") or "")
        text_norm = _normalize_text(f"{title} {chunk.get('text', '') or ''}")
        if not text_norm:
            return 0.0, (0.0, 0.0)
        content_tokens = {stem_token(t) for t in _tokenize(text_norm)}
        matched = 0
        for token in query_tokens:
            stemmed = stem_token(token)
            if stemmed in content_tokens or (len(stemmed) >= 5 and stemmed in text_norm):
                matched += 1
        keyword_overlap = matched / len(query_tokens)
        bonuses = (
            self._phrase_bonus(query_norm, query_tokens, text_norm)
            + self._recency_bonus(metadata)
        )
        score = round(min(1.0, max(0.0, keyword_overlap + bonuses)), 4)
        return score, (keyword_overlap, bonuses)

    def _rank_results(self, all_chunks, query: str = ""):
        """Rank chunks with the composite score, dedupe, and return the top matches.

        Chunks whose recomputed score is 0 (no content-bearing token matched,
        no recency signal) keep their provider-assigned score: the ranker has
        no signal, so it must not clobber provider ordering.
        """
        if not all_chunks:
            return []
        query_norm = _normalize_text(query or "")
        query_tokens = _tokenize(query_norm)
        for chunk in all_chunks:
            if query_tokens:
                score, rank_key = self._score_chunk(query_tokens, query_norm, chunk)
                if score > 0:
                    chunk["score"] = score
                    chunk["_rank_key"] = rank_key
                    continue
            # No query tokens or zero signal: fall back to the provider score.
            chunk["_rank_key"] = (chunk.get("score", 0.0) or 0.0, 0.0)
        # Without scorable query tokens (e.g. "what is new"), keep provider scores.
        all_chunks.sort(key=lambda c: (c.get("_rank_key", (0.0, 0.0)), c.get("score", 0.0)), reverse=True)
        seen = set()
        unique = []
        for chunk in all_chunks:
            text_norm = re.sub(r"\s+", " ", chunk.get("text", "").lower().strip())[:100]
            if text_norm not in seen:
                seen.add(text_norm)
                unique.append(chunk)
        return unique[:15]

    def _generate_answer(self, query, chunks):
        """Generate a grounded answer from retrieved chunks."""
        if not chunks:
            return "", 0.0
        scores = [c.get("score", 0) for c in chunks if c.get("score", 0) > 0]
        avg_conf = sum(scores) / len(scores) if scores else 0.5
        max_conf = max(scores) if scores else 0.5
        confidence = 0.6 * max_conf + 0.4 * avg_conf
        top = chunks[:5]
        if len(top) == 1:
            answer = top[0].get("text", "")
        else:
            sections = [c.get("text", "").strip() for c in top if c.get("text", "").strip()]
            answer = "\n\n---\n\n".join(sections)
        return answer, round(confidence, 4)

    def _build_source_list(self, chunks):
        """Build a list of unique sources from chunks."""
        sources = []
        seen = set()
        for chunk in chunks:
            src = chunk.get("source", "Unknown")
            if src not in seen:
                seen.add(src)
                metadata = chunk.get("metadata", {}) or {}
                sources.append({
                    "name": src,
                    "type": chunk.get("source_type", "unknown"),
                    "title": metadata.get("title") or metadata.get("name") or src,
                    "metadata": metadata,
                })
        return sources

    def handle_query(self, message: str, tenant_id: int) -> Dict[str, Any]:
        """Main entry point for the unified AI gateway."""
        if not message or not message.strip():
            return {"success": False, "error": "Message is required", "answer": None, "confidence": 0, "sources": []}
        message = message.strip()[:1000]
        logger.info("Unified AI request received message_length=%s", len(message))
        intent, intent_confidence = self.detect_intent_semantic(message)
        # P2.2: fan-out retrieval across all providers; intent is informational.
        providers = self._get_relevant_providers(intent)
        all_chunks = []
        for provider in providers:
            try:
                result = provider.retrieve(message, tenant_id)
                if result and result.get("chunks"):
                    for chunk in result["chunks"]:
                        chunk["source"] = result.get("source", provider.source_name)
                        chunk["source_type"] = result.get("source_type", provider.source_type)
                    all_chunks.extend(result["chunks"])
            except Exception:
                logger.warning("provider_failed source=%s", provider.source_name)
        ranked_chunks = self._rank_results(all_chunks, message)
        answer, confidence = self._generate_answer(message, ranked_chunks)
        sources = self._build_source_list(ranked_chunks)
        if not answer:
            return {
                "success": True,
                "answer": "I couldn't find specific information about that topic. Please try rephrasing your question or contact your HR administrator.",
                "confidence": 0.0,
                "sources": [],
                "intent": intent,
                "intent_confidence": intent_confidence,
            }
        return {
            "success": True,
            "answer": answer,
            "confidence": confidence,
            "sources": sources,
            "intent": intent,
            "intent_confidence": intent_confidence,
        }
