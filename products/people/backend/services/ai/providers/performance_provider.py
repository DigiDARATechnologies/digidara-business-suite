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
            # Check for performance-related tables specifically
            cursor.execute(
                "SELECT COUNT(*) as cnt FROM information_schema.tables "
                "WHERE table_schema=DATABASE() AND table_name = 'ai_performance_drafts'"
            )
            has_drafts = cursor.fetchone()
            
            chunks = []
            
            if has_drafts and has_drafts.get("cnt", 0) > 0:
                try:
                    from flask import g, has_request_context
                    can_view_all_reviews = False
                    caller_emp_id = None
                    if has_request_context():
                        user_role = str(getattr(g, "user_role", "")).upper()
                        from authorization import has_permission
                        can_view_all_reviews = user_role in ("PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "HR_ADMIN") or has_permission("employee.read")
                        caller_emp_id = getattr(g, "employee_id", None)
                    else:
                        can_view_all_reviews = True

                    if can_view_all_reviews:
                        cursor.execute(
                            "SELECT id, employee_id, review_period_start, review_period_end, performance_summary, strengths, improvement_areas "
                            "FROM ai_performance_drafts "
                            "WHERE tenant_id=%s "
                            "ORDER BY id DESC LIMIT 10",
                            (tenant_id,)
                        )
                        reviews = cursor.fetchall() or []
                    elif caller_emp_id:
                        cursor.execute(
                            "SELECT id, employee_id, review_period_start, review_period_end, performance_summary, strengths, improvement_areas "
                            "FROM ai_performance_drafts "
                            "WHERE tenant_id=%s AND employee_id=%s "
                            "ORDER BY id DESC LIMIT 10",
                            (tenant_id, caller_emp_id)
                        )
                        reviews = cursor.fetchall() or []
                    else:
                        reviews = []
                    for rev in reviews:
                        summary = rev.get("performance_summary", "") or ""
                        strengths = str(rev.get("strengths", "") or "")
                        improvements = str(rev.get("improvement_areas", "") or "")
                        full_text = f"performance appraisal draft {summary} {strengths} {improvements}"
                        score = self._compute_relevance_score(query_tokens, full_text) if query_tokens else 0.5
                        if score > 0.1 or not query_tokens:
                            chunks.append({
                                "text": f"Performance Summary: {summary}\nStrengths: {strengths}\nAreas for Development: {improvements}",
                                "metadata": {"id": rev.get("id"), "employee_id": rev.get("employee_id")},
                                "score": round(score if query_tokens else 0.5, 4),
                            })
                except Exception as e:
                    logger.debug("Performance reviews query skipped: %s", e)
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
