from authorization import require_permission
from flask import Blueprint, jsonify, request, g
import logging
import pymysql
from config import Config
from company_holidays import get_company_holiday
from datetime import datetime, timedelta
from routes.content_attachments import attachment_response, remove_upload, save_upload, validate_upload
from services.audit_service import write_audit

notifications_bp = Blueprint('notifications', __name__)

def get_db_connection():
    return pymysql.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        port=Config.DB_PORT,
        cursorclass=pymysql.cursors.DictCursor
    )


def serialize_dates(obj):
    """Recursively convert date/datetime objects to ISO strings."""
    if isinstance(obj, dict):
        return {k: serialize_dates(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [serialize_dates(i) for i in obj]
    if isinstance(obj, (datetime,)):
        return obj.isoformat()
    return obj


@notifications_bp.route('', methods=['GET'])
@notifications_bp.route('/', methods=['GET'])
@require_permission("reports.read")
def get_admin_notifications():
    """
    Generate real, live notifications from actual DB data:
    - Pending leave requests
    - Pending resignation requests
    - Employees added in the last 7 days
    - Pending payroll records for the current month
    - Employees with missing attendance (not checked in today)
    
    Accessible by both Admin and Employee roles (employees will only see
    a limited set relevant to them in future; for now all authenticated users
    can hit this to avoid the 403 fallback to dummy data).
    """
    conn = get_db_connection()
    notifications = []
    try:
        with conn.cursor() as cursor:
            today = datetime.today()
            today_str = today.strftime('%Y-%m-%d')
            current_month = today.strftime('%Y-%m')

            # ── 1. Pending Leave Requests ────────────────────────────────────
            cursor.execute("""
                SELECT l.id, l.employee_id, l.leave_type, l.start_date, l.end_date,
                       l.total_days, l.created_at,
                       CONCAT(e.first_name, ' ', e.last_name) AS employee_name,
                       e.designation
                FROM leave_requests l
                JOIN employees e ON l.employee_id=e.id AND l.tenant_id=e.tenant_id
                WHERE l.status='Pending' AND l.tenant_id=%s
                ORDER BY l.created_at DESC
                LIMIT 10
            """, (g.tenant_id,))
            pending_leaves = cursor.fetchall()
            for leave in pending_leaves:
                days = leave.get('total_days', 1)
                start = leave['start_date']
                end = leave['end_date']
                start_str = start.strftime('%b %d') if hasattr(start, 'strftime') else str(start)
                end_str = end.strftime('%b %d') if hasattr(end, 'strftime') else str(end)
                created = leave['created_at']
                notifications.append({
                    "id": f"leave_{leave['id']}",
                    "type": "Leave",
                    "title": "Leave Request Needs Approval",
                    "message": (
                        f"{leave['employee_name']} ({leave.get('designation') or 'Employee'}) has applied for "
                        f"{days} day(s) of {leave.get('leave_type') or 'Leave'} from {start_str}–{end_str}. "
                        f"Please review and approve or reject."
                    ),
                    "reference_id": leave['id'],
                    "is_read": False,
                    "created_at": created.isoformat() if hasattr(created, 'isoformat') else str(created),
                    "color": "text-amber-600 bg-amber-100",
                })

            # ── 2. Pending Resignation Requests ──────────────────────────────
            cursor.execute("""
                SELECT r.id, r.employee_id, r.reason, r.applied_date, r.created_at,
                       CONCAT(e.first_name, ' ', e.last_name) AS employee_name,
                       e.designation, e.department
                FROM resignation_requests r
                JOIN employees e ON r.employee_id=e.id AND r.tenant_id=e.tenant_id
                WHERE r.status='Pending' AND r.tenant_id=%s
                ORDER BY r.created_at DESC
                LIMIT 10
            """, (g.tenant_id,))
            pending_resignations = cursor.fetchall()
            for resignation in pending_resignations:
                created = resignation.get('created_at') or resignation.get('applied_date')
                reason = str(resignation.get('reason') or '').strip()
                reason_preview = f" Reason: {reason[:140]}{'…' if len(reason) > 140 else ''}" if reason else ""
                notifications.append({
                    "id": f"resignation_{resignation['id']}",
                    "type": "Resignation",
                    "title": "Resignation Request Needs Review",
                    "message": (
                        f"{resignation['employee_name']} "
                        f"({resignation.get('designation') or resignation.get('department') or 'Employee'}) "
                        f"submitted a resignation request.{reason_preview}"
                    ),
                    "reference_id": resignation['id'],
                    "is_read": False,
                    "created_at": created.isoformat() if hasattr(created, 'isoformat') else str(created),
                    "color": "text-red-600 bg-red-100",
                })

            # ── 3. New Employees (last 7 days) ───────────────────────────────
            week_ago = (today - timedelta(days=7)).strftime('%Y-%m-%d')
            cursor.execute("""
                SELECT id, first_name, last_name, designation, department, joining_date
                FROM employees
                WHERE joining_date >= %s AND tenant_id=%s
                ORDER BY joining_date DESC
                LIMIT 5
            """, (week_ago, g.tenant_id))
            new_employees = cursor.fetchall()
            for emp in new_employees:
                jd = emp['joining_date']
                jd_str = jd.strftime('%b %d, %Y') if hasattr(jd, 'strftime') else str(jd)
                notifications.append({
                    "id": f"emp_{emp['id']}",
                    "type": "Employee",
                    "title": "New Employee Profile Created",
                    "message": (
                        f"{emp['first_name']} {emp['last_name']} ({emp.get('designation') or 'Employee'}) "
                        f"joined the {emp.get('department') or 'team'} on {jd_str}. "
                        f"Review their profile to assign reporting manager."
                    ),
                    "reference_id": emp['id'],
                    "is_read": False,
                    "created_at": jd.isoformat() if hasattr(jd, 'isoformat') else str(jd),
                    "color": "text-blue-600 bg-blue-100",
                })

            # ── 4. Pending Payroll (current month) ───────────────────────────
            cursor.execute("""
                SELECT COUNT(*) AS pending_count, SUM(net_salary) AS total_pending
                FROM payroll
                WHERE month=%s AND status='Pending' AND tenant_id=%s
            """, (current_month, g.tenant_id))
            payroll_row = cursor.fetchone()
            pending_count = payroll_row['pending_count'] if payroll_row else 0
            total_pending = float(payroll_row['total_pending'] or 0) if payroll_row else 0

            if pending_count and pending_count > 0:
                month_label = today.strftime('%B %Y')
                notifications.append({
                    "id": f"payroll_{current_month}",
                    "type": "Payroll",
                    "title": f"{month_label} Payroll Pending",
                    "message": (
                        f"{pending_count} employee salary record(s) for {month_label} are still Pending. "
                        f"Total pending payout: ₹{total_pending:,.0f}. "
                        f"Please process payments to ensure on-time salary disbursement."
                    ),
                    "reference_id": 0,
                    "is_read": False,
                    "created_at": datetime.today().isoformat(),
                    "color": "text-emerald-600 bg-emerald-100",
                })

            # ── 5. Missing Attendance (employees not checked in today) ────────
            missing_count = 0
            if not get_company_holiday(today_str):
                cursor.execute("""
                    SELECT COUNT(*) AS missing
                    FROM employees e
                    WHERE e.status='Active' AND e.tenant_id=%s
                    AND e.id NOT IN (
                        SELECT employee_id FROM attendance WHERE date=%s AND tenant_id=%s
                    )
                    AND e.id NOT IN (
                        SELECT tm.employee_id FROM tenant_memberships tm WHERE tm.tenant_id=%s AND tm.role IN ('COMPANY_ADMIN','HR_ADMIN','PLATFORM_SUPER_ADMIN')
                    )
                """, (g.tenant_id, today_str, g.tenant_id, g.tenant_id))
                missing_row = cursor.fetchone()
                missing_count = missing_row['missing'] if missing_row else 0

            if missing_count and missing_count > 0:
                notifications.append({
                    "id": f"attendance_{today_str}",
                    "type": "Attendance",
                    "title": "Attendance Issue Detected",
                    "message": (
                        f"{missing_count} employee(s) have not checked in today ({today.strftime('%d %b %Y')}). "
                        f"Their attendance records may need to be marked manually."
                    ),
                    "reference_id": 0,
                    "is_read": False,
                    "created_at": datetime.today().isoformat(),
                    "color": "text-orange-600 bg-orange-100",
                })

            # ── 5b. Pending Work Requests (WFH / Out of Office / Permission) ──
            try:
                cursor.execute("""
                    SELECT w.id, w.request_type, w.start_date, w.duration_hours, w.created_at,
                           CONCAT(e.first_name, ' ', e.last_name) AS employee_name
                    FROM work_requests w
                    JOIN employees e ON e.id=w.employee_id AND e.tenant_id=w.tenant_id
                    WHERE w.tenant_id=%s AND w.status='Pending'
                    ORDER BY w.created_at DESC LIMIT 10
                """, (g.tenant_id,))
                for w in cursor.fetchall():
                    kind = w['request_type']
                    if kind == 'Permission':
                        kind = f"{int(w['duration_hours'] or 0)}-hour permission"
                    on = w['start_date'].strftime('%d %b') if hasattr(w['start_date'], 'strftime') else str(w['start_date'])
                    notifications.append({
                        "id": f"workreq_{w['id']}",
                        "type": "WorkRequest",
                        "title": "Permission Request Needs Approval",
                        "message": f"{w['employee_name']} requested {kind} for {on}. Please review.",
                        "reference_id": w['id'],
                        "is_read": False,
                        "created_at": w['created_at'].isoformat() if hasattr(w['created_at'], 'isoformat') else str(w['created_at']),
                        "color": "text-violet-600 bg-violet-100",
                    })
            except Exception:
                logging.getLogger(__name__).exception('work_request_notifications_failed')

            # ── 6. Upcoming Family Birthdays / Anniversaries (next 30 days) ──
            try:
                cursor.execute("""
                    SELECT
                        fm.id,
                        fm.employee_id,
                        fm.name            AS member_name,
                        fm.relationship,
                        fm.date_of_birth,
                        fm.anniversary_date,
                        CONCAT(e.first_name, ' ', e.last_name) AS employee_name
                    FROM employee_family_members fm
                    JOIN employees e ON e.id = fm.employee_id AND e.tenant_id = fm.tenant_id
                    WHERE fm.tenant_id = %s
                      AND (fm.date_of_birth IS NOT NULL OR fm.anniversary_date IS NOT NULL)
                """, (g.tenant_id,))
                family_rows = cursor.fetchall()
                from datetime import date as _date
                _today = today.date() if hasattr(today, 'date') else today
                _horizon = _today + timedelta(days=30)
                for row in family_rows:
                    for event_type, date_field in (('Birthday', 'date_of_birth'), ('Anniversary', 'anniversary_date')):
                        raw = row.get(date_field)
                        if not raw:
                            continue
                        try:
                            this_year = raw.replace(year=_today.year)
                        except ValueError:
                            continue
                        if this_year < _today:
                            try:
                                this_year = raw.replace(year=_today.year + 1)
                            except ValueError:
                                continue
                        if this_year > _horizon:
                            continue
                        days_until = (this_year - _today).days
                        date_label = this_year.strftime('%d %b')
                        title = f"Upcoming {event_type}"
                        message = (
                            f"In the upcoming month, {row['employee_name']}'s "
                            f"{row['member_name']} ({row['relationship']}) has a "
                            f"{event_type} on {date_label}."
                        )
                        notifications.append({
                            "id": f"family_{event_type.lower()}_{row['id']}_{this_year.year}",
                            "type": "FamilyEvent",
                            "title": title,
                            "message": message,
                            "reference_id": row['employee_id'],
                            "is_read": False,
                            "created_at": datetime.today().isoformat(),
                            "color": "text-pink-600 bg-pink-100",
                            "days_until": days_until,
                        })
            except Exception:
                logging.getLogger(__name__).exception('family_notifications_failed')

        notifications.sort(key=lambda n: n.get("created_at") or "", reverse=True)

        return jsonify({
            "success": True,
            "data": notifications,
            "count": len(notifications),
            "unread": sum(1 for n in notifications if not n["is_read"])
        }), 200

    except Exception:
        logging.getLogger(__name__).exception('notifications_failed')
        return jsonify({"success": False, "message": "Notifications are temporarily unavailable.", "data": []}), 500
    finally:
        conn.close()


@notifications_bp.route('/unread-count', methods=['GET'])
@require_permission("reports.read")
def get_unread_count():
    """Return live actionable admin notification count."""
    conn = get_db_connection()
    try:
        count = 0
        with conn.cursor() as cursor:
            today = datetime.today()
            today_str = today.strftime('%Y-%m-%d')
            current_month = today.strftime('%Y-%m')

            cursor.execute("SELECT COUNT(*) AS c FROM leave_requests WHERE tenant_id=%s AND status='Pending'", (g.tenant_id,))
            count += cursor.fetchone()['c']

            cursor.execute("SELECT COUNT(*) AS c FROM resignation_requests WHERE tenant_id=%s AND status='Pending'", (g.tenant_id,))
            count += cursor.fetchone()['c']

            cursor.execute("SELECT COUNT(*) AS c FROM payroll WHERE tenant_id=%s AND month=%s AND status='Pending'", (g.tenant_id, current_month))
            row = cursor.fetchone()
            if row and row['c'] > 0:
                count += 1  # Payroll notification counts as 1

            if not get_company_holiday(today_str):
                cursor.execute("""
                    SELECT COUNT(*) AS c FROM employees e
                    WHERE e.status='Active' AND e.tenant_id=%s
                    AND e.id NOT IN (SELECT employee_id FROM attendance WHERE date=%s AND tenant_id=%s)
                    AND e.id NOT IN (SELECT employee_id FROM tenant_memberships WHERE tenant_id=%s AND role IN ('COMPANY_ADMIN','HR_ADMIN','PLATFORM_SUPER_ADMIN'))
                """, (g.tenant_id, today_str, g.tenant_id, g.tenant_id))
                row = cursor.fetchone()
                if row and row['c'] > 0:
                    count += 1  # Attendance notification counts as 1

            try:
                cursor.execute("SELECT COUNT(*) AS c FROM work_requests WHERE tenant_id=%s AND status='Pending'", (g.tenant_id,))
                count += cursor.fetchone()['c']
            except Exception:
                logging.getLogger(__name__).exception('work_request_unread_failed')

            # ── Family birthdays/anniversaries in the next 30 days ────────────
            try:
                cursor.execute("""
                    SELECT fm.id, fm.date_of_birth, fm.anniversary_date
                    FROM employee_family_members fm
                    WHERE fm.tenant_id = %s
                      AND (fm.date_of_birth IS NOT NULL OR fm.anniversary_date IS NOT NULL)
                """, (g.tenant_id,))
                family_rows = cursor.fetchall()
                _today = today.date() if hasattr(today, 'date') else today
                _horizon = _today + timedelta(days=30)
                for row in family_rows:
                    for date_field in ('date_of_birth', 'anniversary_date'):
                        raw = row.get(date_field)
                        if not raw:
                            continue
                        try:
                            this_year = raw.replace(year=_today.year)
                        except ValueError:
                            continue
                        if this_year < _today:
                            try:
                                this_year = raw.replace(year=_today.year + 1)
                            except ValueError:
                                continue
                        if _today <= this_year <= _horizon:
                            count += 1
            except Exception:
                logging.getLogger(__name__).exception('family_unread_count_failed')

        return jsonify({"success": True, "data": count}), 200
    except Exception:
        logging.getLogger(__name__).exception('attendance_notification_failed')
        return jsonify({"success": False, "message": "Notification count is temporarily unavailable."}), 500
    finally:
        conn.close()


@notifications_bp.route('/birthdays', methods=['GET'])
@require_permission('notifications.read')
def get_coworker_birthdays():
    """Co-worker birthday reminders for every employee (next 30 days, own birthday excluded)."""
    from routes.family import upcoming_coworker_birthdays
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            people = upcoming_coworker_birthdays(cursor, g.tenant_id, getattr(g, 'employee_id', None))
        now = datetime.now().isoformat()
        data = []
        for p in people:
            d = p['days_until']
            when = f"{p['event_date'].day} {p['event_date'].strftime('%B')}"
            if d == 0:
                title = f"🎂 It's {p['first_name']}'s birthday today!"
                message = f"Your co-worker {p['name']} is celebrating {p['possessive']} birthday today. Don't forget to wish!"
                countdown = "Today"
            else:
                title = f"Upcoming birthday: {p['first_name']}"
                message = (f"Your co-worker {p['name']} is going to celebrate {p['possessive']} birthday on {when}, "
                           f"{d} day{'s' if d != 1 else ''} to go.")
                countdown = "Tomorrow" if d == 1 else f"{d} days to go"
            data.append({
                'id': f"birthday_{p['employee_id']}_{p['event_date'].year}",
                'type': 'Birthday',
                'title': title,
                'message': message,
                'reference_id': 0,
                'is_read': False,
                'created_at': now,
                'color': 'text-pink-600 bg-pink-100',
                'days_until': d,
                'countdown': countdown,
            })
        return jsonify({'success': True, 'data': data, 'count': len(data)}), 200
    except Exception:
        logging.getLogger(__name__).exception('coworker_birthdays_failed')
        return jsonify({'success': False, 'message': 'Birthday reminders are temporarily unavailable.', 'data': []}), 500
    finally:
        conn.close()


@notifications_bp.route('/<string:notif_id>/read', methods=['PUT'])
@require_permission("reports.read")
def mark_as_read(notif_id):
    """
    Mark a notification as read (client-side state only since notifications are
    dynamically generated from real data; just return success).
    """
    return jsonify({"success": True}), 200


@notifications_bp.route('/announcements', methods=['GET'])
@require_permission('notifications.read')
def get_announcements():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            can_manage = 'announcements.manage' in getattr(g, 'permissions', ()) or '*' in getattr(g, 'permissions', ())
            query = "SELECT * FROM announcements WHERE tenant_id=%s"
            if not can_manage:
                query += " AND status='Published'"
            cursor.execute(query + " ORDER BY COALESCE(published_at,created_at) DESC LIMIT 20", (g.tenant_id,))
            data = cursor.fetchall()
            return jsonify({"success": True, "data": serialize_dates(data)}), 200
    except Exception:
        logging.getLogger(__name__).exception('announcements_fetch_failed')
        return jsonify({"success": False, "message": "Announcements are temporarily unavailable."}), 500
    finally:
        conn.close()


def _announcement_body(data):
    data = data or {}
    title = str(data.get('title', '')).strip(); message = str(data.get('message', '')).strip()
    urgency = str(data.get('urgency', 'info')).strip().lower()
    if not title or len(title) > 255 or not message or len(message) > 20000 or urgency not in ('info', 'warning', 'urgent'):
        return None
    return title, message, urgency


@notifications_bp.route('/announcements', methods=['POST'])
@require_permission('announcements.manage')
def create_announcement():
    body = _announcement_body(request.get_json(silent=True))
    if not body: return jsonify(success=False, message='Title, message and valid urgency are required.'), 400
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("INSERT INTO announcements (tenant_id,title,message,urgency,status) VALUES (%s,%s,%s,%s,'Draft')", (g.tenant_id,*body))
            announcement_id = cursor.lastrowid
        conn.commit()
        return jsonify(success=True, data={'id':announcement_id, 'status':'Draft'}), 201
    except Exception:
        conn.rollback(); raise
    finally: conn.close()


@notifications_bp.route('/announcements/<int:announcement_id>', methods=['PUT'])
@require_permission('announcements.manage')
def update_announcement(announcement_id):
    body = _announcement_body(request.get_json(silent=True))
    if not body: return jsonify(success=False, message='Title, message and valid urgency are required.'), 400
    conn=get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("UPDATE announcements SET title=%s,message=%s,urgency=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", (*body,announcement_id,g.tenant_id))
            if not cursor.rowcount:return jsonify(success=False,message='Not found'),404
        conn.commit();return jsonify(success=True)
    except Exception:
        conn.rollback();raise
    finally:conn.close()


@notifications_bp.route('/announcements/<int:announcement_id>', methods=['DELETE'])
@require_permission('announcements.manage')
def delete_announcement(announcement_id):
    conn=get_db_connection(); cursor=conn.cursor(); removed=None
    try:
        cursor.execute("SELECT attachment_path FROM announcements WHERE id=%s AND tenant_id=%s FOR UPDATE", (announcement_id, g.tenant_id)); item=cursor.fetchone()
        if not item: return jsonify(success=False, message='Not found'), 404
        cursor.execute("DELETE FROM announcements WHERE id=%s AND tenant_id=%s", (announcement_id, g.tenant_id))
        conn.commit(); removed=item['attachment_path']; write_audit('announcement.delete', 'announcement', announcement_id)
        return jsonify(success=True)
    except Exception:
        conn.rollback(); raise
    finally:
        remove_upload(removed); cursor.close(); conn.close()


@notifications_bp.route('/announcements/<int:announcement_id>/published', methods=['PUT'])
@require_permission('announcements.manage')
def publish_announcement(announcement_id):
    published=(request.get_json(silent=True) or {}).get('published')
    if type(published) is not bool:return jsonify(success=False,message='published must be boolean.'),400
    conn=get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("UPDATE announcements SET status=%s,published_at=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", ('Published' if published else 'Draft', datetime.now() if published else None, announcement_id,g.tenant_id))
            if not cursor.rowcount:return jsonify(success=False,message='Not found'),404
        conn.commit();return jsonify(success=True)
    except Exception:
        conn.rollback();raise
    finally:conn.close()


@notifications_bp.route('/announcements/<int:announcement_id>/attachment', methods=['POST'])
@require_permission('announcements.manage')
def upload_announcement_attachment(announcement_id):
    validated, response, status = validate_upload(request.files.get('file'))
    if response: return response, status
    name, extension, size = validated; conn = get_db_connection(); cursor = conn.cursor(); stored = None
    try:
        cursor.execute("SELECT attachment_path FROM announcements WHERE id=%s AND tenant_id=%s FOR UPDATE", (announcement_id, g.tenant_id)); current = cursor.fetchone()
        if not current: return jsonify(success=False, message='Not found'), 404
        stored = save_upload(request.files['file'], extension)
        cursor.execute("UPDATE announcements SET attachment_name=%s,attachment_path=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", (name, stored, announcement_id, g.tenant_id))
        conn.commit(); remove_upload(current['attachment_path']); write_audit('announcement.attachment.upload', 'announcement', announcement_id, metadata={'size': size})
        return jsonify(success=True, data={'attachment_name': name})
    except Exception:
        conn.rollback(); remove_upload(stored); raise
    finally:
        cursor.close(); conn.close()


@notifications_bp.route('/announcements/<int:announcement_id>/attachment', methods=['GET'])
@require_permission('notifications.read')
def view_announcement_attachment(announcement_id):
    can_manage = 'announcements.manage' in getattr(g, 'permissions', ()) or '*' in getattr(g, 'permissions', ())
    conn = get_db_connection(); cursor = conn.cursor()
    try:
        query = "SELECT attachment_name,attachment_path FROM announcements WHERE id=%s AND tenant_id=%s"
        if not can_manage: query += " AND status='Published'"
        cursor.execute(query, (announcement_id, g.tenant_id)); item = cursor.fetchone()
        if not item: return jsonify(success=False, message='Not found'), 404
        write_audit('announcement.attachment.view', 'announcement', announcement_id)
        return attachment_response(item['attachment_path'], item['attachment_name'])
    finally:
        cursor.close(); conn.close()


@notifications_bp.route('/announcements/<int:announcement_id>/attachment', methods=['DELETE'])
@require_permission('announcements.manage')
def delete_announcement_attachment(announcement_id):
    conn = get_db_connection(); cursor = conn.cursor(); removed = None
    try:
        cursor.execute("SELECT attachment_path,attachment_name FROM announcements WHERE id=%s AND tenant_id=%s FOR UPDATE", (announcement_id, g.tenant_id)); item = cursor.fetchone()
        if not item: return jsonify(success=False, message='Not found'), 404
        if not item['attachment_path']: return jsonify(success=False, message='No attachment to delete'), 404
        cursor.execute("UPDATE announcements SET attachment_path=NULL,attachment_name=NULL,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", (announcement_id, g.tenant_id))
        conn.commit(); removed = item['attachment_path']; write_audit('announcement.attachment.delete', 'announcement', announcement_id)
        return jsonify(success=True, data={'attachment_name': item['attachment_name']})
    except Exception:
        conn.rollback(); raise
    finally:
        if removed: remove_upload(removed)
        cursor.close(); conn.close()


@notifications_bp.route('/events', methods=['GET'])
def get_events():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM events WHERE tenant_id=%s AND event_date>=CURDATE() ORDER BY event_date ASC LIMIT 10", (g.tenant_id,))
            data = cursor.fetchall()
            return jsonify({"success": True, "data": serialize_dates(data)}), 200
    except Exception:
        logging.getLogger(__name__).exception('events_fetch_failed')
        return jsonify({"success": False, "message": "Events are temporarily unavailable."}), 500
    finally:
        conn.close()
