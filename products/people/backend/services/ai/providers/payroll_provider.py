import re
import logging
from typing import Optional, Dict, Any, List

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class PayrollProvider(BaseProvider):
    """Provider for payroll-related data and policies."""
    
    @property
    def source_name(self) -> str:
        return "Payroll"
    
    @property
    def source_type(self) -> str:
        return "payroll"
    
    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve payroll-related information."""
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Get payroll/salary policy from company_policies
            cursor.execute(
                "SELECT id, title, content "
                "FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE "
                "AND (title LIKE '%%payroll%%' OR title LIKE '%%salary%%' OR title LIKE '%%payment%%' "
                "OR content LIKE '%%payroll%%' OR content LIKE '%%salary%%') "
                "LIMIT 5",
                (tenant_id,)
            )
            payroll_policies = cursor.fetchall()
            
            if not payroll_policies:
                return None
            
            chunks = []
            for pol in payroll_policies:
                title = pol.get("title", "") or ""
                content = pol.get("content", "") or ""
                full_text = f"{title} {content}"
                score = self._compute_relevance_score(query_tokens, full_text) if query_tokens else 0.6
                if score > 0.1 or not query_tokens:
                    chunks.append({
                        "text": f"{title}\n\n{content}",
                        "metadata": {
                            "id": pol["id"],
                            "title": title,
                        },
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
