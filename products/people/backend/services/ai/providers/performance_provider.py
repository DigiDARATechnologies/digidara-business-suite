import re
import logging
from typing import Optional, Dict, Any, List

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class PerformanceProvider(BaseProvider):
    """Provider for performance-related data and policies."""
    
    @property
    def source_name(self) -> str:
        return "Performance"
    
    @property
    def source_type(self) -> str:
        return "performance"
    
    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve performance-related information."""
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Check for performance-related tables
            cursor.execute(
                "SELECT COUNT(*) as cnt FROM information_schema.tables "
                "WHERE table_schema=DATABASE() AND (table_name LIKE '%%performance%%' OR table_name LIKE '%%review%%')"
            )
            has_tables = cursor.fetchone()
            
            chunks = []
            
            if has_tables and has_tables.get("cnt", 0) > 0:
                try:
                    cursor.execute(
                        "SELECT id, employee_id, review_period, rating, comments, goals "
                        "FROM performance_reviews "
                        "WHERE tenant_id=%s "
                        "ORDER BY review_period DESC LIMIT 10",
                        (tenant_id,)
                    )
                    reviews = cursor.fetchall()
                    for rev in reviews:
                        period = rev.get("review_period", "") or ""
                        rating = rev.get("rating", "") or ""
                        comments = rev.get("comments", "") or ""
                        goals = rev.get("goals", "") or ""
                        full_text = f"performance review {period} {rating} {comments} {goals}"
                        score = self._compute_relevance_score(query_tokens, full_text) if query_tokens else 0.5
                        if score > 0.1 or not query_tokens:
                            chunks.append({
                                "text": f"Review Period: {period}\nRating: {rating}\nComments: {comments}\nGoals: {goals}",
                                "metadata": {"id": rev.get("id"), "period": period, "rating": str(rating)},
                                "score": round(score if query_tokens else 0.5, 4),
                            })
                except Exception:
                    pass
            
            # Check for performance policy in company_policies
            cursor.execute(
                "SELECT id, title, content "
                "FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE "
                "AND (title LIKE '%%performance%%' OR title LIKE '%%review%%' OR content LIKE '%%performance%%') "
                "LIMIT 5",
                (tenant_id,)
            )
            policies = cursor.fetchall()
            for pol in policies:
                title = pol.get("title", "") or ""
                content = pol.get("content", "") or ""
                full_text = f"{title} {content}"
                score = self._compute_relevance_score(query_tokens, full_text) if query_tokens else 0.6
                if score > 0.1 or not query_tokens:
                    chunks.append({
                        "text": f"{title}\n\n{content}",
                        "metadata": {"id": pol["id"], "title": title},
                        "score": round(score if query_tokens else 0.6, 4),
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
