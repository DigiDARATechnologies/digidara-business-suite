from authorization import require_permission
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
import datetime
import logging
from decimal import Decimal
import math
from company_holidays import get_company_holiday
from authorization import can_access_employee, has_permission
from services.attendance_integrity import AttendanceError, approved_full_day_leave, geofence, lock_employee, validate_checkout

checkin_bp = Blueprint('checkin', __name__)
logger = logging.getLogger(__name__)

MAX_SESSIONS_PER_DAY = 3
APP_TIMEZONE = datetime.timezone(datetime.timedelta(hours=5, minutes=30))


def application_now():
    """Return a naive timestamp in the application's India business timezone."""
    return datetime.datetime.now(APP_TIMEZONE).replace(tzinfo=None)


def application_date():
    return application_now().date().isoformat()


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
        distance = Decimal('0')

        initial_status = 'Checked In'

        conn = get_db_connection()
        if not conn:
            return jsonify({"error": "Database error"}), 500
        cursor = conn.cursor(dictionary=True)

        conn.start_transaction()
        emp = lock_employee(cursor, g.tenant_id, employee_id)

        emp_name = f"{emp['first_name']} {emp['last_name']}".strip()
        event_time = application_now()
        today = event_time.date().isoformat()
        today_holiday = get_company_holiday(today)
        if today_holiday:
            conn.rollback()
            cursor.close(); conn.close()
            return jsonify({
                "success": False,
                "message": f"{today_holiday['name']} is a company holiday. Check-in is not required.",
                "isCompanyHoliday": True,
                "holiday": today_holiday,
            }), 400

        if approved_full_day_leave(cursor, g.tenant_id, employee_id, today):
            conn.rollback(); cursor.close(); conn.close()
            return jsonify({"success": False, "message": "Check-in is unavailable during approved full-day leave"}), 409

        if work_mode == 'Office':
            if latitude is None or longitude is None:
                conn.rollback(); cursor.close(); conn.close()
                return jsonify({"success": False, "message": "Location is required for office check-in"}), 400
            try:
                result = geofence(cursor, g.tenant_id, latitude, longitude, accuracy)
                distance = result['distance']
            except AttendanceError as exc:
                conn.rollback(); cursor.close(); conn.close()
                return jsonify({"success": False, "message": str(exc)}), 400

        # A forgotten session from an earlier day must not block today's check-in.
        # Finalize it at the end of its own day before releasing the open-session key.
        cursor.execute("""
            SELECT id, checkin_time, work_mode FROM employee_checkins
            WHERE employee_id=%s AND tenant_id=%s
              AND checkout_time IS NULL AND DATE(checkin_time) < %s
            ORDER BY checkin_time ASC, id ASC
            FOR UPDATE
        """, (employee_id, g.tenant_id, today))
        stale_sessions = cursor.fetchall()
        for stale in stale_sessions:
            stale_checkout = datetime.datetime.combine(
                stale['checkin_time'].date(),
                datetime.time(23, 59, 59),
            )
            cursor.execute("""
                UPDATE employee_checkins
                SET checkout_time=%s, status='Auto Checked Out', open_employee_id=NULL
                WHERE id=%s AND tenant_id=%s
            """, (stale_checkout, stale['id'], g.tenant_id))

            if stale.get('work_mode') == 'WFH':
                stale_date = stale['checkin_time'].date()
                cursor.execute("""
                    SELECT MIN(checkin_time) AS first_checkin,
                           MAX(checkout_time) AS last_checkout,
                           COALESCE(SUM(TIMESTAMPDIFF(SECOND, checkin_time, checkout_time)), 0) / 3600 AS worked_hours
                    FROM employee_checkins
                    WHERE employee_id=%s AND tenant_id=%s
                      AND DATE(checkin_time)=%s AND checkout_time IS NOT NULL
                """, (employee_id, g.tenant_id, stale_date))
                stale_work_time = cursor.fetchone()
                cursor.execute("""
                    UPDATE attendance
                    SET check_out_time=%s, total_hours=%s,
                        status='WFH', remarks='Work From Home - automatic end of day checkout'
                    WHERE employee_id=%s AND tenant_id=%s AND date=%s
                """, (
                    stale_work_time['last_checkout'],
                    stale_work_time['worked_hours'],
                    employee_id, g.tenant_id, stale_date,
                ))

        # Count today's sessions for this employee
        cursor.execute("""
            SELECT COUNT(*) AS cnt FROM employee_checkins
            WHERE employee_id=%s AND tenant_id=%s AND DATE(checkin_time)=%s
        """, (employee_id, g.tenant_id, today))
        cnt = cursor.fetchone()['cnt']

        if cnt >= MAX_SESSIONS_PER_DAY:
            conn.rollback()
            cursor.close(); conn.close()
            return jsonify({
                "success": False,
                "message": f"Maximum {MAX_SESSIONS_PER_DAY} check-in sessions reached for today.",
                "maxSessionsReached": True
            }), 400

        # Check if the latest session has no checkout yet (employee is currently checked-in)
        cursor.execute("""
            SELECT id, checkout_time FROM employee_checkins
            WHERE employee_id=%s AND tenant_id=%s AND checkout_time IS NULL
              AND DATE(checkin_time)=%s
            ORDER BY checkin_time DESC,id DESC LIMIT 1
        """, (employee_id, g.tenant_id, today))
        latest = cursor.fetchone()

        if latest:
            conn.rollback()
            cursor.close(); conn.close()
            return jsonify({
                "success": False,
                "message": "You are currently checked in. Please check out first.",
                "alreadyCheckedIn": True
            }), 400

        session_number = cnt + 1  # 1, 2, or 3

        cursor.execute("""
            INSERT INTO employee_checkins
            (tenant_id, employee_id, open_employee_id, latitude, longitude, status, checkin_time, session_number, checkout_time, distance, work_mode)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NULL, %s, %s)
        """, (g.tenant_id, employee_id, employee_id, latitude, longitude, initial_status, event_time, session_number, distance, work_mode))
        checkin_id = cursor.lastrowid

        attendance_source = 'WFH' if work_mode == 'WFH' else 'GEOFENCE'
        cursor.execute(
            "SELECT id,attendance_source,check_in_time FROM attendance "
            "WHERE tenant_id=%s AND employee_id=%s AND date=%s ORDER BY id LIMIT 1 FOR UPDATE",
            (g.tenant_id, employee_id, today)
        )
        attendance_record = cursor.fetchone()
        attendance_status = 'WFH' if work_mode == 'WFH' else ('Late' if event_time.hour >= 10 else 'Present')
        attendance_remarks = 'Work From Home session' if work_mode == 'WFH' else 'Geofence: Office check-in'
        if attendance_record:
            existing_source = attendance_record.get('attendance_source') or 'MANUAL'
            merged_source = existing_source if existing_source in (attendance_source, 'MIXED') else 'MIXED'
            cursor.execute("""
                UPDATE attendance
                SET check_in_time=CASE
                        WHEN check_in_time IS NULL OR %s < check_in_time THEN %s
                        ELSE check_in_time
                    END,
                    status=%s, remarks=%s, attendance_source=%s
                WHERE id=%s AND tenant_id=%s
            """, (event_time, event_time, attendance_status, attendance_remarks,
                  merged_source, attendance_record['id'], g.tenant_id))
        else:
            cursor.execute("""
                INSERT INTO attendance
                (tenant_id,employee_id,date,check_in_time,total_hours,status,remarks,attendance_source)
                VALUES (%s,%s,%s,%s,0,%s,%s,%s)
            """, (g.tenant_id, employee_id, today, event_time, attendance_status,
                  attendance_remarks, attendance_source))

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

    except AttendanceError as e:
        return jsonify({"success": False, "message": str(e)}), 409
    except Exception:
        try: conn.rollback()
        except Exception: pass
        logger.exception("Failed to create check-in")
        return jsonify({
            "success": False,
            "message": "Could not start the attendance session",
            "code": "CHECKIN_UNAVAILABLE",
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

        conn.start_transaction()
        lock_employee(cursor, g.tenant_id, employee_id, require_active=False)
        event_time = application_now()
        today = event_time.date().isoformat()

        # Find the active session (checked-in but not yet checked-out)
        cursor.execute("""
            SELECT id, session_number, work_mode, checkin_time FROM employee_checkins
            WHERE employee_id=%s AND tenant_id=%s AND checkout_time IS NULL
            ORDER BY checkin_time DESC,id DESC LIMIT 1 FOR UPDATE
        """, (employee_id, g.tenant_id))
        active = cursor.fetchone()

        if not active:
            cursor.execute("""SELECT * FROM employee_checkins WHERE employee_id=%s AND tenant_id=%s
                            AND checkout_time IS NOT NULL ORDER BY checkout_time DESC,id DESC LIMIT 1""", (employee_id,g.tenant_id))
            completed = cursor.fetchone()
            conn.rollback(); cursor.close(); conn.close()
            if completed:
                return jsonify({"success": True, "message": "Session already checked out", "data": serialize_row(completed), "alreadyCheckedOut": True}), 200
            return jsonify({
                "success": False,
                "message": "No active check-in session found. Please check in first.",
                "notCheckedIn": True
            }), 400

        if active.get('work_mode') != 'WFH':
            if latitude is None or longitude is None:
                conn.rollback(); cursor.close(); conn.close()
                return jsonify({"success": False, "message": "Location is required for office checkout"}), 400

            try:
                geofence(cursor, g.tenant_id, latitude, longitude, data.get('accuracy', 0))
            except AttendanceError as exc:
                conn.rollback(); cursor.close(); conn.close()
                return jsonify({"success": False, "message": str(exc)}), 400

        validate_checkout(active['checkin_time'], event_time)

        # Record checkout time
        cursor.execute("""
            UPDATE employee_checkins
            SET checkout_time = %s, status = 'Checked Out', open_employee_id = NULL
            WHERE id=%s AND tenant_id=%s
        """, (event_time, active['id'], g.tenant_id))

        cursor.execute("""
                SELECT
                    MIN(checkin_time) AS first_checkin,
                    MAX(checkout_time) AS last_checkout,
                    COALESCE(SUM(TIMESTAMPDIFF(SECOND, checkin_time, checkout_time)), 0) / 3600 AS worked_hours
                FROM employee_checkins
                WHERE employee_id=%s AND tenant_id=%s
                  AND DATE(checkin_time) = %s
                  AND checkout_time IS NOT NULL
        """, (employee_id, g.tenant_id, active['checkin_time'].date()))
        work_time = cursor.fetchone()
        if active.get('work_mode') == 'WFH':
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
                active['checkin_time'].date()
            ))
        else:
            cursor.execute("""
                UPDATE attendance
                SET check_in_time=COALESCE(check_in_time,%s),
                    check_out_time=%s,
                    total_hours=%s,
                    status=CASE WHEN HOUR(COALESCE(check_in_time,%s)) >= 10 THEN 'Late' ELSE 'Present' END,
                    remarks='Geofence: Office work time recorded'
                WHERE employee_id=%s AND tenant_id=%s AND date=%s
            """, (
                work_time['first_checkin'], work_time['last_checkout'], work_time['worked_hours'],
                work_time['first_checkin'], employee_id, g.tenant_id,
                active['checkin_time'].date()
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

    except AttendanceError as e:
        try: conn.rollback()
        except Exception: pass
        return jsonify({"success": False, "message": str(e)}), 409
    except Exception:
        try: conn.rollback()
        except Exception: pass
        logger.exception("Failed to record checkout")
        return jsonify({
            "success": False,
            "message": "Failed to record checkout",
            "code": "CHECKOUT_UNAVAILABLE",
        }), 500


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

    except Exception:
        logger.exception("Failed to fetch today's check-in status")
        return jsonify({
            "success": False,
            "message": "Failed to fetch today's check-in status",
            "code": "CHECKIN_STATUS_UNAVAILABLE",
        }), 500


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
                e.employee_number,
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

    except Exception:
        logger.exception("Failed to fetch recent check-ins")
        return jsonify({
            "success": False,
            "message": "Failed to fetch recent check-ins",
            "code": "CHECKIN_REPORT_UNAVAILABLE",
        }), 500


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
                e.employee_number,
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
                "employee_number": sessions_sorted[0]['employee_number'],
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

    except Exception:
        logger.exception("Failed to fetch check-in records")
        return jsonify({
            "success": False,
            "message": "Failed to fetch check-in records",
            "code": "CHECKIN_REPORT_UNAVAILABLE",
        }), 500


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

    except Exception:
        logger.exception("Failed to update check-in status")
        return jsonify({
            "success": False,
            "message": "Failed to update check-in status",
            "code": "CHECKIN_UPDATE_UNAVAILABLE",
        }), 500
