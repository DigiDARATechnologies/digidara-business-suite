import re
import logging
from typing import Optional, Dict, Any, List

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class TasksProvider(BaseProvider):
    """Provider for tasks/activity data."""
    
    @property
    def source_name(self) -> str:
        return "Tasks"
    
    @property
    def source_type(self) -> str:
        return "task"
    
    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve task-related information."""
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Get tasks/activities (scoped by role or assigned employee)
            from flask import g, has_request_context
            can_view_all_tasks = False
            caller_emp_id = None
            if has_request_context():
                user_role = str(getattr(g, "user_role", "")).upper()
                from authorization import has_permission
                can_view_all_tasks = user_role in ("PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "HR_ADMIN") or has_permission("reports.read")
                caller_emp_id = getattr(g, "employee_id", None)
            else:
                can_view_all_tasks = True

            if can_view_all_tasks:
                cursor.execute(
                    "SELECT id, task_title, completion_note, status, deadline, employee_id "
                    "FROM activity "
                    "WHERE tenant_id=%s "
                    "ORDER BY created_at DESC LIMIT 20",
                    (tenant_id,)
                )
                tasks = cursor.fetchall() or []
            elif caller_emp_id:
                cursor.execute(
                    "SELECT id, task_title, completion_note, status, deadline, employee_id "
                    "FROM activity "
                    "WHERE tenant_id=%s AND employee_id=%s "
                    "ORDER BY created_at DESC LIMIT 20",
                    (tenant_id, caller_emp_id)
                )
                tasks = cursor.fetchall() or []
            else:
                tasks = []
            
            if not tasks:
                return None
            
            chunks = []
            for task in tasks:
                name = task.get("task_title", "") or ""
                desc = task.get("completion_note", "") or ""
                status = task.get("status", "") or ""
                deadline = str(task.get("deadline", "") or "")
                full_text = f"task {name} {desc} {status} {deadline}"
                score = self._compute_relevance_score(query_tokens, full_text) if query_tokens else 0.5
                if score > 0.1 or not query_tokens:
                    chunks.append({
                        "text": f"Task: {name}\nStatus: {status}\nDeadline: {deadline}\nNote: {desc}",
                        "metadata": {
                            "id": task["id"],
                            "name": name,
                            "status": status,
                            "employee_id": task.get("employee_id"),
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
        except Exception:
            # Table might not exist
            return None
        finally:
            cursor.close()
            conn.close()
