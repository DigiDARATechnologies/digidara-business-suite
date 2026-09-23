import re
import logging
from typing import Optional, Dict, Any, List

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class AnnouncementsProvider(BaseProvider):
    """Provider for company announcements data."""

    @property
    def source_name(self) -> str:
        return "Announcements"

    @property
    def source_type(self) -> str:
        return "announcement"

    # Listing queries (LIST_ANNOUNCEMENTS): brief the recent published
    # announcements regardless of keyword overlap. Topic searches keep the
    # per-chunk relevance filter below.
    _LIST_QUERY = re.compile(
        r"\b(show|share|list|get|display|give)\s+(all\s+)?(the\s+)?(latest\s+|recent\s+|new\s+|newest\s+)?announcements?\b"
        r"|\b(latest|recent|new|newest)\s+announcements?\b"
        r"|\bany\s+(new\s+)?announcements?\b", re.I)

    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve announcements matching the query, searching titles and messages.

        Listing queries ("show announcements") return a consolidated listing of
        the most recent published announcements without keyword filtering.
        """
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, title, message, urgency, status, published_at, created_at "
                "FROM announcements "
                "WHERE tenant_id=%s AND status='Published' "
                "ORDER BY COALESCE(published_at, created_at) DESC LIMIT 50",
                (tenant_id,)
            )
            announcements = cursor.fetchall()
            listing = bool(self._LIST_QUERY.search(query))
            if not announcements:
                if not listing:
                    return None
                # Listing question with nothing published: report the empty
                # state explicitly instead of a generic knowledge miss.
                return {
                    "chunks": [{
                        "text": "No announcements have been published yet. "
                                "An authorized administrator can publish one from the Announcements screen.",
                        "metadata": {"title": "Company Announcements"},
                        "score": 0.5,
                    }],
                    "source": self.source_name,
                    "source_type": self.source_type,
                }

            if listing:
                title_lines = []
                for ann in announcements[:10]:
                    title = ann.get("title", "") or ""
                    date_str = str(ann.get("published_at") or ann.get("created_at") or "")[:10]
                    title_lines.append(f"• {title} ({date_str})" if date_str else f"• {title}")
                return {
                    "chunks": [{
                        "text": "Here are the latest announcements:\n\n" + "\n".join(title_lines),
                        "metadata": {"title": "Company Announcements"},
                        "score": 0.5,
                    }],
                    "source": self.source_name,
                    "source_type": self.source_type,
                }

            chunks = []
            for ann in announcements:
                message = ann.get("message", "") or ""
                title = ann.get("title", "") or ""
                full_text = f"{title} {message}"
                score = self._compute_relevance_score(query_tokens, full_text) if query_tokens else 0.5
                if score > 0.1 or not query_tokens:
                    date_str = str(ann.get("published_at") or ann.get("created_at") or "")
                    chunks.append({
                        "text": f"{title}{' (' + date_str + ')' if date_str else ''}\n\n{message}",
                        "metadata": {
                            "id": ann["id"],
                            "title": title,
                            "urgency": ann.get("urgency"),
                            "published_at": date_str,
                        },
                        "score": round(score if query_tokens else 0.5, 4),
                    })

            if not chunks:
                return None

            chunks.sort(key=lambda c: c["score"], reverse=True)

            return {
                "chunks": chunks[:10],
                "source": self.source_name,
                "source_type": self.source_type,
            }
        finally:
            cursor.close()
            conn.close()