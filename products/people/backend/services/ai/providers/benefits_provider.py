import re
import logging
from typing import Optional, Dict, Any, List

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class BenefitsProvider(BaseProvider):
    """Provider for benefits-related data and policies."""
    
    @property
    def source_name(self) -> str:
        return "Benefits"
    
    @property
    def source_type(self) -> str:
        return "benefits"
    
    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve benefits-related information."""
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Check for benefits-related tables
            cursor.execute(
                "SELECT COUNT(*) as cnt FROM information_schema.tables "
                "WHERE table_schema=DATABASE() AND (table_name LIKE '%%benefit%%' OR table_name LIKE '%%insurance%%')"
            )
            has_tables = cursor.fetchone()
            
            chunks = []
            
            if has_tables and has_tables.get("cnt", 0) > 0:
                try:
                    cursor.execute(
                        "SELECT id, benefit_name, description, coverage_details, is_active "
                        "FROM benefits "
                        "WHERE tenant_id=%s AND is_active=TRUE "
                        "ORDER BY benefit_name LIMIT 10",
                        (tenant_id,)
                    )
                    benefits = cursor.fetchall()
                    for ben in benefits:
                        name = ben.get("benefit_name", "") or ""
                        desc = ben.get("description", "") or ""
                        coverage = ben.get("coverage_details", "") or ""
                        full_text = f"benefit {name} {desc} {coverage}"
                        score = self._compute_relevance_score(query_tokens, full_text) if query_tokens else 0.5
                        if score > 0.1 or not query_tokens:
                            chunks.append({
                                "text": f"Benefit: {name}\nDescription: {desc}\nCoverage: {coverage}",
                                "metadata": {"id": ben.get("id"), "name": name},
                                "score": round(score if query_tokens else 0.5, 4),
                            })
                except Exception:
                    pass
            
            # Check for benefits policy in company_policies
            cursor.execute(
                "SELECT id, title, content "
                "FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE "
                "AND (title LIKE '%%benefit%%' OR title LIKE '%%insurance%%' OR title LIKE '%%medical%%' OR content LIKE '%%benefit%%') "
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
