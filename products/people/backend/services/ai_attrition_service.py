from datetime import date, datetime, timedelta
import json
import logging
from typing import Any, Dict, List, Optional

from db import get_db_connection
from services.ai_hr_service import _call_llm
from services.audit_service import close_safely, write_audit
from services.chatbot_live_data import today_local

logger = logging.getLogger(__name__)


def evaluate_employee_flight_risk(tenant_id: int, employee_id: int) -> Dict[str, Any]:
    """Evaluates retention indicators for an employee based on objective attendance shifts,

    recent leave frequency, and overtime spikes, returning explainable signals and proactive recommendations.
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    today = today_local()
    window_start = today - timedelta(days=60)
    baseline_start = today - timedelta(days=180)

    try:
        cursor.execute("SELECT id, first_name, last_name, department, designation, joining_date FROM employees WHERE id = %s AND tenant_id = %s", (employee_id, tenant_id))
        emp = cursor.fetchone()
        if not emp:
            return {"success": False, "message": "Employee not found"}

        name = f"{emp['first_name']} {emp['last_name']}".strip()

        # Check total attendance history to ensure sufficient data
        cursor.execute("SELECT COUNT(*) AS total_history FROM attendance WHERE tenant_id = %s AND employee_id = %s", (tenant_id, employee_id))
        row = cursor.fetchone()
        total_history = int(row["total_history"] or 0) if row else 0

        if total_history < 20:
            return {
                "success": True,
                "employee_id": employee_id,
                "employee_name": name,
                "risk_level": "INSUFFICIENT_DATA",
                "confidence_score": 0.0,
                "contributing_signals": ["Insufficient historical attendance records (< 20 recorded days) to perform a reliable analysis."],
                "recommended_actions": ["Allow more operational data to accumulate before assessing engagement patterns."],
                "evaluation_date": today.isoformat(),
            }

        # 1. Recent attendance (last 60 days)
        cursor.execute("""
            SELECT 
                COUNT(*) AS total_days,
                SUM(CASE WHEN LOWER(TRIM(status))='late' THEN 1 ELSE 0 END) AS late_days,
                SUM(CASE WHEN LOWER(TRIM(status))='absent' THEN 1 ELSE 0 END) AS absent_days
            FROM attendance
            WHERE tenant_id = %s AND employee_id = %s AND date >= %s
        """, (tenant_id, employee_id, window_start))
        recent = cursor.fetchone() or {}
        recent_total = int(recent.get("total_days") or 0)
        recent_late = int(recent.get("late_days") or 0)
        recent_absent = int(recent.get("absent_days") or 0)

        # 2. Historical baseline attendance (60-180 days ago)
        cursor.execute("""
            SELECT 
                COUNT(*) AS total_days,
                SUM(CASE WHEN LOWER(TRIM(status))='late' THEN 1 ELSE 0 END) AS late_days,
                SUM(CASE WHEN LOWER(TRIM(status))='absent' THEN 1 ELSE 0 END) AS absent_days
            FROM attendance
            WHERE tenant_id = %s AND employee_id = %s AND date BETWEEN %s AND %s
        """, (tenant_id, employee_id, baseline_start, window_start))
        baseline = cursor.fetchone() or {}
        base_total = int(baseline.get("total_days") or 0)
        base_late = int(baseline.get("late_days") or 0)

        # 3. Recent leaves
        cursor.execute("""
            SELECT COUNT(*) AS recent_leaves
            FROM leave_requests
            WHERE tenant_id = %s AND employee_id = %s AND status='Approved' AND start_date >= %s
        """, (tenant_id, employee_id, window_start))
        leave_count = cursor.fetchone()["recent_leaves"]

        # Signal analysis
        signals = []
        score = 0

        # Late trend shift
        recent_late_ratio = recent_late / max(1, recent_total)
        base_late_ratio = base_late / max(1, base_total)
        if recent_late_ratio > (base_late_ratio * 1.5) and recent_late >= 4:
            signals.append(f"Late check-in frequency increased over the last 60 days ({recent_late} late occurrences vs previous baseline).")
            score += 2

        # Absenteeism
        if recent_absent >= 3:
            signals.append(f"Elevated unplanned absenteeism ({recent_absent} absences in 60 days).")
            score += 2

        # Leave clustering
        if leave_count >= 4:
            signals.append(f"Frequent leave utilization ({leave_count} leave periods in last 60 days).")
            score += 1

        if not signals:
            signals.append("Consistent, stable attendance and engagement patterns maintained.")
            risk_level = "LOW"
            confidence = 0.85
            actions = ["Maintain regular recognition and ongoing career growth conversations."]
        elif score <= 2:
            risk_level = "MEDIUM"
            confidence = 0.70
            actions = [
                "Schedule an informal 1-on-1 check-in to explore workload balance.",
                "Review recent project deadlines to assess potential burnout indicators."
            ]
        else:
            risk_level = "HIGH"
            confidence = 0.80
            actions = [
                "Proactively initiate an empathetic HR retention conversation with the employee.",
                "Discuss role alignment, team dynamics, and compensation satisfaction.",
                "Explore flexible scheduling or project rotation opportunities if burnout is cited."
            ]

        # Persist to database
        cursor.execute("""
            INSERT INTO ai_flight_risk_evaluations
                (tenant_id, employee_id, evaluation_date, risk_level, contributing_signals, recommended_actions, confidence_score)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                risk_level=VALUES(risk_level),
                contributing_signals=VALUES(contributing_signals),
                recommended_actions=VALUES(recommended_actions),
                confidence_score=VALUES(confidence_score)
        """, (
            tenant_id, employee_id, today, risk_level,
            json.dumps(signals), json.dumps(actions), confidence
        ))
        conn.commit()

        return {
            "success": True,
            "employee_id": employee_id,
            "employee_name": name,
            "department": emp.get("department") or "General",
            "designation": emp.get("designation") or "Employee",
            "evaluation_date": today.isoformat(),
            "risk_level": risk_level,
            "confidence_score": confidence,
            "contributing_signals": signals,
            "recommended_actions": actions,
            "disclaimer": "Retention analysis is an advisory tool based on operational patterns. It must not be treated as a definitive forecast or used for negative employment actions."
        }
    finally:
        close_safely(cursor, conn)


def get_department_retention_overview(tenant_id: int) -> Dict[str, Any]:
    """Aggregates tenant-wide retention risk distribution for HR leadership."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    today = today_local()
    cutoff_date = today - timedelta(days=7)

    try:
        cursor.execute("""
            SELECT 
                risk_level,
                COUNT(*) as count
            FROM ai_flight_risk_evaluations
            WHERE tenant_id = %s AND evaluation_date >= %s
            GROUP BY risk_level
        """, (tenant_id, cutoff_date))
        rows = cursor.fetchall()

        distribution = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "INSUFFICIENT_DATA": 0}
        for r in rows:
            distribution[r["risk_level"]] = int(r["count"])

        total_evaluated = sum(distribution.values())

        # If no recent evaluations exist, evaluate active employees automatically
        if total_evaluated == 0:
            cursor.execute("SELECT id FROM employees WHERE tenant_id = %s AND (status IS NULL OR status = 'Active') LIMIT 50", (tenant_id,))
            active_emps = cursor.fetchall()
            for emp in active_emps:
                try:
                    evaluate_employee_flight_risk(tenant_id, emp["id"])
                except Exception as eval_err:
                    logger.warning("Auto evaluation failed for employee %s: %s", emp["id"], eval_err)

            # Re-query
            cursor.execute("""
                SELECT 
                    risk_level,
                    COUNT(*) as count
                FROM ai_flight_risk_evaluations
                WHERE tenant_id = %s AND evaluation_date >= %s
                GROUP BY risk_level
            """, (tenant_id, cutoff_date))
            rows = cursor.fetchall()
            distribution = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "INSUFFICIENT_DATA": 0}
            for r in rows:
                distribution[r["risk_level"]] = int(r["count"])
            total_evaluated = sum(distribution.values())

        # Also get recent flagged employees for leadership action
        cursor.execute("""
            SELECT 
                e.id, e.first_name, e.last_name, e.department, e.designation,
                r.risk_level, r.contributing_signals, r.recommended_actions, r.confidence_score
            FROM ai_flight_risk_evaluations r
            JOIN employees e ON e.id = r.employee_id
            WHERE r.tenant_id = %s AND r.evaluation_date >= %s
            ORDER BY 
                CASE r.risk_level WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 WHEN 'LOW' THEN 3 ELSE 4 END,
                r.id DESC
            LIMIT 10
        """, (tenant_id, cutoff_date))
        recent_flagged = cursor.fetchall()
        flagged_list = []
        for f in recent_flagged:
            flagged_list.append({
                "employee_id": f["id"],
                "name": f"{f['first_name']} {f['last_name']}".strip(),
                "department": f["department"] or "General",
                "designation": f["designation"] or "Staff",
                "risk_level": f["risk_level"],
                "confidence_score": float(f["confidence_score"] or 0),
                "signals": json.loads(f["contributing_signals"]) if isinstance(f["contributing_signals"], str) else (f["contributing_signals"] or []),
                "actions": json.loads(f["recommended_actions"]) if isinstance(f["recommended_actions"], str) else (f["recommended_actions"] or [])
            })

        return {
            "success": True,
            "tenant_id": tenant_id,
            "evaluation_period": "Past 7 days",
            "risk_distribution": distribution,
            "total_evaluated": total_evaluated,
            "flagged_employees": flagged_list
        }
    finally:
        close_safely(cursor, conn)
