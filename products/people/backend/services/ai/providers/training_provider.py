import re
import logging
from typing import Optional, Dict, Any, List

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class TrainingProvider(BaseProvider):
    """Provider for training-related data and policies."""
    
    @property
    def source_name(self) -> str:
        return "Training"
    
    @property
    def source_type(self) -> str:
        return "training"
    
    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve training-related information."""
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Check for training-related tables
            cursor.execute(
                "SELECT COUNT(*) as cnt FROM information_schema.tables "
                "WHERE table_schema=DATABASE() AND (table_name LIKE '%%training%%' OR table_name LIKE '%%course%%')"
            )
            has_tables = cursor.fetchone()
            
            chunks = []
            
            if has_tables and has_tables.get("cnt", 0) > 0:
                try:
                    cursor.execute(
                        "SELECT id, course_name, description, status, start_date, end_date "
                        "FROM training_courses "
                        "WHERE tenant_id=%s "
                        "ORDER BY created_at DESC LIMIT 10",
                        (tenant_id,)
                    )
                    courses = cursor.fetchall()
                    for course in courses:
                        name = course.get("course_name", "") or ""
                        desc = course.get("description", "") or ""
                        status = course.get("status", "") or ""
                        full_text = f"training course {name} {desc} {status}"
                        score = self._compute_relevance_score(query_tokens, full_text) if query_tokens else 0.5
                        if score > 0.1 or not query_tokens:
                            chunks.append({
                                "text": f"Course: {name}\nStatus: {status}\nDescription: {desc}",
                                "metadata": {"id": course.get("id"), "name": name, "status": status},
                                "score": round(score if query_tokens else 0.5, 4),
                            })
                except Exception:
                    pass
            
            # Check for training policy in company_policies
            cursor.execute(
                "SELECT id, title, content "
                "FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE "
                "AND (title LIKE '%%training%%' OR title LIKE '%%learning%%' OR content LIKE '%%training%%') "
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
