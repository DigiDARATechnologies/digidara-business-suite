import re
import logging
import unicodedata
from typing import Optional, Tuple
from difflib import SequenceMatcher

from db import get_db_connection

logger = logging.getLogger(__name__)


def _normalize_text(text: str) -> str:
    """Normalize text for fuzzy matching: lowercase, strip punctuation, normalize unicode,
    collapse whitespace, and reduce common plural/singular forms."""
    # Lowercase and normalize unicode accents
    text = text.lower().strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    # Remove punctuation except apostrophes (for whats, it's, etc.)
    text = re.sub(r"[^\w\s']", " ", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    # Normalize common plural/singular to base forms
    words = text.split()
    normalized = []
    for w in words:
        # Remove trailing apostrophe-s
        if w.endswith("'s"):
            w = w[:-2]
        # Common irregulars
        if w in ("announcements", "announcement"):
            normalized.append("announcement")
        elif w in ("policies", "policy"):
            normalized.append("policy")
        elif w in ("updates", "update"):
            normalized.append("update")
        elif w in ("changes", "change", "changed"):
            normalized.append("change")
        elif w in ("rules", "rule", "ruling"):
            normalized.append("rule")
        elif w in ("guidelines", "guideline"):
            normalized.append("guideline")
        elif w in ("documents", "document", "docs", "doc"):
            normalized.append("document")
        elif w in ("handbooks", "handbook"):
            normalized.append("handbook")
        else:
            normalized.append(w)
    return " ".join(normalized)


def _fuzzy_match(word: str, candidates: list) -> float:
    """Return the best similarity ratio (0-1) of word against candidates."""
    best = 0.0
    for c in candidates:
        ratio = SequenceMatcher(None, word, c).ratio()
        if ratio > best:
            best = ratio
    return best


def _tokenize(text: str) -> list:
    """Split normalized text into tokens."""
    return re.findall(r"[a-z0-9]+", text.lower())


class AdminAIChatService:
    """Centralized service for HR knowledge retrieval."""
    
    SOURCE_POLICY = "Policy"
    SOURCE_ANNOUNCEMENT = "Announcement"
    SOURCE_DOCUMENT = "Document"
    
    # Intent constants
    INTENT_LIST_POLICIES = "LIST_POLICIES"
    INTENT_LIST_ANNOUNCEMENTS = "LIST_ANNOUNCEMENTS"
    INTENT_SEARCH_POLICY = "SEARCH_POLICY"
    INTENT_SEARCH_ANNOUNCEMENT = "SEARCH_ANNOUNCEMENT"
    INTENT_SEARCH_DOCUMENT = "SEARCH_DOCUMENT"
    
    # Patterns for intent detection
    POLICY_LIST_PATTERNS = [
        r'\b(show|share|list|get|display|give)\s+(all\s+)?(the\s+)?(company\s+)?polic(y|ies)\b',
        r'\b(company|our)\s+polic(y|ies)(\s+(please|list|all|show))?\b',
        r'\b(show|list)\s+(me\s+)?(all\s+)?polic(y|ies)\b',
        r'\bcan\s+you\s+(share|show|tell|give)\s+(me\s+)?(the\s+)?(company\s+)?polic',
    ]
    
    ANNOUNCEMENT_LIST_PATTERNS = [
        r'\b(show|share|list|get|display|give)\s+(all\s+)?(the\s+)?(latest\s+|recent\s+)?announcements\b',
        r'\b(latest|recent|new)\s+announcements\b',
        r'\b(show|list)\s+(me\s+)?(all\s+)?announcements\b',
        r'\bcan\s+you\s+(share|show|tell|give)\s+(me\s+)?(the\s+)?announcements?\b',
    ]
    
    POLICY_SEARCH_PATTERNS = [
        r'\b(what|tell|explain|describe)\s+(is|are|was|were)\s+(the\s+)?(company\s+)?',
        r'\bhow\s+(do|does|can|should|to)\b',
        r'\b(find|search|look\s+for)\s+(the\s+)?(policy|policies)\s+(on|for|about)\b',
        r'\bleave\s+policy\b',
        r'\battendance\s+(policy|timings?|rules?)\b',
        r'\bprobation\s+period\b',
    ]
    
    ANNOUNCEMENT_SEARCH_PATTERNS = [
        r'\b(what|tell|explain)\s+(is|are|was|were)\s+(the\s+)?(latest\s+)?announcement',
        r'\b(find|search|look\s+for)\s+(the\s+)?announcement\s+(on|for|about)\b',
        r'\bwhat\s+(is|are)\s+(the\s+)?(latest|new|recent)\s+updates?\b',
    ]
    
    DOCUMENT_SEARCH_PATTERNS = [
        r'\b(show|find|get|open|view|display)\s+(the\s+)?(employee\s+)?(handbook|document|doc|pdf|file)\b',
        r'\b(employee\s+)?(handbook|document|doc|pdf|file)\s+(please|search|find)\b',
    ]
    
    # Semantic intent reference phrases – used for similarity scoring
    SEMANTIC_INTENTS = {
        INTENT_LIST_POLICIES: [
            "show all policies",
            "list company policies",
            "share the policies",
            "what are the hr policies",
            "company rules and guidelines",
            "latest policy updates",
            "recent policy changes",
            "policy documents",
            "hr policies",
            "company guidelines",
            "show policy updates",
            "recent policies",
            "latest policies",
            "company rules",
        ],
        INTENT_LIST_ANNOUNCEMENTS: [
            "show latest announcements",
            "recent announcements",
            "newest announcements",
            "company updates",
            "what is new",
            "any new announcements",
            "recent updates",
            "what changed recently",
            "latest company updates",
            "any announcements",
            "any updates",
            "recently added announcements",
            "show announcements",
            "what's new",
        ],
        INTENT_SEARCH_POLICY: [
            "what is the leave policy",
            "tell me about attendance policy",
            "how does probation work",
            "explain the travel policy",
            "find policy on remote work",
            "what are the attendance timings",
            "search for policy about benefits",
            "probation period rules",
        ],
        INTENT_SEARCH_ANNOUNCEMENT: [
            "what is the latest announcement",
            "tell me the recent announcement",
            "search announcement about holiday",
            "find update on company event",
            "what was announced recently",
            "latest announcement details",
        ],
        INTENT_SEARCH_DOCUMENT: [
            "show employee handbook",
            "find the policy document",
            "open the pdf file",
            "where is the handbook",
            "show document about benefits",
            "employee handbook pdf",
        ],
    }
    
    # Keyword anchors – if any of these tokens appear, boost the corresponding intent
    INTENT_KEYWORDS = {
        INTENT_LIST_POLICIES: {"policy", "policies", "rule", "rules", "guideline", "guidelines", "hr", "document", "documents"},
        INTENT_LIST_ANNOUNCEMENTS: {"announcement", "announcements", "update", "updates", "new", "recent", "changed", "change", "news"},
        INTENT_SEARCH_POLICY: {"policy", "policies", "rule", "probation", "attendance", "leave", "travel", "remote"},
        INTENT_SEARCH_ANNOUNCEMENT: {"announcement", "announcements", "update", "updates", "recent", "latest"},
        INTENT_SEARCH_DOCUMENT: {"document", "documents", "handbook", "pdf", "file", "doc"},
    }

    @classmethod
    def detect_intent_semantic(cls, message: str) -> Tuple[str, float]:
        """Score similarity of message against intent reference phrases.
        
        Returns a tuple of (intent, confidence_score).
        Confidence is a float between 0 and 1.
        """
        normalized = _normalize_text(message)
        tokens = set(_tokenize(normalized))
        msg_lower = message.lower().strip()
        
        scores = {}
        for intent, phrases in cls.SEMANTIC_INTENTS.items():
            best_semantic = 0.0
            for phrase in phrases:
                ratio = SequenceMatcher(None, normalized, _normalize_text(phrase)).ratio()
                if ratio > best_semantic:
                    best_semantic = ratio
            keyword_boost = 0.0
            intent_kw = cls.INTENT_KEYWORDS.get(intent, set())
            if tokens and intent_kw:
                overlap = tokens & intent_kw
                keyword_boost = len(overlap) / max(len(intent_kw), 1) * 0.3
            scores[intent] = min(1.0, best_semantic + keyword_boost)
        
        # Regex fallback for high-confidence matches
        # Check SEARCH_DOCUMENT patterns first (more specific than LIST_POLICIES)
        for pattern in [
            r'\b(show|find|get|open|view|display|search\s+for)\s+(the\s+)?(employee\s+)?(handbook|document|doc|pdf|file)\b',
            r'\b(employee\s+)?(handbook|document|doc|pdf|file)\s+(please|search|find|show)\b',
            r'\b(policy|policies)\s+(document|doc|pdf|file)\b',
            r'\b(leave|attendance|travel|remote|probation)\s+(policy\s+)?(document|doc|pdf|file)\b',
        ]:
            if re.search(pattern, msg_lower):
                scores[cls.INTENT_SEARCH_DOCUMENT] = max(scores.get(cls.INTENT_SEARCH_DOCUMENT, 0), 0.95)
        
        for pattern in [
            r'\b(show|share|list|get|display|give)\s+(all\s+)?(the\s+)?(company\s+)?polic(y|ies)',
            r'\b(company|our)\s+polic(y|ies)(\s+(please|list|all|show))?',
            r'\b(show|list)\s+(me\s+)?(all\s+)?polic(y|ies)',
            r'\bcan\s+you\s+(share|show|tell|give)\s+(me\s+)?(the\s+)?(company\s+)?polic',
            r'\b(policy|policies)\s+(updates?|changes?)\b',
            r'\b(latest|recent|new)\s+(company\s+)?(polic(y|ies)|rules?)\b',
            r'\b(company|our)\s+rules?\b',
            r'\b(hr|human resources)\s+polic(y|ies)\b',
        ]:
            if re.search(pattern, msg_lower):
                scores[cls.INTENT_LIST_POLICIES] = max(scores.get(cls.INTENT_LIST_POLICIES, 0), 0.95)
        
        for pattern in [
            r'\b(show|share|list|get|display|give)\s+(all\s+)?(the\s+)?(latest\s+|recent\s+|new\s+)?announcements?\b',
            r'\b(latest|recent|new|recently\s+added)\s+announcements?\b',
            r'\b(show|list)\s+(me\s+)?(all\s+)?announcements?\b',
            r'\bcan\s+you\s+(share|show|tell|give)\s+(me\s+)?(the\s+)?announcements?\b',
            r'\b(recent|latest|new)\s+(company\s+)?updates?\b',
            r"\bwhat('?s|\s+is)\s+new\b",
            r'\bany\s+(new\s+)?(announcements?|updates?)\b',
            r'\bwhat\s+changed\s+recently\b',
            r'\bannouncements?\s+(please|list|all|latest|recent)\b',
        ]:
            if re.search(pattern, msg_lower):
                scores[cls.INTENT_LIST_ANNOUNCEMENTS] = max(scores.get(cls.INTENT_LIST_ANNOUNCEMENTS, 0), 0.95)
        
        best_intent = max(scores, key=scores.get)
        best_score = scores[best_intent]
        
        if best_score < 0.3:
            if re.search(r'\b(announcement|update|news|new|recent)\b', msg_lower):
                best_intent = cls.INTENT_LIST_ANNOUNCEMENTS
                best_score = max(best_score, 0.5)
            elif re.search(r'\b(polic|rule|guideline|hr)\b', msg_lower):
                best_intent = cls.INTENT_LIST_POLICIES
                best_score = max(best_score, 0.5)
            else:
                best_intent = cls.INTENT_SEARCH_POLICY
                best_score = max(best_score, 0.4)
        
        logger.info("Detected semantic intent: %s (confidence: %.2f)", best_intent, best_score)
        return best_intent, best_score

    @classmethod
    def detect_intent(cls, message: str) -> str:
        """Detect the intent from the user message (backward-compatible wrapper)."""
        intent, _ = cls.detect_intent_semantic(message)
        return intent

    @classmethod
    def list_all_policies(cls, tenant_id: int) -> Optional[dict]:
        """List all published company policies for this tenant."""
        logger.info("Knowledge source used: company_policies (LIST_POLICIES)")
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, title, content FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE "
                "ORDER BY updated_at DESC, id DESC LIMIT 50",
                (tenant_id,)
            )
            policies = cursor.fetchall()
            if not policies:
                logger.info("No active policies found for tenant_id=%s", tenant_id)
                # Definitive empty state for a listing request: say so plainly
                # instead of the generic "couldn't find specific information"
                # fallback, which reads like a failed search.
                return {
                    "answer": "No company policies have been published yet. "
                              "An authorized administrator can publish them from the Policies screen.",
                    "source_type": cls.SOURCE_POLICY,
                    "source_name": "Company Policies"
                }
            
            policy_list = "\n".join([f"• {p['title']}" for p in policies])
            answer = f"Here are the active company policies:\n\n{policy_list}"
            if len(policies) == 50:
                answer += "\n\n(Showing up to 50 policies. Contact HR for complete list.)"
            
            logger.info("Response generated: listed %d policies", len(policies))
            return {
                "answer": answer,
                "source_type": cls.SOURCE_POLICY,
                "source_name": "Company Policies"
            }
        finally:
            cursor.close()
            conn.close()

    @classmethod
    def list_all_announcements(cls, tenant_id: int) -> Optional[dict]:
        """List latest published announcements for this tenant, ordered by published_at DESC, LIMIT 10."""
        logger.info("Knowledge source used: announcements (LIST_ANNOUNCEMENTS)")
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, title, message, urgency, published_at FROM announcements "
                "WHERE tenant_id=%s AND status='Published' "
                "ORDER BY COALESCE(published_at, created_at) DESC LIMIT 10",
                (tenant_id,)
            )
            announcements = cursor.fetchall()
            if not announcements:
                logger.info("No published announcements found for tenant_id=%s", tenant_id)
                # Same empty-state contract as list_all_policies.
                return {
                    "answer": "No announcements have been published yet. "
                              "An authorized administrator can publish one from the Announcements screen.",
                    "source_type": cls.SOURCE_ANNOUNCEMENT,
                    "source_name": "Company Announcements"
                }
            
            ann_lines = []
            for a in announcements:
                date_str = ""
                if a.get('published_at'):
                    date_str = f" ({a['published_at']})"
                ann_lines.append(f"• {a['title']}{date_str}")
            announcement_list = "\n".join(ann_lines)
            answer = f"Here are the latest announcements:\n\n{announcement_list}"
            
            logger.info("Response generated: listed %d announcements", len(announcements))
            return {
                "answer": answer,
                "source_type": cls.SOURCE_ANNOUNCEMENT,
                "source_name": "Company Announcements"
            }
        finally:
            cursor.close()
            conn.close()

    @classmethod
    @classmethod
    def retrieve_policies(cls, query_text: str, tenant_id: int) -> Optional[dict]:
        """Search published company policies for relevant content."""
        logger.info("Knowledge source used: company_policies (SEARCH_POLICY)")
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, title, content FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE "
                "ORDER BY updated_at DESC, id DESC LIMIT 50",
                (tenant_id,)
            )
            policies = cursor.fetchall()
            if not policies:
                return None
            stop_words = {"what", "does", "our", "the", "company", "policy", "show", 
                         "about", "with", "from", "is", "are", "can", "how", "do", "i"}
            terms = [t for t in re.findall(r'[a-z0-9]{3,}', query_text.lower()) 
                    if t not in stop_words]
            matches = []
            for policy in policies:
                policy_text = (str(policy['title']) + ' ' + str(policy['content'])).lower()
                if not terms or any(term in policy_text for term in terms):
                    matches.append(policy)
            if not matches:
                return None
            best = matches[0]
            logger.info("Response generated: found policy '%s'", best['title'])
            return {
                "answer": f"{best['title']}\n\n{best['content']}",
                "source_type": cls.SOURCE_POLICY,
                "source_name": best['title']
            }
        finally:
            cursor.close()
            conn.close()
    
    @staticmethod
    def _get_tenant_id() -> int:
        from flask import g
        tenant_id = getattr(g, "tenant_id", None)
        if tenant_id is None:
            raise ValueError("Tenant context not available")
        return tenant_id 
    @classmethod
    def retrieve_announcements(cls, query_text: str, tenant_id: int) -> Optional[dict]:
        """Retrieve published announcements for this tenant."""
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, title, message, urgency, published_at FROM announcements "
                "WHERE tenant_id=%s AND status='Published' "
                "ORDER BY COALESCE(published_at, created_at) DESC LIMIT 20",
                (tenant_id,)
            )
            announcements = cursor.fetchall()
            if not announcements:
                return None
            stop_words = {"what", "does", "our", "the", "company", "announcement", "show",
                         "about", "with", "from", "is", "are", "can", "how", "do", "i",
                         "latest", "recent", "update", "notice"}
            terms = [t for t in re.findall(r'[a-z0-9]{3,}', query_text.lower()) 
                    if t not in stop_words]
            matches = []
            for ann in announcements:
                ann_text = (str(ann['title']) + ' ' + str(ann['message'])).lower()
                if not terms or any(term in ann_text for term in terms):
                    matches.append(ann)
            if not matches:
                if re.search(r'\b(announcement|announcements|update|notice)\b', query_text.lower()):
                    if announcements:
                        best = announcements[0]
                        date_str = ""
                        if best.get('published_at'):
                            date_str = f" (Published: {best['published_at']})"
                        logger.info("Response generated: found latest announcement '%s'", best['title'])
                        return {
                            "answer": f"Latest announcement: {best['title']}{date_str}\n\n{best['message']}",
                            "source_type": cls.SOURCE_ANNOUNCEMENT,
                            "source_name": best['title']
                        }
                return None
            best = matches[0]
            date_str = ""
            if best.get('published_at'):
                date_str = f" (Published: {best['published_at']})"
            logger.info("Response generated: found announcement '%s'", best['title'])
            return {
                "answer": f"{best['title']}{date_str}\n\n{best['message']}",
                "source_type": cls.SOURCE_ANNOUNCEMENT,
                "source_name": best['title']
            }
        finally:
            cursor.close()
            conn.close()

    @classmethod
    def retrieve_documents(cls, query_text: str, tenant_id: int) -> Optional[dict]:
        """Search for policy attachments and employee documents."""
        logger.info("Knowledge source used: documents (SEARCH_DOCUMENT)")
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, title, attachment_name FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE AND attachment_name IS NOT NULL "
                "ORDER BY updated_at DESC LIMIT 20",
                (tenant_id,)
            )
            policy_docs = cursor.fetchall()
            cursor.execute(
                "SELECT id, employee_id, document_name FROM employee_documents "
                "WHERE tenant_id=%s AND document_name IS NOT NULL "
                "ORDER BY uploaded_at DESC LIMIT 20",
                (tenant_id,)
            )
            employee_docs = cursor.fetchall()
            all_docs = policy_docs + employee_docs
            if not all_docs:
                return None
            stop_words = {"what", "does", "our", "the", "document", "show", "about",
                         "with", "from", "is", "are", "can", "how", "do", "i", "file",
                         "pdf", "doc", "handbook"}
            terms = [t for t in re.findall(r'[a-z0-9]{3,}', query_text.lower()) 
                    if t not in stop_words]
            matches = []
            for doc in all_docs:
                doc_name = str(doc.get('attachment_name') or doc.get('document_name') or '').lower()
                if not terms or any(term in doc_name for term in terms):
                    matches.append(doc)
            if not matches:
                if re.search(r'\b(document|handbook|pdf|file)\b', query_text.lower()):
                    if all_docs:
                        best = all_docs[0]
                        doc_name = best.get('attachment_name') or best.get('document_name') or 'Document'
                        return {
                            "answer": f"Available document: {doc_name}. Download to view contents.",
                            "source_type": cls.SOURCE_DOCUMENT,
                            "source_name": doc_name
                        }
                return None
            best = matches[0]
            doc_name = best.get('attachment_name') or best.get('document_name') or 'Document'
            return {
                "answer": f"Document found: {doc_name}. Download to view full contents.",
                "source_type": cls.SOURCE_DOCUMENT,
                "source_name": doc_name
            }
        finally:
            cursor.close()
            conn.close()
    
    @classmethod
    def search_knowledge(cls, message: str, tenant_id: int) -> Optional[dict]:
        """Route query based on detected semantic intent."""
        intent, confidence = cls.detect_intent_semantic(message)
        logger.info("Detected intent: %s (confidence: %.2f)", intent, confidence)
        
        if intent == cls.INTENT_LIST_POLICIES:
            return cls.list_all_policies(tenant_id)
        elif intent == cls.INTENT_LIST_ANNOUNCEMENTS:
            return cls.list_all_announcements(tenant_id)
        elif intent == cls.INTENT_SEARCH_POLICY:
            policy_result = cls.retrieve_policies(message, tenant_id)
            if policy_result:
                return policy_result
            announcement_result = cls.retrieve_announcements(message, tenant_id)
            if announcement_result:
                return announcement_result
            return cls.retrieve_documents(message, tenant_id)
        elif intent == cls.INTENT_SEARCH_ANNOUNCEMENT:
            announcement_result = cls.retrieve_announcements(message, tenant_id)
            if announcement_result:
                return announcement_result
            policy_result = cls.retrieve_policies(message, tenant_id)
            if policy_result:
                return policy_result
            return cls.retrieve_documents(message, tenant_id)
        elif intent == cls.INTENT_SEARCH_DOCUMENT:
            document_result = cls.retrieve_documents(message, tenant_id)
            if document_result:
                return document_result
            policy_result = cls.retrieve_policies(message, tenant_id)
            if policy_result:
                return policy_result
            return cls.retrieve_announcements(message, tenant_id)
        
        # Fallback: try all sources
        policy_result = cls.retrieve_policies(message, tenant_id)
        if policy_result:
            return policy_result
        announcement_result = cls.retrieve_announcements(message, tenant_id)
        if announcement_result:
            return announcement_result
        return cls.retrieve_documents(message, tenant_id)
    
    @classmethod
    def handle_query(cls, message: str) -> dict:
        """Main entry point for handling user queries."""
        if not message or not message.strip():
            return {"success": False, "error": "Message is required"}
        message = message.strip()[:1000]
        # Admin prompts may contain employee, payroll, or other HR data. Keep
        # observability without placing prompt content in application logs.
        logger.info("Admin AI request received message_length=%s", len(message))
        
        tenant_id = cls._get_tenant_id()
        result = cls.search_knowledge(message, tenant_id)
        if result:
            return {
                "success": True,
                "answer": result["answer"],
                "source_type": result["source_type"],
                "source_name": result["source_name"]
            }
        logger.info("Response generated: no matching knowledge found")
        return {
            "success": True,
            "answer": "I couldn't find specific information about that topic in the available policies, announcements, or documents. Please contact your HR administrator for assistance.",
            "source_type": None,
            "source_name": None
        }
