import re
import logging
from typing import Optional, Dict, Any, List

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class PoliciesProvider(BaseProvider):
    """Provider for company policies data."""

    @property
    def source_name(self) -> str:
        return "Policies"

    @property
    def source_type(self) -> str:
        return "policy"

    # Listing queries (LIST_POLICIES): brief the published policies regardless
    # of keyword overlap. Topic searches keep the per-chunk relevance filter.
    _LIST_QUERY = re.compile(
        r"\b(show|share|list|get|display|give)\s+(all\s+)?(the\s+)?(company\s+)?polic(?:y|ies)\b"
        r"|\b(company|our|hr)\s+polic(?:y|ies)\b"
        r"|\bcompany\s+(rules|guidelines)\b", re.I)

    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve policies matching the query, searching both titles and content.

        Listing queries ("show policies") return a consolidated titles listing
        of the published policies without keyword filtering.
        """
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)

        if not query_tokens:
            return None

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, title, content, attachment_name, updated_at "
                "FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE "
                "ORDER BY updated_at DESC, id DESC LIMIT 50",
                (tenant_id,)
            )
            policies = cursor.fetchall()
            listing = bool(self._LIST_QUERY.search(query))
            if not policies:
                if not listing:
                    return None
                # A listing question with nothing published is a definitive
                # empty state, not a retrieval miss: answer it explicitly so
                # the assistant never claims it could not find any policies.
                return {
                    "chunks": [{
                        "text": "No company policies have been published yet. "
                                "An authorized administrator can publish them from the Policies screen.",
                        "metadata": {"title": "Company Policies"},
                        "score": 0.5,
                    }],
                    "source": self.source_name,
                    "source_type": self.source_type,
                }

            if listing:
                title_lines = [f"• {policy.get('title') or ''}" for policy in policies]
                return {
                    "chunks": [{
                        "text": "Here are the active company policies:\n\n" + "\n".join(title_lines),
                        "metadata": {"title": "Company Policies"},
                        "score": 0.5,
                    }],
                    "source": self.source_name,
                    "source_type": self.source_type,
                }

            chunks = []
            for policy in policies:
                content = policy.get("content", "") or ""
                title = policy.get("title", "") or ""
                full_text = f"{title} {content}"
                score = self._compute_relevance_score(query_tokens, full_text)
                if score > 0.1:
                    chunks.append({
                        "text": f"{title}\n\n{content}" if content else title,
                        "metadata": {
                            "id": policy["id"],
                            "title": title,
                            "attachment_name": policy.get("attachment_name"),
                            "updated_at": str(policy.get("updated_at", "")),
                        },
                        "score": round(score, 4),
                    })

            if not chunks:
                return None

            # Sort by score descending
            chunks.sort(key=lambda c: c["score"], reverse=True)

            return {
                "chunks": chunks[:10],  # Top 10 results
                "source": self.source_name,
                "source_type": self.source_type,
            }
        finally:
            cursor.close()
            conn.close()