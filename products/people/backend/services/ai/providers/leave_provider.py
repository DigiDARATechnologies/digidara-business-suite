import re
import logging
from typing import Optional, Dict, Any, List
from datetime import date

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class LeaveProvider(BaseProvider):
    """Provider for leave-related data and policies."""
    
    @property
    def source_name(self) -> str:
        return "Leave"
    
    @property
    def source_type(self) -> str:
        return "leave"
    
    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve leave-related information matching the query."""
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Get leave types
            cursor.execute(
                "SELECT id, leave_type, default_days, description, is_active "
                "FROM leave_types "
                "WHERE tenant_id=%s AND is_active=TRUE "
                "ORDER BY leave_type LIMIT 20",
                (tenant_id,)
            )
            leave_types = cursor.fetchall()
            
            # Get leave policy from company_policies
            cursor.execute(
                "SELECT id, title, content "
                "FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE "
                "AND (title LIKE '%%leave%%' OR content LIKE '%%leave%%') "
                "LIMIT 5",
                (tenant_id,)
            )
            leave_policies = cursor.fetchall()
            
            if not leave_types and not leave_policies:
                return None
            
            chunks = []
            
            for lt in leave_types:
                name = lt.get("leave_type", "") or ""
                desc = lt.get("description", "") or ""
                days = lt.get("default_days", "")
                full_text = f"{name} {desc} leave {days}"
                score = self._compute_relevance_score(query_tokens, full_text) if query_tokens else 0.5
                if score > 0.1 or not query_tokens:
                    chunks.append({
                        "text": f"Leave Type: {name}\nDefault Days: {days}\nDescription: {desc}",
                        "metadata": {
                            "id": lt["id"],
                            "leave_type": name,
                            "default_days": str(days) if days else None,
                        },
                        "score": round(score if query_tokens else 0.5, 4),
                    })
            
            for pol in leave_policies:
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
