from datetime import date, datetime, timedelta
import json
import logging
from typing import Any, Dict, List, Optional

from db import get_db_connection
from services.ai_hr_service import _call_llm
from services.audit_service import close_safely, write_audit
from services.chatbot_live_data import today_local

logger = logging.getLogger(__name__)


def explain_attendance_anomalies(tenant_id: int) -> Dict[str, Any]:
    """Identifies concrete, verified attendance anomalies across the tenant

    and generates an executive pattern explanation with actionable verification steps.
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    today = today_local()
    month_start = today.replace(day=1)

    try:
        # 1. Repeated late arrivals this month (>= 3 times)
        cursor.execute("""
            SELECT e.id, e.first_name, e.last_name, e.department, COUNT(*) AS late_count
            FROM attendance a
            JOIN employees e ON e.id = a.employee_id AND e.tenant_id = a.tenant_id
            WHERE a.tenant_id = %s AND a.date >= %s AND LOWER(TRIM(a.status)) = 'late'
            GROUP BY e.id, e.first_name, e.last_name, e.department
            HAVING COUNT(*) >= 3
            ORDER BY late_count DESC
            LIMIT 10
        """, (tenant_id, month_start))
        frequent_late = cursor.fetchall()

        # 2. Missing check-outs today or yesterday (check_in_time present, check_out_time null on past day)
        yesterday = today - timedelta(days=1)
        cursor.execute("""
            SELECT e.id, e.first_name, e.last_name, a.date, a.check_in_time
            FROM attendance a
            JOIN employees e ON e.id = a.employee_id AND e.tenant_id = a.tenant_id
            WHERE a.tenant_id = %s AND a.date = %s AND a.check_in_time IS NOT NULL AND a.check_out_time IS NULL
        """, (tenant_id, yesterday))
        missing_checkout = cursor.fetchall() or []

        # 3. Unusual overtime (> 10 hours recorded in single day this week)
        week_start = today - timedelta(days=7)
        cursor.execute("""
            SELECT e.id, e.first_name, e.last_name, a.date, a.total_hours
            FROM attendance a
            JOIN employees e ON e.id = a.employee_id AND e.tenant_id = a.tenant_id
            WHERE a.tenant_id = %s AND a.date >= %s AND a.total_hours > 10.5
            ORDER BY a.total_hours DESC
            LIMIT 10
        """, (tenant_id, week_start))
        high_overtime = cursor.fetchall()

        anomaly_count = len(frequent_late) + len(missing_checkout) + len(high_overtime)

        groups = []
        if frequent_late:
            names = ", ".join(f"{r['first_name']} {r['last_name']} ({r['late_count']}x)" for r in frequent_late[:3])
            groups.append({
                "type": "RECURRING_LATE_ARRIVALS",
                "severity": "MEDIUM",
                "count": len(frequent_late),
                "summary": f"{len(frequent_late)} employees have 3+ late check-ins this month ({names}).",
                "recommendation": "Review scheduled shift start times or traffic bottlenecks with departmental leads."
            })

        if missing_checkout:
            names = ", ".join(f"{r['first_name']} {r['last_name']}" for r in missing_checkout[:3])
            groups.append({
                "type": "MISSING_CHECKOUT",
                "severity": "LOW",
                "count": len(missing_checkout),
                "summary": f"{len(missing_checkout)} employees checked in on {yesterday.isoformat()} but have no logged checkout ({names}).",
                "recommendation": "Send automated reminder or verify biometric reader status."
            })

        if high_overtime:
            groups.append({
                "type": "ELEVATED_SHIFT_HOURS",
                "severity": "MEDIUM",
                "count": len(high_overtime),
                "summary": f"{len(high_overtime)} shift logs recorded over 10.5 working hours in the past 7 days.",
                "recommendation": "Verify whether overtime hours were pre-approved to prevent fatigue and compliance risks."
            })

        narrative = (
            f"Attendance audit for {today.isoformat()} identified {anomaly_count} total pattern anomalies. "
            f"{'No critical attendance issues detected.' if anomaly_count == 0 else 'Key focus areas include recurring late check-ins and unclosed shift logs.'}"
        )

        try:
            if groups:
                prompt = f"""You are an Attendance Intelligence Analyst. Summarize these verified attendance anomalies into a crisp executive briefing for the HR Director.
Do not invent employee names or numbers.

Anomalies Detected:
{json.dumps(groups, indent=2)}

Output 1-2 professional, analytical paragraphs explaining what happened, why it matters, and what HR should verify."""
                llm_res = _call_llm([{"role": "user", "content": prompt}], temperature=0.2)
                if llm_res and len(llm_res) > 30:
                    narrative = llm_res
        except Exception as e:
            logger.info("LLM anomaly explanation fallback: %s", e)

        return {
            "success": True,
            "tenant_id": tenant_id,
            "evaluation_date": today.isoformat(),
            "total_anomalies_detected": anomaly_count,
            "anomaly_groups": groups,
            "ai_executive_summary": narrative,
            "disclaimer": "All anomaly metrics are calculated from deterministic attendance punch logs."
        }
    finally:
        close_safely(cursor, conn)
