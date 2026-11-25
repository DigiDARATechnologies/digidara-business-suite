"""Work requests: 1-3 hour permissions and Out of Office, approved by an admin. (WFH is a working mode, not a request.)"""
import logging
from datetime import datetime, timedelta, date, time

from flask import Blueprint, jsonify, request, g

from authorization import has_permission, require_permission
from db import get_db_connection
from services.audit_service import write_audit, close_safely

work_requests_bp = Blueprint('work_requests', __name__)
_log = logging.getLogger(__name__)

TYPES = ('Out of Office', 'Permission')
PERMISSION_HOURS = (1, 2, 3)
MAX_RANGE_DAYS = 30
_COLUMNS = ('id, employee_id, request_type, start_date, end_date, start_time, end_time, duration_hours, '
            'location, reason, status, admin_remark, decided_at, created_at')


def _ser(row):
    out = {}
    for k, v in row.items():
        if isinstance(v, timedelta):  # MySQL TIME arrives as timedelta
            secs = int(v.total_seconds())
            out[k] = f"{secs // 3600:02d}:{(secs % 3600) // 60:02d}"
        elif isinstance(v, (datetime, date, time)):
            out[k] = v.isoformat()
        elif k == 'duration_hours' and v is not None:
            out[k] = float(v)
        else:
            out[k] = v
    return out


def _parse_date(value, field):
    try:
        return datetime.strptime(str(value)[:10], '%Y-%m-%d').date(), None
    except (TypeError, ValueError):
        return None, f'{field} must use YYYY-MM-DD format'


def _parse_time(value, field):
    try:
        return datetime.strptime(str(value)[:5], '%H:%M').time(), None
    except (TypeError, ValueError):
        return None, f'{field} must use HH:MM format'


def _validate(data):
    """Return (clean, error)."""
    rtype = str(data.get('request_type') or '').strip()
    if rtype not in TYPES:
        return None, 'request_type must be Permission or Out of Office'

    reason = str(data.get('reason') or '').strip()
    if not reason:
        return None, 'A reason is required'
    if len(reason) > 2000:
        return None, 'Reason is too long'

    start, err = _parse_date(data.get('start_date'), 'start_date')
    if err:
        return None, err
    end = start
    if rtype != 'Permission' and data.get('end_date'):
        end, err = _parse_date(data.get('end_date'), 'end_date')
        if err:
            return None, err
    today = datetime.today().date()
    if start < today:
        return None, 'Date cannot be in the past'
    if end < start:
        return None, 'End date cannot be before start date'
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        return None, f'A request can cover at most {MAX_RANGE_DAYS} days'

    clean = {'request_type': rtype, 'start_date': start, 'end_date': end, 'reason': reason,
             'start_time': None, 'end_time': None, 'duration_hours': None, 'location': None}

    if rtype == 'Permission':
        try:
            hours = int(data.get('duration_hours'))
        except (TypeError, ValueError):
            return None, 'Select 1, 2 or 3 hours'
        if hours not in PERMISSION_HOURS:
            return None, 'Permission can be 1, 2 or 3 hours'
        st, err = _parse_time(data.get('start_time'), 'start_time')
        if err:
            return None, err
        end_dt = datetime.combine(start, st) + timedelta(hours=hours)
        if end_dt.date() != start:
            return None, 'Permission must finish on the same day'
        clean.update(start_time=st, end_time=end_dt.time(), duration_hours=hours)
    elif rtype == 'Out of Office':
        loc = str(data.get('location') or '').strip()
        if not loc:
            return None, 'Please say where you will be'
        clean['location'] = loc[:255]
        if data.get('start_time') or data.get('end_time'):
            st, err = _parse_time(data.get('start_time'), 'start_time')
            if err:
                return None, err
            et, err = _parse_time(data.get('end_time'), 'end_time')
            if err:
                return None, err
            if start == end and et <= st:
                return None, 'End time must be after start time'
            clean.update(start_time=st, end_time=et)
    return clean, None


def _overlaps(cursor, employee_id, clean):
    """Active same-type request on overlapping dates (permissions also compare times)."""
    cursor.execute(
        "SELECT id, start_time, end_time FROM work_requests "
        "WHERE tenant_id=%s AND employee_id=%s AND request_type=%s AND status IN ('Pending','Approved') "
        "AND start_date<=%s AND end_date>=%s",
        (g.tenant_id, employee_id, clean['request_type'], clean['end_date'], clean['start_date']),
    )
    for row in cursor.fetchall():
        if clean['request_type'] != 'Permission':
            return True
        def secs(v):
            return int(v.total_seconds()) if isinstance(v, timedelta) else v.hour * 3600 + v.minute * 60
        a0, a1 = secs(row['start_time']), secs(row['end_time'])
        b0, b1 = clean['start_time'].hour * 3600 + clean['start_time'].minute * 60, \
            clean['end_time'].hour * 3600 + clean['end_time'].minute * 60
        if a0 < b1 and b0 < a1:
            return True
    return False


# ── Employee ────────────────────────────────────────────────────────────────

@work_requests_bp.route('', methods=['POST'])
@work_requests_bp.route('/', methods=['POST'])
def create_request():
    if not has_permission('employee.self.update'):
        return jsonify({'success': False, 'message': 'Forbidden'}), 403
    employee_id = getattr(g, 'employee_id', None)
    if not employee_id:
        return jsonify({'success': False, 'message': 'No employee profile is linked to this account.'}), 400

    clean, err = _validate(request.get_json(silent=True) or {})
    if err:
        return jsonify({'success': False, 'message': err}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if _overlaps(cursor, employee_id, clean):
            return jsonify({'success': False, 'message': 'You already have a pending or approved request for this time.'}), 409
        cursor.execute(
            'INSERT INTO work_requests (tenant_id, employee_id, request_type, start_date, end_date, '
            'start_time, end_time, duration_hours, location, reason) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
            (g.tenant_id, employee_id, clean['request_type'], clean['start_date'], clean['end_date'],
             clean['start_time'], clean['end_time'], clean['duration_hours'], clean['location'], clean['reason']),
        )
        new_id = cursor.lastrowid
        conn.commit()
        write_audit('work_request.create', 'work_request', new_id)
        return jsonify({'success': True, 'data': {'id': new_id},
                        'message': 'Request submitted. Waiting for admin approval.'}), 201
    except Exception:
        conn.rollback()
        _log.exception('work_request_create_failed')
        return jsonify({'success': False, 'message': 'Could not submit request.'}), 500
    finally:
        close_safely(cursor, conn)


@work_requests_bp.route('/mine', methods=['GET'])
def my_requests():
    employee_id = getattr(g, 'employee_id', None)
    if not employee_id:
        return jsonify({'success': True, 'data': [], 'stats': {}}), 200
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            f'SELECT {_COLUMNS} FROM work_requests WHERE tenant_id=%s AND employee_id=%s '
            'ORDER BY created_at DESC LIMIT 100',
            (g.tenant_id, employee_id),
        )
        rows = [_ser(r) for r in cursor.fetchall()]
        cursor.execute(
            "SELECT COALESCE(SUM(duration_hours),0) AS hrs FROM work_requests "
            "WHERE tenant_id=%s AND employee_id=%s AND request_type='Permission' "
            "AND status IN ('Pending','Approved') "
            "AND YEAR(start_date)=YEAR(CURDATE()) AND MONTH(start_date)=MONTH(CURDATE())",
            (g.tenant_id, employee_id),
        )
        hrs = float(cursor.fetchone()['hrs'] or 0)
        return jsonify({'success': True, 'data': rows, 'stats': {'permission_hours_this_month': hrs}}), 200
    except Exception:
        _log.exception('work_request_list_failed')
        return jsonify({'success': False, 'message': 'Could not load requests.'}), 500
    finally:
        close_safely(cursor, conn)


@work_requests_bp.route('/<int:request_id>', methods=['DELETE'])
def cancel_request(request_id):
    employee_id = getattr(g, 'employee_id', None)
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("UPDATE work_requests SET status='Cancelled' "
                       "WHERE id=%s AND tenant_id=%s AND employee_id=%s AND status='Pending'",
                       (request_id, g.tenant_id, employee_id))
        if not cursor.rowcount:
            return jsonify({'success': False, 'message': 'Only your own pending requests can be cancelled.'}), 404
        conn.commit()
        write_audit('work_request.cancel', 'work_request', request_id)
        return jsonify({'success': True}), 200
    except Exception:
        conn.rollback()
        _log.exception('work_request_cancel_failed')
        return jsonify({'success': False, 'message': 'Could not cancel request.'}), 500
    finally:
        close_safely(cursor, conn)


# ── Admin ───────────────────────────────────────────────────────────────────

@work_requests_bp.route('/admin', methods=['GET'])
@require_permission('leave.approve')
def admin_list():
    status = request.args.get('status')
    rtype = request.args.get('type')
    sql = ("SELECT w.id, w.employee_id, w.request_type, w.start_date, w.end_date, w.start_time, w.end_time, "
           "w.duration_hours, w.location, w.reason, w.status, w.admin_remark, w.decided_at, w.created_at, "
           "CONCAT(e.first_name,' ',e.last_name) AS employee_name, e.department "
           "FROM work_requests w LEFT JOIN employees e ON e.id=w.employee_id AND e.tenant_id=w.tenant_id "
           "WHERE w.tenant_id=%s")
    params = [g.tenant_id]
    if status in ('Pending', 'Approved', 'Rejected', 'Cancelled'):
        sql += ' AND w.status=%s'
        params.append(status)
    if rtype in TYPES:
        sql += ' AND w.request_type=%s'
        params.append(rtype)
    sql += " ORDER BY CASE WHEN w.status='Pending' THEN 0 ELSE 1 END, w.start_date DESC, w.id DESC LIMIT 300"
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, tuple(params))
        return jsonify({'success': True, 'data': [_ser(r) for r in cursor.fetchall()]}), 200
    except Exception:
        _log.exception('work_request_admin_list_failed')
        return jsonify({'success': False, 'message': 'Could not load requests.'}), 500
    finally:
        close_safely(cursor, conn)


@work_requests_bp.route('/<int:request_id>/decision', methods=['PUT'])
@require_permission('leave.approve')
def decide(request_id):
    data = request.get_json(silent=True) or {}
    status = str(data.get('status') or '').strip().capitalize()
    remark = str(data.get('admin_remark') or '').strip()[:1000] or None
    if status not in ('Approved', 'Rejected'):
        return jsonify({'success': False, 'message': 'Invalid status.'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute('SELECT employee_id, status FROM work_requests WHERE id=%s AND tenant_id=%s FOR UPDATE',
                       (request_id, g.tenant_id))
        row = cursor.fetchone()
        if not row:
            conn.rollback()
            return jsonify({'success': False, 'message': 'Not found'}), 404
        actor = getattr(g, 'employee_id', None)
        if actor is not None and row['employee_id'] == actor:
            conn.rollback()
            return jsonify({'success': False, 'message': 'You cannot decide on your own request.'}), 403
        if row['status'] != 'Pending':
            conn.rollback()
            return jsonify({'success': False, 'message': f"Request is already {row['status']}."}), 409
        cursor.execute("UPDATE work_requests SET status=%s, admin_remark=%s, decided_by=%s, decided_at=NOW() "
                       "WHERE id=%s AND tenant_id=%s",
                       (status, remark, getattr(g, 'user_id', None), request_id, g.tenant_id))
        conn.commit()
        write_audit('work_request.decision', 'work_request', request_id, metadata={'status': status})
        return jsonify({'success': True}), 200
    except Exception:
        conn.rollback()
        _log.exception('work_request_decide_failed')
        return jsonify({'success': False, 'message': 'Could not update request.'}), 500
    finally:
        close_safely(cursor, conn)
