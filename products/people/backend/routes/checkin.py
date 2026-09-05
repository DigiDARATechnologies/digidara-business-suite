from authorization import require_permission
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from config import get_office_coordinates, get_allowed_radius, get_bypass_geofencing
import datetime
from decimal import Decimal
import math
from company_holidays import get_company_holiday
from authorization import can_access_employee, has_permission

checkin_bp = Blueprint('checkin', __name__)

MAX_SESSIONS_PER_DAY = 3
APP_TIMEZONE = datetime.timezone(datetime.timedelta(hours=5, minutes=30))


def application_now():
    """Return a naive timestamp in the application's India business timezone."""
    return datetime.datetime.now(APP_TIMEZONE).replace(tzinfo=None)


def application_date():
    return application_now().date().isoformat()


def ensure_wfh_schema(cursor, conn):
    """Keep WFH check-ins compatible with databases created before work_mode."""
    cursor.execute("SHOW COLUMNS FROM employee_checkins LIKE 'work_mode'")
    if not cursor.fetchone():
        cursor.execute(
            "ALTER TABLE employee_checkins "
            "ADD COLUMN work_mode VARCHAR(20) DEFAULT 'Office'"
        )

    cursor.execute("SHOW COLUMNS FROM employee_checkins LIKE 'latitude'")
    latitude_column = cursor.fetchone()
    latitude_nullable = (
        latitude_column.get('Null')
        if isinstance(latitude_column, dict)
        else latitude_column[2] if latitude_column else None
    )
    if latitude_column and latitude_nullable == 'NO':
        cursor.execute(
            "ALTER TABLE employee_checkins "
            "MODIFY latitude DECIMAL(10, 8) NULL"
        )

    cursor.execute("SHOW COLUMNS FROM employee_checkins LIKE 'longitude'")
    longitude_column = cursor.fetchone()
    longitude_nullable = (
        longitude_column.get('Null')
        if isinstance(longitude_column, dict)
        else longitude_column[2] if longitude_column else None
    )
    if longitude_column and longitude_nullable == 'NO':
        cursor.execute(
            "ALTER TABLE employee_checkins "
            "MODIFY longitude DECIMAL(11, 8) NULL"
        )

    conn.commit()


# ============================================================
# HELPER: Calculate distance using Haversine formula
# ============================================================
def calculate_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two GPS coordinates in meters"""
    R = 6371000
    dLat = math.radians(lat2 - lat1)
    dLon = math.radians(lon2 - lon1)
    a = (math.sin(dLat/2) * math.sin(dLat/2) +
         math.cos(math.radians(lat1)) *
         math.cos(math.radians(lat2)) *
         math.sin(dLon/2) * math.sin(dLon/2))
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def serialize_row(row):
    """Convert Decimal / datetime values in a dict to JSON-safe types"""
    if not row:
        return row
    out = dict(row)
    for k, v in out.items():
        if isinstance(v, datetime.datetime):
            out[k] = v.isoformat()
        elif isinstance(v, Decimal):
            out[k] = float(v)
    return out


# ============================================================
# POST /api/checkin  — Create a new check-in session (max 3/day)
# ============================================================
@checkin_bp.route('/checkin', methods=['POST'])
def create_checkin():
    """Create a new employee check-in with GPS validation (up to 3 sessions/day)"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request format"}), 400

        requested_employee_id = data.get('employee_id')
        employee_id = requested_employee_id if has_permission('employee.read') else getattr(g, 'employee_id', None)
        latitude    = data.get('latitude')
        longitude   = data.get('longitude')
        work_mode   = str(data.get('work_mode', 'Office')).strip()

        if work_mode not in ('Office', 'WFH'):
            return jsonify({"success": False, "message": "work_mode must be Office or WFH"}), 400
        if not employee_id:
            return jsonify({"success": False, "message": "employee_id is required"}), 400
        if requested_employee_id and not can_access_employee(requested_employee_id):
            return jsonify({"success": False, "message": "Employee not found"}), 404

        accuracy = data.get('accuracy', 0)
        distance = 0

        if work_mode == 'Office':
            if latitude is None or longitude is None:
                return jsonify({"success": False, "message": "Location is required for office check-in"}), 400

            OFFICE_LAT, OFFICE_LNG = get_office_coordinates()
            ALLOWED_RADIUS_METERS  = get_allowed_radius()
            distance = calculate_distance(latitude, longitude, OFFICE_LAT, OFFICE_LNG)
            effective_radius = ALLOWED_RADIUS_METERS + accuracy

            if not get_bypass_geofencing() and distance > effective_radius:
                return jsonify({
                    "success": False,
                    "message": f"GPS validation failed: You are {round(float(distance), 1)}m away from the office. Please check in within {round(float(effective_radius), 1)}m (including {round(float(accuracy), 1)}m accuracy tolerance).",
                    "distance": round(float(distance), 1),
                    "allowedRadius": ALLOWED_RADIUS_METERS,
                    "accuracy": accuracy,
                    "effectiveRadius": effective_radius
                }), 400

        initial_status = 'Checked In'

        conn = get_db_connection()
        if not conn:
            return jsonify({"error": "Database error"}), 500
        cursor = conn.cursor(dictionary=True)
        ensure_wfh_schema(cursor, conn)

        # Verify employee exists
        cursor.execute("SELECT id, first_name, last_name FROM employees WHERE id=%s AND tenant_id=%s", (employee_id, g.tenant_id))
        emp = cursor.fetchone()
        if not emp:
            cursor.close(); conn.close()
            return jsonify({"success": False, "message": "Employee not found"}), 404

        emp_name = f"{emp['first_name']} {emp['last_name']}".strip()
        event_time = application_now()
        today = event_time.date().isoformat()
        today_holiday = get_company_holiday(today)
        if today_holiday:
            cursor.close(); conn.close()
            return jsonify({
                "success": False,
                "message": f"{today_holiday['name']} is a company holiday. Check-in is not required.",
                "isCompanyHoliday": True,
                "holiday": today_holiday,
            }), 400

        # Count today's sessions for this employee
        cursor.execute("""
            SELECT COUNT(*) AS cnt FROM employee_checkins
            WHERE employee_id=%s AND tenant_id=%s AND DATE(checkin_time)=%s
        """, (employee_id, g.tenant_id, today))
        cnt = cursor.fetchone()['cnt']

        if cnt >= MAX_SESSIONS_PER_DAY:
            cursor.close(); conn.close()
            return jsonify({
                "success": False,
                "message": f"Maximum {MAX_SESSIONS_PER_DAY} check-in sessions reached for today.",
                "maxSessionsReached": True
            }), 400

        # Check if the latest session has no checkout yet (employee is currently checked-in)
        cursor.execute("""
            SELECT id, checkout_time FROM employee_checkins
            WHERE employee_id=%s AND tenant_id=%s AND DATE(checkin_time)=%s
            ORDER BY session_number DESC LIMIT 1
        """, (employee_id, g.tenant_id, today))
        latest = cursor.fetchone()

        if latest and latest['checkout_time'] is None:
            cursor.close(); conn.close()
            return jsonify({
                "success": False,
                "message": "You are currently checked in. Please check out first.",
                "alreadyCheckedIn": True
            }), 400

        session_number = cnt + 1  # 1, 2, or 3

        cursor.execute("""
            INSERT INTO employee_checkins
            (tenant_id, employee_id, latitude, longitude, status, checkin_time, session_number, checkout_time, distance, work_mode)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, %s, %s)
        """, (g.tenant_id, employee_id, latitude, longitude, initial_status, event_time, session_number, distance, work_mode))
        checkin_id = cursor.lastrowid

        if work_mode == 'WFH':
            cursor.execute(
                "SELECT id FROM attendance WHERE tenant_id=%s AND employee_id=%s AND date=%s ORDER BY id LIMIT 1",
                (g.tenant_id, employee_id, today)
            )
            attendance_record = cursor.fetchone()
            if attendance_record:
                cursor.execute("""
                    UPDATE attendance
                    SET check_in_time = COALESCE(check_in_time, %s),
                        status = 'WFH',
                        remarks = 'Work From Home session'
                    WHERE id=%s AND tenant_id=%s
                """, (event_time, attendance_record['id'], g.tenant_id))
            else:
                cursor.execute("""
                    INSERT INTO attendance
                    (tenant_id, employee_id, date, check_in_time, total_hours, status, remarks)
                    VALUES (%s, %s, %s, %s, 0, 'WFH', 'Work From Home session')
                """, (g.tenant_id, employee_id, today, event_time))

        conn.commit()

        cursor.execute("SELECT * FROM employee_checkins WHERE id=%s AND tenant_id=%s", (checkin_id, g.tenant_id))
        new_checkin = serialize_row(cursor.fetchone())

        cursor.close(); conn.close()

        return jsonify({
            "success": True,
            "message": f"Check-In Session {session_number} Successful",
            "data": new_checkin,
            "employeeName": emp_name,
            "sessionNumber": session_number,
            "sessionsRemaining": MAX_SESSIONS_PER_DAY - session_number,
            "distanceFromOffice": round(float(distance), 2),
            "workMode": work_mode
        }), 201

    except Exception as e:
        print(f"Error in create_checkin: {e}")
        return jsonify({
            "success": False,
            "message": f"Could not start the WFH session: {str(e)}"
        }), 500


# ============================================================
# POST /api/checkout  — Record checkout time for active session
# ============================================================
@checkin_bp.route('/checkout', methods=['POST'])
def create_checkout():
    """Record checkout time for the employee's current active session"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request format"}), 400

        requested_employee_id = data.get('employee_id')
        employee_id = requested_employee_id if has_permission('employee.read') else getattr(g, 'employee_id', None)
        latitude    = data.get('latitude')
        longitude   = data.get('longitude')

        if not employee_id:
            return jsonify({"success": False, "message": "employee_id is required for checkout"}), 400
        if requested_employee_id and not can_access_employee(requested_employee_id):
            return jsonify({"success": False, "message": "Employee not found"}), 404

        conn = get_db_connection()
        if not conn:
            return jsonify({"error": "Database error"}), 500
        cursor = conn.cursor(dictionary=True)
        ensure_wfh_schema(cursor, conn)

        event_time = application_now()
        today = event_time.date().isoformat()

        # Find the active session (checked-in but not yet checked-out)
        cursor.execute("""
            SELECT id, session_number, work_mode FROM employee_checkins
            WHERE employee_id=%s AND tenant_id=%s AND DATE(checkin_time)=%s AND checkout_time IS NULL
            ORDER BY session_number DESC LIMIT 1
        """, (employee_id, g.tenant_id, today))
        active = cursor.fetchone()

        if not active:
            cursor.close(); conn.close()
            return jsonify({
                "success": False,
                "message": "No active check-in session found. Please check in first.",
                "notCheckedIn": True
            }), 400

        if active.get('work_mode') != 'WFH':
            if latitude is None or longitude is None:
                cursor.close(); conn.close()
                return jsonify({"success": False, "message": "Location is required for office checkout"}), 400

            accuracy = data.get('accuracy', 0)
            OFFICE_LAT, OFFICE_LNG = get_office_coordinates()
            ALLOWED_RADIUS_METERS = get_allowed_radius()
            distance = calculate_distance(latitude, longitude, OFFICE_LAT, OFFICE_LNG)
            effective_radius = ALLOWED_RADIUS_METERS + accuracy

            if not get_bypass_geofencing() and distance > effective_radius:
                cursor.close(); conn.close()
                return jsonify({
                    "success": False,
                    "message": f"GPS validation failed: You are {round(float(distance), 1)}m away from the office. Please move closer to check out.",
                    "distance": round(float(distance), 1),
                    "allowedRadius": ALLOWED_RADIUS_METERS,
                    "accuracy": accuracy,
                    "effectiveRadius": effective_radius
                }), 400

        # Record checkout time
        cursor.execute("""
            UPDATE employee_checkins
            SET checkout_time = %s, status = 'Checked Out'
            WHERE id=%s AND tenant_id=%s
        """, (event_time, active['id'], g.tenant_id))

        if active.get('work_mode') == 'WFH':
            cursor.execute("""
                SELECT
                    MIN(checkin_time) AS first_checkin,
                    MAX(checkout_time) AS last_checkout,
                    COALESCE(SUM(TIMESTAMPDIFF(SECOND, checkin_time, checkout_time)), 0) / 3600 AS worked_hours
                FROM employee_checkins
                WHERE employee_id=%s AND tenant_id=%s
                  AND DATE(checkin_time) = %s
                  AND checkout_time IS NOT NULL
            """, (employee_id, g.tenant_id, today))
            work_time = cursor.fetchone()
            cursor.execute("""
                UPDATE attendance
                SET check_in_time = COALESCE(check_in_time, %s),
                    check_out_time = %s,
                    total_hours = %s,
                    status = 'WFH',
                    remarks = 'Work From Home - work time recorded'
                WHERE employee_id=%s AND tenant_id=%s AND date=%s
            """, (
                work_time['first_checkin'],
                work_time['last_checkout'],
                work_time['worked_hours'],
                employee_id, g.tenant_id,
                today
            ))

        conn.commit()

        # Count remaining sessions
        cursor.execute("""
            SELECT COUNT(*) AS cnt FROM employee_checkins
            WHERE employee_id=%s AND tenant_id=%s AND DATE(checkin_time)=%s
        """, (employee_id, g.tenant_id, today))
        sessions_used = cursor.fetchone()['cnt']

        cursor.execute("SELECT * FROM employee_checkins WHERE id=%s AND tenant_id=%s", (active['id'], g.tenant_id))
        updated = serialize_row(cursor.fetchone())

        cursor.close(); conn.close()

        sessions_remaining = MAX_SESSIONS_PER_DAY - sessions_used

        return jsonify({
            "success": True,
            "message": f"Checked out from Session {active['session_number']}",
            "data": updated,
            "sessionNumber": active['session_number'],
            "sessionsRemaining": sessions_remaining,
            "workMode": active.get('work_mode', 'Office')
        }), 200

    except Exception as e:
        print(f"Error in create_checkout: {e}")
        return jsonify({"success": False, "message": "Failed to record checkout", "error": str(e)}), 500


# ============================================================
# GET /api/checkin/today/<employee_id>  — All today's sessions
# ============================================================
@checkin_bp.route('/checkin/today/<int:employee_id>', methods=['GET'])
def get_today_checkin(employee_id):
    """Get today's check-in sessions for an employee (up to 3)"""
    try:
        if not can_access_employee(employee_id):
            return jsonify({"success": False, "message": "Not found"}), 404
        conn = get_db_connection()
        if not conn:
            return jsonify({"error": "Database error"}), 500
        cursor = conn.cursor(dictionary=True)
        ensure_wfh_schema(cursor, conn)

        today = application_date()
        cursor.execute("""
            SELECT * FROM employee_checkins
            WHERE employee_id=%s AND tenant_id=%s AND DATE(checkin_time)=%s
            ORDER BY session_number ASC
        """, (employee_id, g.tenant_id, today))

        rows = [serialize_row(r) for r in cursor.fetchall()]
        cursor.close(); conn.close()

        # Is currently checked in = latest session has no checkout
        currently_checked_in = bool(rows) and rows[-1]['checkout_time'] is None
        sessions_used = len(rows)
        sessions_remaining = MAX_SESSIONS_PER_DAY - sessions_used

        return jsonify({
            "success": True,
            "checkedIn": currently_checked_in,
            "sessions": rows,
            "sessionsUsed": sessions_used,
            "sessionsRemaining": sessions_remaining,
            # Keep backward-compat: expose the latest session as 'data'
            "data": rows[-1] if rows else None
        }), 200

    except Exception as e:
        print(f"Error in get_today_checkin: {e}")
        return jsonify({"success": False, "message": "Failed to fetch today's check-in status", "error": str(e)}), 500


# ============================================================
# GET /api/checkin/recent  — Recent check-ins dashboard
# ============================================================
@checkin_bp.route('/checkin/recent', methods=['GET'])
@require_permission("reports.read")
def get_recent_checkins():
    """Get recent check-ins for the admin dashboard"""
    try:
        conn = get_db_connection()
        if not conn:
            return jsonify({"error": "Database error"}), 500
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                CONCAT(e.first_name, ' ', e.last_name) AS employee_name,
                e.id AS employee_id,
                ec.checkin_time,
                ec.checkout_time,
                ec.session_number,
                ec.latitude,
                ec.longitude,
                ec.work_mode,
                ec.status
            FROM employee_checkins ec
            JOIN employees e ON e.id=ec.employee_id AND e.tenant_id=ec.tenant_id
            WHERE DATE(ec.checkin_time)=%s AND ec.tenant_id=%s
            ORDER BY ec.checkin_time DESC
            LIMIT 20
        """, (application_date(), g.tenant_id))

        results = [serialize_row(r) for r in cursor.fetchall()]
        conn.close()

        return jsonify({"success": True, "count": len(results), "data": results}), 200

    except Exception as e:
        print(f"Error in get_recent_checkins: {e}")
        return jsonify({"success": False, "message": "Failed to fetch recent check-ins", "error": str(e)}), 500


# ============================================================
# GET /api/checkin/admin/checkins  — Admin: all records grouped
# ============================================================
@checkin_bp.route('/checkin/admin/checkins', methods=['GET'])
@require_permission("reports.read")
def get_all_checkins():
    """Get all check-in records for admin — sessions grouped per employee per day"""
    try:
        conn = get_db_connection()
        if not conn:
            return jsonify({"error": "Database error"}), 500
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                CONCAT(e.first_name, ' ', e.last_name) AS employee_name,
                e.id AS employee_id,
                ec.id AS checkin_id,
                ec.checkin_time,
                ec.checkout_time,
                ec.session_number,
                ec.latitude,
                ec.longitude,
                ec.work_mode,
                ec.status
            FROM employee_checkins ec
            JOIN employees e ON e.id=ec.employee_id AND e.tenant_id=ec.tenant_id
            WHERE ec.tenant_id=%s
            ORDER BY ec.checkin_time DESC
        """, (g.tenant_id,))

        rows = [serialize_row(r) for r in cursor.fetchall()]
        conn.close()

        # Group by employee_id + date so the admin can see all sessions together
        from collections import defaultdict
        grouped = defaultdict(list)
        for row in rows:
            date_str = row['checkin_time'][:10] if row['checkin_time'] else 'unknown'
            key = f"{row['employee_id']}_{date_str}"
            grouped[key].append(row)

        # Build a flat list sorted most recent first, sessions 1→3 inside each group
        result_groups = []
        for key, sessions in grouped.items():
            sessions_sorted = sorted(sessions, key=lambda x: x['session_number'])
            result_groups.append({
                "employee_id": sessions_sorted[0]['employee_id'],
                "employee_name": sessions_sorted[0]['employee_name'],
                "date": key.split('_')[1],
                "sessions": sessions_sorted,
                "sessions_count": len(sessions_sorted),
            })

        # Sort groups by most recent checkin_time
        result_groups.sort(key=lambda g: g.get('sessions', [{}])[0].get('checkin_time', ''), reverse=True)

        return jsonify({
            "success": True,
            "count": len(rows),
            "data": rows,           # flat list (backward compat)
            "grouped": result_groups  # new grouped view
        }), 200

    except Exception as e:
        print(f"Error in get_all_checkins: {e}")
        return jsonify({"success": False, "message": "Failed to fetch check-in records", "error": str(e)}), 500


# ============================================================
# PUT /api/checkin/admin/approve/<checkin_id> — Approve/Reject
# ============================================================
@checkin_bp.route('/checkin/admin/approve/<int:checkin_id>', methods=['PUT'])
@require_permission("employee.update")
def approve_checkin(checkin_id):
    """Approve or Reject a check-in record (Admin)"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request format"}), 400

        status = data.get('status')
        if status not in ['Approved', 'Rejected']:
            return jsonify({"success": False, "message": "Status must be 'Approved' or 'Rejected'"}), 400

        conn = get_db_connection()
        if not conn:
            return jsonify({"error": "Database error"}), 500
        cursor = conn.cursor(dictionary=True)

        final_status = 'Checked In' if status == 'Approved' else 'Rejected'
        cursor.execute("UPDATE employee_checkins SET status=%s WHERE id=%s AND tenant_id=%s", (final_status, checkin_id, g.tenant_id))
        conn.commit()
        affected = cursor.rowcount

        cursor.close(); conn.close()

        if affected == 0:
            return jsonify({"success": False, "message": "Check-in record not found"}), 404

        return jsonify({"success": True, "message": f"Check-in {status.lower()} successfully"}), 200

    except Exception as e:
        print(f"Error in approve_checkin: {e}")
        return jsonify({"success": False, "message": "Failed to update check-in status", "error": str(e)}), 500
