import calendar
import json
import logging
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from config import Config
from db import get_db_connection
from services.ai_hr_service import _call_llm
from services.audit_service import close_safely, write_audit
from services.chatbot_live_data import today_local

logger = logging.getLogger(__name__)


def get_deterministic_metrics(tenant_id: int) -> Dict[str, Any]:
    """Collects verified operational metrics for today across workforce, attendance, leaves, and payroll."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    today = today_local()
    month_str = today.strftime("%Y-%m")
    month_start = today.replace(day=1)

    try:
        # 1. Total active employees
        cursor.execute("SELECT COUNT(*) AS total FROM employees WHERE tenant_id=%s AND status!='Terminated'", (tenant_id,))
        total_emp = cursor.fetchone()["total"]

        # 2. Attendance today
        cursor.execute("""
            SELECT 
                COUNT(DISTINCT CASE WHEN LOWER(TRIM(a.status)) IN ('present','active','wfh','late') THEN e.id END) AS present,
                COUNT(DISTINCT CASE WHEN LOWER(TRIM(a.status))='late' THEN e.id END) AS late,
                COUNT(DISTINCT CASE WHEN LOWER(TRIM(a.status))='wfh' THEN e.id END) AS wfh,
                COUNT(DISTINCT CASE WHEN l.id IS NOT NULL AND NOT EXISTS (
                    SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s 
                    AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late')
                ) THEN e.id END) AS on_leave,
                COUNT(DISTINCT CASE WHEN l.id IS NULL AND NOT EXISTS (
                    SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s 
                    AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late')
                ) THEN e.id END) AS absent
            FROM employees e
            LEFT JOIN attendance a ON a.employee_id=e.id AND a.tenant_id=e.tenant_id AND a.date=%s
            LEFT JOIN leave_requests l ON l.employee_id=e.id AND l.tenant_id=e.tenant_id 
                AND LOWER(TRIM(l.status))='approved' AND %s BETWEEN l.start_date AND l.end_date
            WHERE e.tenant_id=%s AND LOWER(TRIM(e.status))='active'
        """, (today, today, today, today, tenant_id))
        att_snap = cursor.fetchone() or {}

        # 3. Leave intelligence
        cursor.execute("""
            SELECT 
                SUM(CASE WHEN LOWER(TRIM(status))='pending' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN LOWER(TRIM(status))='approved' AND %s BETWEEN start_date AND end_date THEN 1 ELSE 0 END) AS active_today,
                SUM(CASE WHEN LOWER(TRIM(status))='rejected' AND updated_at >= %s THEN 1 ELSE 0 END) AS rejected_recently
            FROM leave_requests
            WHERE tenant_id=%s
        """, (today, month_start, tenant_id))
        leave_snap = cursor.fetchone() or {}

        # 4. Payroll intelligence
        cursor.execute("""
            SELECT 
                SUM(CASE WHEN LOWER(status) IN ('generated','paid','finalized') THEN 1 ELSE 0 END) AS generated_count,
                SUM(CASE WHEN LOWER(status)='pending' THEN 1 ELSE 0 END) AS pending_count,
                COUNT(*) AS total_records
            FROM payroll
            WHERE tenant_id=%s AND month=%s
        """, (tenant_id, month_str))
        pay_snap = cursor.fetchone() or {}

        # 5. Workforce movements this month
        cursor.execute("SELECT COUNT(*) AS new_joiners FROM employees WHERE tenant_id=%s AND joining_date >= %s", (tenant_id, month_start))
        new_joiners = cursor.fetchone()["new_joiners"]

        cursor.execute("""
            SELECT COUNT(*) AS pending_resignations 
            FROM resignation_requests 
            WHERE tenant_id=%s AND LOWER(status)='pending'
        """, (tenant_id,))
        pending_res = cursor.fetchone()["pending_resignations"]

        attendance_summary = {
            "total_employees": int(total_emp),
            "present": int(att_snap.get("present") or 0),
            "absent": int(att_snap.get("absent") or 0),
            "on_leave": int(att_snap.get("on_leave") or 0),
            "late": int(att_snap.get("late") or 0),
            "wfh": int(att_snap.get("wfh") or 0),
            "attendance_rate_pct": round((int(att_snap.get("present") or 0) / max(1, int(total_emp))) * 100, 1),
        }

        leave_summary = {
            "pending_approvals": int(leave_snap.get("pending") or 0),
            "active_on_leave_today": int(leave_snap.get("active_today") or 0),
            "rejected_this_month": int(leave_snap.get("rejected_recently") or 0),
        }

        payroll_summary = {
            "month": month_str,
            "generated_count": int(pay_snap.get("generated_count") or 0),
            "pending_count": int(pay_snap.get("pending_count") or 0),
            "total_records": int(pay_snap.get("total_records") or 0),
            "is_cutoff_window": today.day >= 25,
        }

        workforce_summary = {
            "headcount": int(total_emp),
            "new_joiners_this_month": int(new_joiners),
            "pending_resignations": int(pending_res),
        }

        return {
            "briefing_date": today.isoformat(),
            "attendance_summary": attendance_summary,
            "leave_summary": leave_summary,
            "payroll_summary": payroll_summary,
            "workforce_summary": workforce_summary,
        }
    finally:
        close_safely(cursor, conn)


def generate_executive_briefing(tenant_id: int, force_refresh: bool = False) -> Dict[str, Any]:
    """Generates an executive briefing for today, reusing existing cached record unless force_refresh is requested."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    today = today_local()

    try:
        if not force_refresh:
            cursor.execute("SELECT * FROM ai_daily_briefings WHERE tenant_id=%s AND briefing_date=%s", (tenant_id, today))
            existing = cursor.fetchone()
            if existing:
                return {
                    "id": existing["id"],
                    "tenant_id": existing["tenant_id"],
                    "briefing_date": existing["briefing_date"].isoformat() if isinstance(existing["briefing_date"], (date, datetime)) else existing["briefing_date"],
                    "headline": existing["headline"],
                    "attendance_summary": json.loads(existing["attendance_summary"]) if isinstance(existing["attendance_summary"], str) else existing["attendance_summary"],
                    "leave_summary": json.loads(existing["leave_summary"]) if isinstance(existing["leave_summary"], str) else existing["leave_summary"],
                    "payroll_summary": json.loads(existing["payroll_summary"]) if isinstance(existing["payroll_summary"], str) else existing["payroll_summary"],
                    "workforce_summary": json.loads(existing["workforce_summary"]) if isinstance(existing["workforce_summary"], str) else existing["workforce_summary"],
                    "ai_narrative": existing["ai_narrative"],
                    "recommendations": json.loads(existing["recommendations"]) if isinstance(existing["recommendations"], str) else existing["recommendations"],
                    "created_at": existing["created_at"].isoformat() if existing.get("created_at") else None,
                }

        metrics = get_deterministic_metrics(tenant_id)
        att = metrics["attendance_summary"]
        leave = metrics["leave_summary"]
        pay = metrics["payroll_summary"]
        wf = metrics["workforce_summary"]

        headline = f"Workforce Operating at {att['attendance_rate_pct']}% Attendance Today"

        # Deterministic fallback recommendations
        default_recs = []
        if leave["pending_approvals"] > 0:
            default_recs.append(f"Review and approve {leave['pending_approvals']} pending leave requests.")
        if att["late"] > 3:
            default_recs.append(f"Follow up with {att['late']} late arrivals in morning standup.")
        if pay["is_cutoff_window"] and pay["pending_count"] > 0:
            default_recs.append(f"Complete {pay['pending_count']} pending payroll entries prior to month-end cutoff.")
        if wf["pending_resignations"] > 0:
            default_recs.append(f"Schedule exit interviews for {wf['pending_resignations']} pending resignation requests.")
        if not default_recs:
            default_recs.append("Operations are running smoothly with no critical bottlenecks.")

        narrative = (
            f"Good morning! Out of {att['total_employees']} active employees, {att['present']} are present today "
            f"({att['wfh']} working from home, {att['late']} late). Currently, {att['on_leave']} employees are on approved leave, "
            f"with {leave['pending_approvals']} leave requests awaiting management approval."
        )

        # Attempt AI enhancement if LLM is available
        try:
            prompt = f"""You are the Chief People Officer AI assistant. Write an executive morning briefing based ONLY on these exact verified metrics:
- Total headcount: {wf['headcount']}
- Present today: {att['present']} ({att['attendance_rate_pct']}%)
- Late: {att['late']}
- Working from home: {att['wfh']}
- Absent: {att['absent']}
- On leave today: {att['on_leave']}
- Pending leave requests: {leave['pending_approvals']}
- Pending resignations: {wf['pending_resignations']}
- Payroll pending: {pay['pending_count']} (Cutoff window: {pay['is_cutoff_window']})

Produce a response in JSON format:
{{
  "headline": "<max 10 words crisp executive headline>",
  "narrative": "<1-2 concise, professional paragraphs summarizing workforce status>",
  "recommendations": ["<actionable recommendation 1>", "<actionable recommendation 2>"]
}}"""
            llm_res = _call_llm([{"role": "user", "content": prompt}], temperature=0.2, json_mode=True)
            parsed = json.loads(llm_res)
            if parsed.get("headline"):
                headline = parsed["headline"]
            if parsed.get("narrative"):
                narrative = parsed["narrative"]
            if parsed.get("recommendations") and isinstance(parsed["recommendations"], list):
                default_recs = parsed["recommendations"]
        except Exception as e:
            logger.info("AI LLM enrichment unavailable for briefing, using deterministic synthesis: %s", e)

        # Persist to database (idempotent ON DUPLICATE KEY UPDATE)
        cursor.execute("""
            INSERT INTO ai_daily_briefings 
                (tenant_id, briefing_date, headline, attendance_summary, leave_summary, payroll_summary, workforce_summary, ai_narrative, recommendations)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                headline=VALUES(headline),
                attendance_summary=VALUES(attendance_summary),
                leave_summary=VALUES(leave_summary),
                payroll_summary=VALUES(payroll_summary),
                workforce_summary=VALUES(workforce_summary),
                ai_narrative=VALUES(ai_narrative),
                recommendations=VALUES(recommendations)
        """, (
            tenant_id, today, headline,
            json.dumps(att), json.dumps(leave), json.dumps(pay), json.dumps(wf),
            narrative, json.dumps(default_recs)
        ))
        conn.commit()
        record_id = cursor.lastrowid

        write_audit("ai.briefing.generated", "ai_daily_briefing", record_id, metadata={"date": today.isoformat()})

        # Check outbound channel delivery if configured (safe skip if disabled)
        delivered_channels = []
        try:
            from services.whatsapp_service import WhatsAppService, OUTBOUND_DISABLED
            from services.integration_config import whatsapp_metadata
            meta = whatsapp_metadata(conn, tenant_id)
            if meta and meta.get("status") == "ACTIVE" and meta.get("recipient_phone"):
                briefing_msg = f"*{headline}*\n\n{narrative}\n\n• Present: {att['present']}/{att['total_employees']} ({att['attendance_rate_pct']}%)\n• Pending Leaves: {leave['pending_approvals']}"
                status, reason = WhatsAppService.send_message(meta["recipient_phone"], briefing_msg)
                if status:
                    delivered_channels.append("whatsapp")
                    cursor.execute("UPDATE ai_daily_briefings SET delivered_channels = %s WHERE id = %s", (json.dumps(delivered_channels), record_id))
                    conn.commit()
        except Exception as e:
            logger.debug("Briefing outbound delivery check skipped: %s", e)

        return {
            "tenant_id": tenant_id,
            "briefing_date": today.isoformat(),
            "headline": headline,
            "attendance_summary": att,
            "leave_summary": leave,
            "payroll_summary": pay,
            "workforce_summary": wf,
            "ai_narrative": narrative,
            "recommendations": default_recs,
            "delivered_channels": delivered_channels,
        }
    finally:
        close_safely(cursor, conn)


def get_briefing_history(tenant_id: int, limit: int = 7) -> List[Dict[str, Any]]:
    """Returns past executive briefings for trends and historical comparison."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT id, briefing_date, headline, attendance_summary, leave_summary, payroll_summary, workforce_summary, ai_narrative, recommendations, created_at
            FROM ai_daily_briefings
            WHERE tenant_id=%s
            ORDER BY briefing_date DESC
            LIMIT %s
        """, (tenant_id, limit))
        rows = cursor.fetchall()
        for r in rows:
            if isinstance(r["briefing_date"], (date, datetime)):
                r["briefing_date"] = r["briefing_date"].isoformat()
            if isinstance(r.get("created_at"), (date, datetime)):
                r["created_at"] = r["created_at"].isoformat()
            for col in ("attendance_summary", "leave_summary", "payroll_summary", "workforce_summary", "recommendations"):
                if isinstance(r.get(col), str):
                    try:
                        r[col] = json.loads(r[col])
                    except Exception:
                        pass
        return rows
    finally:
        close_safely(cursor, conn)
