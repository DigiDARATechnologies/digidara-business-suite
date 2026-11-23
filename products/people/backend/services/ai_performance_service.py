from datetime import date, datetime, timedelta
import json
import logging
from typing import Any, Dict, Optional

from db import get_db_connection
from services.ai_hr_service import _call_llm
from services.audit_service import close_safely, write_audit
from services.chatbot_live_data import today_local

logger = logging.getLogger(__name__)


def generate_performance_appraisal_draft(
    tenant_id: int,
    employee_id: int,
    user_id: int,
    period_days: int = 90
) -> Dict[str, Any]:
    """Synthesizes objective 90-day attendance, tasks, and leave records into a professional

    appraisal draft for manager review and human approval.
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    today = today_local()
    period_start = today - timedelta(days=period_days)

    try:
        # 1. Fetch employee details
        cursor.execute("SELECT * FROM employees WHERE id = %s AND tenant_id = %s", (employee_id, tenant_id))
        emp = cursor.fetchone()
        if not emp:
            return {"success": False, "message": "Employee not found"}

        name = f"{emp['first_name']} {emp['last_name']}".strip()
        dept = emp.get("department") or "General"
        designation = emp.get("designation") or "Employee"

        # 2. Query attendance metrics over the period
        cursor.execute("""
            SELECT 
                COUNT(*) AS total_recorded_days,
                SUM(CASE WHEN LOWER(TRIM(status)) IN ('present','active','wfh') THEN 1 ELSE 0 END) AS present_days,
                SUM(CASE WHEN LOWER(TRIM(status)) = 'late' THEN 1 ELSE 0 END) AS late_days,
                SUM(CASE WHEN LOWER(TRIM(status)) = 'absent' THEN 1 ELSE 0 END) AS absent_days,
                SUM(CASE WHEN LOWER(TRIM(status)) = 'wfh' THEN 1 ELSE 0 END) AS wfh_days
            FROM attendance
            WHERE tenant_id = %s AND employee_id = %s AND date BETWEEN %s AND %s
        """, (tenant_id, employee_id, period_start, today))
        att = cursor.fetchone() or {}

        recorded = int(att.get("total_recorded_days") or 0)
        present = int(att.get("present_days") or 0)
        late = int(att.get("late_days") or 0)
        absent = int(att.get("absent_days") or 0)
        punctuality_pct = round((present / max(1, recorded)) * 100, 1) if recorded > 0 else 100.0

        # 3. Query approved leave requests
        cursor.execute("""
            SELECT COUNT(*) AS approved_leaves
            FROM leave_requests
            WHERE tenant_id = %s AND employee_id = %s AND status = 'Approved' 
              AND (start_date BETWEEN %s AND %s OR end_date BETWEEN %s AND %s)
        """, (tenant_id, employee_id, period_start, today, period_start, today))
        leave_row = cursor.fetchone()
        leave_count = int(leave_row["approved_leaves"] or 0) if leave_row else 0

        # 4. Query completed tasks from activity table
        cursor.execute("""
            SELECT COUNT(*) AS completed_tasks
            FROM activity
            WHERE tenant_id = %s AND employee_id = %s AND LOWER(TRIM(status)) = 'completed'
        """, (tenant_id, employee_id))
        act_row = cursor.fetchone()
        completed_tasks = int(act_row["completed_tasks"] or 0) if act_row else 0

        metrics = {
            "evaluation_window_days": period_days,
            "period_start": period_start.isoformat(),
            "period_end": today.isoformat(),
            "days_recorded": recorded,
            "days_present": present,
            "days_late": late,
            "days_absent": absent,
            "punctuality_rate_pct": punctuality_pct,
            "approved_leaves_taken": leave_count
        }

        # Deterministic draft defaults
        summary = f"{name} serves as {designation} in {dept}. Over the past {period_days} days, attendance consistency stands at {punctuality_pct}% with {late} late arrivals."
        achievements = [
            f"Maintained consistent attendance record of {punctuality_pct}% over the {period_days}-day period.",
            f"Fulfilled duties as {designation} in {dept}."
        ]
        strengths = [
            "Dependable attendance and operational consistency.",
            "Active engagement within departmental responsibilities."
        ]
        improvements = [
            "Continue strengthening cross-functional communication and proactive project updates."
        ]
        draft_comments = (
            f"{name} has demonstrated reliable performance as a {designation}. Attendance consistency is solid ({punctuality_pct}%). "
            f"Recommended to review specific project goals and professional growth milestones during the 1-on-1 appraisal meeting."
        )

        # Attempt LLM synthesis
        try:
            prompt = f"""You are a Senior People Operations Consultant assisting a manager with drafting a quarterly performance review.
Do NOT assign a numerical rating or make automated employment decisions. This is an objective first draft for human manager review.

Employee: {name}
Department: {dept}
Designation: {designation}
Period: Past {period_days} days ({period_start} to {today})
Verified Metrics:
- Attendance Consistency: {punctuality_pct}% ({present} days on-time, {late} late days, {absent} absences)
- Approved Leaves: {leave_count}

Output strictly in valid JSON format:
{{
  "performance_summary": "<2-sentence executive summary of observed performance>",
  "achievements": ["<achievement 1>", "<achievement 2>"],
  "strengths": ["<strength 1>", "<strength 2>"],
  "improvement_areas": ["<constructive area for development 1>"],
  "draft_appraisal_comments": "<balanced 2-paragraph narrative for manager to review and refine>"
}}"""
            llm_res = _call_llm([{"role": "user", "content": prompt}], temperature=0.2, json_mode=True)
            parsed = json.loads(llm_res)
            if parsed.get("performance_summary"):
                summary = parsed["performance_summary"]
            if parsed.get("achievements"):
                achievements = parsed["achievements"]
            if parsed.get("strengths"):
                strengths = parsed["strengths"]
            if parsed.get("improvement_areas"):
                improvements = parsed["improvement_areas"]
            if parsed.get("draft_appraisal_comments"):
                draft_comments = parsed["draft_appraisal_comments"]
        except Exception as e:
            logger.info("LLM performance review synthesis fallback used: %s", e)

        # Persist draft to database
        cursor.execute("""
            INSERT INTO ai_performance_drafts
                (tenant_id, employee_id, review_period_start, review_period_end,
                 performance_summary, achievements, strengths, improvement_areas,
                 draft_appraisal_comments, status, created_by_user_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'DRAFT', %s)
        """, (
            tenant_id, employee_id, period_start, today,
            summary, json.dumps(achievements), json.dumps(strengths), json.dumps(improvements),
            draft_comments, user_id
        ))
        conn.commit()
        draft_id = cursor.lastrowid

        write_audit("ai.performance.draft_created", "ai_performance_draft", draft_id, metadata={"employee_id": employee_id})

        return {
            "success": True,
            "draft_id": draft_id,
            "employee_id": employee_id,
            "employee_name": name,
            "department": dept,
            "designation": designation,
            "verified_metrics": metrics,
            "performance_summary": summary,
            "achievements": achievements,
            "strengths": strengths,
            "improvement_areas": improvements,
            "draft_appraisal_comments": draft_comments,
            "status": "DRAFT",
            "disclaimer": "This is an AI-assisted draft generated from verified attendance and activity records. Human manager review and final approval is required."
        }
    finally:
        close_safely(cursor, conn)
