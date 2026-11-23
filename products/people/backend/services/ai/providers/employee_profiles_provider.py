import re
import logging
from typing import Optional, Dict, Any, List

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class EmployeeProfilesProvider(BaseProvider):
    """Provider for employee profile/directory information."""
    
    @property
    def source_name(self) -> str:
        return "Employee Profiles"
    
    @property
    def source_type(self) -> str:
        return "employee_profile"
    
    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve employee profile information matching the query."""
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)
        
        if not query_tokens:
            return None
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Get employee directory info. The employees table stores
            # first_name/last_name (there is no physical `name` column), so the
            # display name is composed here and referenced by its alias.
            cursor.execute(
                "SELECT id, CONCAT(first_name, ' ', last_name) AS name, email, designation, department, phone "
                "FROM employees "
                "WHERE tenant_id=%s AND status='Active' "
                "ORDER BY name LIMIT 50",
                (tenant_id,)
            )
            employees = cursor.fetchall()
            
            if not employees:
                return None
            
            from flask import g, has_request_context
            can_view_phones = False
            if has_request_context():
                user_role = str(getattr(g, "user_role", "")).upper()
                from authorization import has_permission
                can_view_phones = user_role in ("PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "HR_ADMIN") or has_permission("employee.read")
            else:
                can_view_phones = True

            chunks = []
            for emp in employees:
                name = emp.get("name", "") or ""
                email = emp.get("email", "") or ""
                designation = emp.get("designation", "") or ""
                department = emp.get("department", "") or ""
                phone = emp.get("phone", "") or ""
                display_phone = phone if can_view_phones else (f"******{phone[-4:]}" if len(phone) >= 4 else "Protected")
                full_text = f"{name} {email} {designation} {department}"
                if can_view_phones:
                    full_text += f" {phone}"
                score = self._compute_relevance_score(query_tokens, full_text)
                if score > 0.2:
                    chunks.append({
                        "text": f"Name: {name}\nEmail: {email}\nDesignation: {designation}\nDepartment: {department}\nPhone: {display_phone}",
                        "metadata": {
                            "id": emp["id"],
                            "name": name,
                            "email": email,
                            "designation": designation,
                            "department": department,
                        },
                        "score": round(score, 4),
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
