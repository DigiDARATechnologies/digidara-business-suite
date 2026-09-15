from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional


def stem_token(token: str) -> str:
    """Light suffix stem so 'policies' matches 'policy' and 'announcements'
    matches 'announcement'. Intentionally simple for P2 (no real stemmer,
    embeddings, or vector search yet)."""
    if len(token) <= 3:
        return token
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("es") and len(token) > 4 and not token.endswith("ses"):
        return token[:-2]
    if token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


class BaseProvider(ABC):
    """Base class for all AI data providers."""
    
    @property
    @abstractmethod
    def source_name(self) -> str:
        """Return the name of this provider source."""
        pass
    
    @property
    @abstractmethod
    def source_type(self) -> str:
        """Return the type identifier for this provider."""
        pass
    
    @abstractmethod
    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve relevant data for the given query.
        
        Returns:
            {
                "chunks": [
                    {
                        "text": "relevant content snippet",
                        "metadata": {"field": "value"},
                        "score": 0.95
                    }
                ],
                "source": "ProviderName",
                "source_type": "policy|announcement|document|leave|attendance|payroll|..."
            }
            or None if no relevant data found.
        """
        pass
    
    def _normalize_query(self, query: str) -> str:
        """Normalize query text for consistent matching."""
        import re
        import unicodedata
        text = query.lower().strip()
        text = unicodedata.normalize("NFKD", text)
        text = "".join(c for c in text if not unicodedata.combining(c))
        text = re.sub(r"[^\w\s]", " ", text)
        return re.sub(r"\s+", " ", text).strip()
    
    def _tokenize(self, text: str) -> List[str]:
        """Split text into meaningful tokens."""
        import re
        stop_words = {
            "what", "does", "our", "the", "company", "show", "about", "with",
            "from", "is", "are", "can", "how", "do", "i", "me", "my", "please",
            "tell", "give", "list", "display", "share", "get", "find", "for",
            "of", "in", "on", "at", "to", "a", "an", "this", "that", "it", "its"
        }
        tokens = re.findall(r"[a-z0-9]{3,}", text.lower())
        return [t for t in tokens if t not in stop_words]
    
    def _compute_relevance_score(self, query_tokens: List[str], content: str) -> float:
        """Compute a simple relevance score between query tokens and content.

        Searches the full content text (not just titles). Uses light stemming
        so 'policies' matches 'policy'; tokens of 5+ chars also get a substring
        fallback for inflected forms.
        """
        if not query_tokens or not content:
            return 0.0
        text_lower = content.lower()
        content_tokens = {stem_token(t) for t in self._tokenize(content)}
        matches = 0
        for token in query_tokens:
            stemmed = stem_token(token)
            if stemmed in content_tokens or (len(stemmed) >= 5 and stemmed in text_lower):
                matches += 1
        return matches / len(query_tokens)


from .policies_provider import PoliciesProvider
from .announcements_provider import AnnouncementsProvider
from .documents_provider import DocumentsProvider
from .leave_provider import LeaveProvider
from .attendance_provider import AttendanceProvider
from .payroll_provider import PayrollProvider
from .recruitment_provider import RecruitmentProvider
from .performance_provider import PerformanceProvider
from .training_provider import TrainingProvider
from .benefits_provider import BenefitsProvider
from .tasks_provider import TasksProvider
from .employee_profiles_provider import EmployeeProfilesProvider


# Provider registry (P2.2). Classes register here; get_provider_registry()
# returns live instances keyed by source name so retrieval can fan out to
# every provider instead of trusting intent routing.
ALL_PROVIDERS = [
    PoliciesProvider,
    AnnouncementsProvider,
    DocumentsProvider,
    LeaveProvider,
    AttendanceProvider,
    PayrollProvider,
    RecruitmentProvider,
    PerformanceProvider,
    TrainingProvider,
    BenefitsProvider,
    TasksProvider,
    EmployeeProfilesProvider,
]

_EXTRA_PROVIDERS: List[BaseProvider] = []          # runtime-registered instances
_PROVIDER_CACHE: Dict[type, BaseProvider] = {}


def register_provider(provider) -> None:
    """Register a provider class or instance for unified retrieval fan-out.

    Args:
        provider: a BaseProvider subclass or a BaseProvider instance.

    Raises:
        TypeError: if the argument is not a BaseProvider class or instance.
    """
    if isinstance(provider, type):
        if not issubclass(provider, BaseProvider):
            raise TypeError("register_provider expects a BaseProvider subclass or instance")
        if provider not in ALL_PROVIDERS:
            ALL_PROVIDERS.append(provider)
        return
    if not isinstance(provider, BaseProvider):
        raise TypeError("register_provider expects a BaseProvider subclass or instance")
    _EXTRA_PROVIDERS.append(provider)


def get_provider_registry() -> Dict[str, BaseProvider]:
    """Return provider instances keyed by source name (cached singletons)."""
    registry: Dict[str, BaseProvider] = {}
    for cls in ALL_PROVIDERS:
        instance = _PROVIDER_CACHE.get(cls)
        if instance is None:
            instance = cls()
            _PROVIDER_CACHE[cls] = instance
        registry.setdefault(instance.source_name, instance)
    for instance in _EXTRA_PROVIDERS:
        registry.setdefault(instance.source_name, instance)
    return registry
