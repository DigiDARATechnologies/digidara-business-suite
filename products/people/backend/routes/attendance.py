from authorization import require_permission
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from datetime import datetime, date, timedelta
from calendar import monthrange
from collections import defaultdict
from authorization import can_access_employee
from company_holidays import (
    company_holiday_dates,
    get_company_holiday,
    get_company_holidays,
)
from services.chatbot_live_data import today_local

attendance_bp = Blueprint('attendance', __name__)


def _as_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value:
        try:
            return datetime.strptime(str(value)[:10], '%Y-%m-%d').date()
        except ValueError:
            return None
    return None


def _scheduled_dates(start_date, end_date, weekly_off, holiday_dates=None):
    """Return scheduled work dates, defaulting to Sunday as the weekly off."""
    if start_date > end_date:
        return set()

    off_text = str(weekly_off or 'Sunday').strip().lower()
    holiday_dates = holiday_dates or set()
    result = set()
    current = start_date
    while current <= end_date:
        if (
            current.strftime('%A').lower() not in off_text
            and current not in holiday_dates
        ):
            result.add(current)
        current += timedelta(days=1)
    return result


@attendance_bp.route('/monthly-summary', methods=['GET'])
@require_permission("reports.read")
def get_monthly_attendance_summary():
    """Return an employee-by-employee attendance and leave reconciliation."""
    month = request.args.get('month', today_local().strftime('%Y-%m')).strip()
    try:
        year, month_number = map(int, month.split('-'))
        if month_number < 1 or month_number > 12:
            raise ValueError
        month_start = date(year, month_number, 1)
    except (TypeError, ValueError):
        return jsonify({'success': False, 'message': 'Month must use YYYY-MM format.'}), 400

    month_end = date(year, month_number, monthrange(year, month_number)[1])
    today = today_local()
    elapsed_end = min(today, month_end)
    month_holidays = get_company_holidays(month_start, month_end)
    holiday_dates = company_holiday_dates(month_start, month_end)

    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Database connection failed'}), 500

    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT e.id, e.first_name, e.last_name, e.email, e.department,
                   e.designation, e.joining_date, e.work_days, e.weekly_off
            FROM employees e
            WHERE LOWER(TRIM(e.status)) = 'active' AND e.tenant_id=%s
              AND NOT EXISTS (
                  SELECT 1 FROM users u
                  WHERE u.employee_id = e.id
                    AND LOWER(u.role) IN ('admin', 'administrator')
              )
            ORDER BY e.first_name, e.last_name, e.id
        """, (g.tenant_id,))
        employees = cursor.fetchall()

        cursor.execute("""
            SELECT employee_id, date, status, total_hours
            FROM attendance
            WHERE date BETWEEN %s AND %s AND tenant_id=%s
        """, (month_start, month_end, g.tenant_id))
        attendance_by_employee = defaultdict(list)
        for row in cursor.fetchall():
            attendance_by_employee[row['employee_id']].append(row)

        cursor.execute("""
            SELECT employee_id, start_date, end_date, status, leave_type
            FROM leave_requests
            WHERE start_date<=%s AND end_date>=%s AND tenant_id=%s
        """, (month_end, month_start, g.tenant_id))
        leave_by_employee = defaultdict(list)
        for row in cursor.fetchall():
            leave_by_employee[row['employee_id']].append(row)

        rows = []
        for employee in employees:
            joining_date = _as_date(employee.get('joining_date')) or month_start
            schedule_start = max(month_start, joining_date)
            scheduled = _scheduled_dates(
                schedule_start,
                month_end,
                employee.get('weekly_off'),
                holiday_dates
            )
            elapsed_scheduled = {
                work_date for work_date in scheduled
                if month_start <= work_date <= elapsed_end
            } if elapsed_end >= month_start else set()
            remaining_scheduled = {work_date for work_date in scheduled if work_date > today}

            worked_dates = set()
            wfh_dates = set()
            late_dates = set()
            total_hours = 0.0
            for attendance in attendance_by_employee.get(employee['id'], []):
                attendance_date = _as_date(attendance.get('date'))
                status = str(attendance.get('status') or '').strip().lower()
                if (
                    attendance_date in scheduled
                    and status in ('present', 'active', 'late', 'wfh', 'checked in')
                ):
                    worked_dates.add(attendance_date)
                    if status == 'wfh':
                        wfh_dates.add(attendance_date)
                    if status == 'late':
                        late_dates.add(attendance_date)
                    total_hours += float(attendance.get('total_hours') or 0)

            leave_dates = {
                'approved': set(),
                'pending': set(),
                'rejected': set(),
            }
            for leave in leave_by_employee.get(employee['id'], []):
                leave_status = str(leave.get('status') or '').strip().lower()
                if leave_status not in leave_dates:
                    continue
                leave_start = max(month_start, _as_date(leave.get('start_date')) or month_start)
                leave_end = min(month_end, _as_date(leave.get('end_date')) or month_end)
                current = leave_start
                while current <= leave_end:
                    if current in elapsed_scheduled and current not in worked_dates:
                        leave_dates[leave_status].add(current)
                    current += timedelta(days=1)

            absent_dates = elapsed_scheduled - worked_dates
            approved_leave_dates = absent_dates & leave_dates['approved']
            pending_leave_dates = absent_dates & leave_dates['pending']
            rejected_leave_dates = absent_dates & leave_dates['rejected']
            applied_leave_dates = (
                approved_leave_dates | pending_leave_dates | rejected_leave_dates
            )
            non_applied_leave_dates = absent_dates - applied_leave_dates
            unexcused_dates = absent_dates - approved_leave_dates - pending_leave_dates

            if not absent_dates:
                leave_coverage = 'No absence'
            elif not unexcused_dates and pending_leave_dates:
                leave_coverage = 'Awaiting approval'
            elif not unexcused_dates:
                leave_coverage = 'Covered'
            elif approved_leave_dates or pending_leave_dates:
                leave_coverage = 'Partially covered'
            else:
                leave_coverage = 'Not covered'

            elapsed_working_days = len(elapsed_scheduled)
            worked_days = len(worked_dates & elapsed_scheduled)
            attendance_percentage = (
                round((worked_days / elapsed_working_days) * 100, 1)
                if elapsed_working_days else 0
            )

            rows.append({
                'employee_id': employee['id'],
                'employee_name': f"{employee.get('first_name') or ''} {employee.get('last_name') or ''}".strip(),
                'email': employee.get('email'),
                'department': employee.get('department') or 'Unassigned',
                'designation': employee.get('designation') or 'Employee',
                'work_days': employee.get('work_days') or 'Monday - Saturday',
                'weekly_off': employee.get('weekly_off') or 'Sunday',
                'working_days': len(scheduled),
                'elapsed_working_days': elapsed_working_days,
                'worked_days': worked_days,
                'remaining_working_days': len(remaining_scheduled),
                'absent_days': len(absent_dates),
                'approved_leave_days': len(approved_leave_dates),
                'pending_leave_days': len(pending_leave_dates),
                'rejected_leave_days': len(rejected_leave_dates),
                'applied_leave_days': len(applied_leave_dates),
                'non_applied_leave_days': len(non_applied_leave_dates),
                'unexcused_absent_days': len(unexcused_dates),
                'wfh_days': len(wfh_dates),
                'late_days': len(late_dates),
                'total_hours': round(total_hours, 2),
                'attendance_percentage': attendance_percentage,
                'leave_coverage': leave_coverage,
            })

        summary = {
            'employee_count': len(rows),
            'total_worked_days': sum(row['worked_days'] for row in rows),
            'remaining_working_days': sum(row['remaining_working_days'] for row in rows),
            'approved_leave_days': sum(row['approved_leave_days'] for row in rows),
            'pending_leave_days': sum(row['pending_leave_days'] for row in rows),
            'unexcused_absent_days': sum(row['unexcused_absent_days'] for row in rows),
            'average_attendance': round(
                sum(row['attendance_percentage'] for row in rows) / len(rows), 1
            ) if rows else 0,
        }

        return jsonify({
            'success': True,
            'data': {
                'month': month,
                'month_start': month_start.isoformat(),
                'month_end': month_end.isoformat(),
                'holidays': month_holidays,
                'summary': summary,
                'employees': rows,
            }
        }), 200
    except Exception as e:
        print(f"Error in monthly attendance summary: {e}")
        return jsonify({'success': False, 'message': str(e), 'data': None}), 500
    finally:
        cursor.close()
        conn.close()

# ATTENDANCE: SUMMARY
@attendance_bp.route('/holidays', methods=['GET'])
def get_holidays():
    """Return the shared company holiday calendar for relevant app views."""
    month = str(request.args.get('month') or '').strip()
    start_value = request.args.get('start_date')
    end_value = request.args.get('end_date')

    if month:
        try:
            year, month_number = map(int, month.split('-'))
            month_start = date(year, month_number, 1)
            month_end = date(year, month_number, monthrange(year, month_number)[1])
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': 'Month must use YYYY-MM format.'}), 400
        holidays = get_company_holidays(month_start, month_end)
    else:
        holidays = get_company_holidays(start_value, end_value)

    return jsonify({'success': True, 'data': holidays}), 200


# ATTENDANCE: SUMMARY
@attendance_bp.route('/summary', methods=['GET'])
@require_permission("reports.read")
def get_summary():
    try:
        conn = get_db_connection()
        if not conn:
            return jsonify({'success': False, 'message': 'Database connection failed'}), 500
            
        cursor = conn.cursor(dictionary=True)
        today_str = today_local().strftime('%Y-%m-%d')
        
        # Get total valid employees count (exclude admin and terminated)
        # Fix: Using COALESCE to handle NULL roles for manually added employees
        cursor.execute("""
            SELECT COUNT(*) as total FROM employees
            WHERE LOWER(TRIM(status)) = 'active' AND tenant_id=%s
        """, (g.tenant_id,))
        total_emp = cursor.fetchone()['total'] or 0

        # Get today's attendance stats
        cursor.execute("SELECT status,COUNT(DISTINCT employee_id) as count FROM attendance WHERE date=%s AND tenant_id=%s GROUP BY status", (today_str, g.tenant_id))
        records = cursor.fetchall()
        
        present = sum([int(r['count'] or 0) for r in records if r['status'] and r['status'].lower() in ('present', 'active', 'late')])
        leave = sum([int(r['count'] or 0) for r in records if r['status'] and r['status'].lower() == 'leave'])
        wfh = sum([int(r['count'] or 0) for r in records if r['status'] and r['status'].lower() == 'wfh'])
        
        # Check leave_requests table for approved leaves today
        cursor.execute("""
            SELECT COUNT(DISTINCT employee_id) as leave_count 
            FROM leave_requests 
            WHERE status = 'Approved' 
            AND %s BETWEEN start_date AND end_date AND tenant_id=%s
        """, (today_str, g.tenant_id))
        db_leave_count = cursor.fetchone()['leave_count'] or 0
        
        # Combine leave counts
        total_leave = max(leave, db_leave_count)
        
        today_holiday = get_company_holiday(today_str)
        # A declared holiday is a non-working day, so missing attendance is not absence.
        absent = 0 if today_holiday else max(0, total_emp - present - total_leave - wfh)

        cursor.close()
        conn.close()
        
        return jsonify({
            'success': True,
            'data': {
                'total_employees': total_emp,
                'present_today': present,
                'absent_today': absent,
                'on_leave': total_leave,
                'wfh': wfh,
                'is_company_holiday': bool(today_holiday),
                'company_holiday': today_holiday,
            }
        })
    except Exception as e:
        print(f"Error in get_summary: {e}")
        return jsonify({
            'success': False,
            'message': str(e),
            'data': {
                'total_employees': 0, 'present_today': 0, 'absent_today': 0, 'on_leave': 0, 'wfh': 0
            }
        }), 200

# ATTENDANCE: DETAILED LOG
@attendance_bp.route('/', methods=['GET', 'POST'])
@require_permission("reports.read")
def get_detailed_attendance():
    if request.method == 'POST':
        # ... (POST logic remains same)
        pass

    date_filter = request.args.get('date')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    is_range = bool(start_date or end_date)
    target_date = date_filter if date_filter else today_local().strftime('%Y-%m-%d')
    target_holiday = get_company_holiday(target_date)
    
    # 1. Get existing attendance records
    query = """
        SELECT a.id, e.first_name, e.last_name, e.email, e.phone,
               e.department, e.designation, e.employment_type, e.work_location,
               e.status AS employee_status,
               COALESCE(NULLIF(e.designation, ''), (SELECT CASE WHEN c.role='EMPLOYEE' THEN 'Employee' ELSE 'Admin' END FROM tenant_memberships c
                WHERE c.employee_id=e.id AND c.tenant_id=e.tenant_id ORDER BY c.id DESC LIMIT 1)) AS role,
               a.employee_id, a.date, a.check_in_time, a.check_out_time,
               a.status, a.total_hours, a.remarks
        FROM attendance a
        JOIN employees e ON a.employee_id=e.id AND a.tenant_id=e.tenant_id
    """
    
    if is_range:
        print(f"DEBUG: Detailed Attendance Requested. Range: {start_date} to {end_date}")
        if start_date and end_date:
            cursor.execute(query + " WHERE a.tenant_id=%s AND a.date >= %s AND a.date <= %s ORDER BY a.date DESC, e.first_name ASC", (g.tenant_id, start_date, end_date))
        elif start_date:
            cursor.execute(query + " WHERE a.tenant_id=%s AND a.date >= %s ORDER BY a.date DESC, e.first_name ASC", (g.tenant_id, start_date))
        elif end_date:
            cursor.execute(query + " WHERE a.tenant_id=%s AND a.date <= %s ORDER BY a.date DESC, e.first_name ASC", (g.tenant_id, end_date))
    elif date_filter:
        print(f"DEBUG: Detailed Attendance Requested. target_date={target_date}")
        cursor.execute(query + " WHERE a.tenant_id=%s AND a.date=%s ORDER BY a.date DESC", (g.tenant_id, target_date))
    else:
        print(f"DEBUG: Detailed Attendance Requested. target_date={target_date} (DEFAULT)")
        cursor.execute(query + " WHERE a.tenant_id=%s ORDER BY a.date DESC LIMIT 100", (g.tenant_id,))
        
    data = cursor.fetchall()
    
    # If filtering by a duration, return actual DB records directly to prevent massive overhead
    if is_range:
        cursor.close()
        conn.close()
        return jsonify({'success': True, 'data': data})
        
    # 2. Add 'Absent' or 'On Leave' records for employees without a record
    cursor.execute("""
        SELECT e.id, e.first_name, e.last_name, e.email, e.phone,
               e.department, e.designation, e.employment_type, e.work_location,
               e.status AS employee_status,
               COALESCE(NULLIF(e.designation, ''), (SELECT CASE WHEN c.role='EMPLOYEE' THEN 'Employee' ELSE 'Admin' END FROM tenant_memberships c
                WHERE c.employee_id=e.id AND c.tenant_id=e.tenant_id ORDER BY c.id DESC LIMIT 1)) AS role
        FROM employees e
        WHERE LOWER(TRIM(e.status)) = 'active' AND e.tenant_id=%s
        AND e.id NOT IN (
            SELECT employee_id FROM attendance WHERE date=%s AND tenant_id=%s
        )
    """, (g.tenant_id, target_date, g.tenant_id))
    
    missing_employees = cursor.fetchall()
    
    # DEBUG: Massive print to help diagnose
    print("\n" + "="*50)
    print(f"ATTENDANCE DEBUG for {target_date}")
    print(f"Total Missing/Absent Found: {len(missing_employees)}")
    for m in missing_employees:
        print(f" -> MISSING: ID {m['id']} | Name: {m['first_name']} | Status: {m['employee_status']}")
    print("="*50 + "\n")
    
    # 3. Check for leaves for these missing employees
    # Fix: Case-insensitive and trim status for robustness
    cursor.execute("""
        SELECT employee_id FROM leave_requests 
        WHERE LOWER(TRIM(status))='approved' AND %s BETWEEN start_date AND end_date AND tenant_id=%s
    """, (target_date, g.tenant_id))
    employees_on_leave = [r['employee_id'] for r in cursor.fetchall()]
    print(f"DEBUG: Found {len(employees_on_leave)} employees on approved leave today")
    
    virtual_records = []
    for emp in missing_employees:
        is_on_leave = emp['id'] in employees_on_leave
        record_status = (
            'Company Holiday'
            if target_holiday
            else 'On Leave' if is_on_leave else 'Absent'
        )
        virtual_records.append({
            'id': f"m-{emp['id']}-{target_date}",
            'first_name': emp['first_name'],
            'last_name': emp['last_name'],
            'email': emp['email'],
            'phone': emp['phone'],
            'department': emp['department'],
            'designation': emp['designation'],
            'employment_type': emp['employment_type'],
            'work_location': emp['work_location'],
            'employee_status': emp['employee_status'],
            'role': emp['role'],
            'employee_id': emp['id'],
            'date': target_date,
            'check_in_time': None,
            'check_out_time': None,
            'status': record_status,
            'total_hours': 0,
            'remarks': (
                target_holiday['name']
                if target_holiday
                else 'Approved Leave' if is_on_leave else 'System: No attendance record found'
            ),
            'is_company_holiday': bool(target_holiday),
            'company_holiday': target_holiday,
        })
    
    # Combined: Put NEWEST (including virtual) at the top
    combined_data = virtual_records + data
    
    cursor.close()
    conn.close()
    return jsonify({'success': True, 'data': combined_data})

# ATTENDANCE: EMPLOYEE VIEW
@attendance_bp.route('/employee/<int:emp_id>', methods=['GET'])
def get_employee_attendance(emp_id):
    if not can_access_employee(emp_id):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM attendance WHERE employee_id=%s AND tenant_id=%s ORDER BY date DESC", (emp_id, g.tenant_id))
    records = cursor.fetchall()
    local_today = today_local()
    holiday_start = date(local_today.year, 1, 1)
    holiday_end = date(local_today.year + 1, 12, 31)
    holidays = get_company_holidays(holiday_start, holiday_end)
    
    working_records = [
        record for record in records
        if 'holiday' not in str(record.get('status') or '').lower()
    ]
    present = sum(1 for r in working_records if r['status'].lower() == 'present')
    absent = sum(1 for r in working_records if r['status'].lower() == 'absent')
    leave = sum(1 for r in working_records if r['status'].lower() == 'leave')
    
    percentage = (present / len(working_records)) * 100 if working_records else 0
    
    cursor.close()
    conn.close()
    
    return jsonify({
        'success': True,
        'data': {
            'records': records,
            'total_present': present,
            'total_absent': absent,
            'total_leave': leave,
            'percentage': round(percentage, 1),
            'holidays': holidays,
        }
    })

# ATTENDANCE: WEEKLY STATS FOR CHART (MON-SAT)
@attendance_bp.route('/stats/weekly', methods=['GET'])
@require_permission("reports.read")
def get_weekly_stats():
    # Use provided date or default to today
    date_str = request.args.get('date', today_local().strftime('%Y-%m-%d'))
    try:
        current_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        current_date = today_local()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Calculate Monday for the week containing current_date
    # weekday() returns 0 for Monday, 6 for Sunday
    monday = current_date - timedelta(days=current_date.weekday())
    
    # Fetch total valid employees (active, including admins) to calculate true absences
    cursor.execute("""
        SELECT COUNT(*) as total 
        FROM employees 
        WHERE LOWER(TRIM(status)) = 'active' AND tenant_id=%s
    """, (g.tenant_id,))
    active_pool = cursor.fetchone()['total'] or 0

    # Generate dates for Mon to Sun (7 days)
    week_dates = []
    for i in range(7): 
        week_dates.append(monday + timedelta(days=i))
    
    holiday_dates = {
        holiday['date']: holiday
        for holiday in get_company_holidays(week_dates[0], week_dates[-1])
    }
    chart_data = []
    total_found = 0
    for d in week_dates:
        cursor.execute("""
            SELECT 
                COUNT(DISTINCT CASE WHEN LOWER(status) IN ('present', 'active', 'late', 'wfh') THEN employee_id END) as present
            FROM attendance 
            WHERE date=%s AND tenant_id=%s
        """, (d, g.tenant_id))
        row = cursor.fetchone()
        
        present_count = int(row['present'] or 0)
        
        # Calculate true absent count: 
        # If the day hasn't happened yet, absent should be 0.
        # Otherwise, anyone who isn't present is mathematically absent.
        holiday = holiday_dates.get(d.isoformat())
        if d <= today_local() and not holiday:
            absent_count = max(0, active_pool - present_count)
            # If the entire database is completely empty on this day, we might want to default to 0 to avoid false red walls
            # But the user asked for REAL data flow of resources. So if it's a weekday, absent_count is true.
            # Usually Sunday is 0. Let's just output it!
        else:
            absent_count = 0
            
        if present_count > 0:
            total_found = total_found + 1

        chart_data.append({
            'name': d.strftime('%a'),
            'present': present_count,
            'absent': absent_count,
            'date': d.strftime('%Y-%m-%d'),
            'is_company_holiday': bool(holiday),
            'holiday': holiday,
        })
        
    # If absolutely no attendance records exist for the entire week, 
    # we return 0s instead of demo data to ensure "real calculation" feel
    # unless it's a completely empty database, then we can provide slight guidance
    if total_found == 0:
        # Check if there's ANY attendance data at all in the DB
        cursor.execute("SELECT COUNT(*) as total FROM attendance WHERE tenant_id=%s", (g.tenant_id,))
        if cursor.fetchone()['total'] == 0:
            # Only then provide some visual placeholders so the chart isn't empty on first run
            chart_data = [
                {
                    'name': d.strftime('%a'),
                    'present': 0,
                    'absent': 0,
                    'date': d.strftime('%Y-%m-%d'),
                    'is_company_holiday': d.isoformat() in holiday_dates,
                    'holiday': holiday_dates.get(d.isoformat()),
                }
                for d in week_dates
            ]
        else:
            # We have data, just none this week. Show zeros.
            pass

    cursor.close()
    conn.close()
    
    return jsonify({
        'success': True,
        'data': chart_data
    })
