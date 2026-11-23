import json
import logging
from typing import Any, Dict, Optional

from db import get_db_connection
from services.ai_hr_service import _call_llm
from services.audit_service import close_safely, write_audit

logger = logging.getLogger(__name__)


def explain_employee_payslip(
    tenant_id: int,
    employee_id: int,
    month: str,
    user_question: Optional[str] = None
) -> Dict[str, Any]:
    """Generates a plain-language explanation of an employee's payslip based on verified database records."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # 1. Fetch current month payroll record
        cursor.execute("""
            SELECT p.*, e.first_name, e.last_name, e.department, e.designation
            FROM payroll p
            JOIN employees e ON e.id = p.employee_id AND e.tenant_id = p.tenant_id
            WHERE p.tenant_id = %s AND p.employee_id = %s AND p.month = %s
        """, (tenant_id, employee_id, month))
        current = cursor.fetchone()

        if not current:
            return {
                "success": False,
                "message": f"No payroll record found for {month}. Please verify the selected pay period.",
                "month": month
            }

        # 2. Fetch previous month for comparison
        prev_month = ""
        try:
            year, m = map(int, month.split("-"))
            if m == 1:
                prev_month = f"{year - 1}-12"
            else:
                prev_month = f"{year}-{m - 1:02d}"
        except Exception:
            pass

        cursor.execute("""
            SELECT * FROM payroll 
            WHERE tenant_id = %s AND employee_id = %s AND month = %s
        """, (tenant_id, employee_id, prev_month))
        previous = cursor.fetchone()

        basic = float(current.get("basic_salary") or 0)
        net = float(current.get("net_salary") or 0)
        allowances = float(current.get("allowances") or 0)
        deductions = float(current.get("deductions") or 0)
        gross = basic + allowances

        # Breakdown dictionary
        breakdown = {
            "month": month,
            "employee_name": f"{current['first_name']} {current['last_name']}".strip(),
            "designation": current.get("designation") or "Employee",
            "basic_salary": basic,
            "allowances": allowances,
            "gross_salary": gross,
            "deductions": deductions,
            "net_salary": net,
            "status": current.get("status") or "Processed",
        }

        diff_summary = None
        if previous:
            prev_net = float(previous.get("net_salary") or 0)
            diff = net - prev_net
            diff_summary = {
                "previous_month": prev_month,
                "previous_net": prev_net,
                "net_difference": diff,
                "direction": "increased" if diff > 0 else ("decreased" if diff < 0 else "unchanged")
            }

        # Default deterministic explanation
        default_explanation = (
            f"For {month}, your Gross Earnings total ₹{gross:,.2f} (Basic: ₹{basic:,.2f}, Allowances: ₹{allowances:,.2f}). "
            f"After total deductions of ₹{deductions:,.2f}, your Net Take-Home Pay is ₹{net:,.2f}."
        )
        if diff_summary and diff_summary["direction"] != "unchanged":
            default_explanation += f" Compared to {prev_month}, your net pay {diff_summary['direction']} by ₹{abs(diff_summary['net_difference']):,.2f}."

        explanation = default_explanation

        # LLM enrichment if question asked or for conversational depth
        try:
            prompt = f"""You are a professional Payroll Assistant. Explain this exact payslip data in clear, reassuring, and simple English to the employee.
Never change or fabricate numbers.

Payslip Data for {current['first_name']}:
- Month: {month}
- Basic Salary: ₹{basic:,.2f}
- Allowances: ₹{allowances:,.2f}
- Gross Earnings: ₹{gross:,.2f}
- Deductions: ₹{deductions:,.2f}
- Net Take-Home Pay: ₹{net:,.2f}
- Previous Month ({prev_month}) Net: ₹{diff_summary['previous_net'] if diff_summary else 'N/A'}

Employee's question: {user_question or 'Please explain how my net take-home salary was computed.'}

Provide an explanation in 2-3 short, clear paragraphs."""
            llm_text = _call_llm([{"role": "user", "content": prompt}], temperature=0.2)
            if llm_text and len(llm_text) > 30:
                explanation = llm_text
        except Exception as e:
            logger.info("LLM payslip explanation unavailable, using deterministic breakdown: %s", e)

        write_audit("ai.payroll.explained", "payroll", current["id"], metadata={"month": month, "employee_id": employee_id})

        return {
            "success": True,
            "breakdown": breakdown,
            "comparison": diff_summary,
            "explanation": explanation
        }
    finally:
        close_safely(cursor, conn)
