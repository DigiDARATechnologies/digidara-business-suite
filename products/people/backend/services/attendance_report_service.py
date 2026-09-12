from datetime import date, datetime, time

from services.integration_config import whatsapp_metadata
from db import get_db_connection
from services.whatsapp_service import WhatsAppService
from services.chatbot_live_data import today_local


ATTENDANCE_REPORT_TIME = time(10, 30)


def _format_date(value):
    return value.strftime("%d-%m-%Y")


def _format_generated_at(value):
    return value.strftime("%d-%m-%Y %I:%M %p")


def build_daily_attendance_report(tenant_id, target_date=None, generated_at=None):
    report_date = target_date or today_local()
    generated_time = generated_at or datetime.now()
    report_date_str = report_date.strftime("%Y-%m-%d")
    weekday_name = report_date.strftime("%A").lower()

    conn = get_db_connection()
    if not conn:
        raise RuntimeError("Database connection failed")

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT id, weekly_off
            FROM employees
            WHERE LOWER(TRIM(status)) = 'active' AND tenant_id=%s
        """, (tenant_id,))
        employees = cursor.fetchall()
        total_employees = len(employees)

        week_off_employee_ids = {
            employee["id"]
            for employee in employees
            if employee.get("weekly_off")
            and weekday_name in str(employee["weekly_off"]).lower()
        }
        week_off_count = len(week_off_employee_ids)

        cursor.execute("""
            SELECT employee_id, status, check_in_time
            FROM attendance
            WHERE date=%s AND tenant_id=%s
        """, (report_date_str, tenant_id))
        attendance_rows = cursor.fetchall()

        present_employee_ids = set()
        late_employee_ids = set()
        for row in attendance_rows:
            employee_id = row.get("employee_id")
            status = (row.get("status") or "").strip().lower()
            if status in ("present", "active", "late", "wfh"):
                present_employee_ids.add(employee_id)

            check_in_time = row.get("check_in_time")
            if isinstance(check_in_time, datetime) and check_in_time.time() > ATTENDANCE_REPORT_TIME:
                late_employee_ids.add(employee_id)

        present_count = len(present_employee_ids)
        not_in_count = max(0, total_employees - present_count - week_off_count)

        return {
            "company_name": whatsapp_metadata(conn,tenant_id)["company_name"],
            "attendance_date": _format_date(report_date),
            "total_employee_count": total_employees,
            "present": present_count,
            "not_in": not_in_count,
            "week_off": week_off_count,
            "after_10_30": len(late_employee_ids),
            "generated_on": _format_generated_at(generated_time),
        }
    finally:
        cursor.close()
        conn.close()


def format_daily_attendance_report(report):
    return (
        "Today's Attendance\n\n"
        f"Company Name: {report['company_name']}\n"
        f"Attendance Date: {report['attendance_date']}\n\n"
        f"Total Employee Count: {report['total_employee_count']}\n"
        f"Present: {report['present']}\n"
        f"Not In: {report['not_in']}\n"
        f"Week Off: {report['week_off']}\n"
        f"After come 10.30:{report['after_10_30']}\n\n"
        f"Attendance Report Generated on: {report['generated_on']}\n\n"
        "Thank you"
    )


def send_daily_attendance_report(tenant_id, target_date=None):
    # Do not even assemble private data for an unowned outbound destination.
    from services.whatsapp_service import OUTBOUND_DISABLED
    return False, OUTBOUND_DISABLED, None
