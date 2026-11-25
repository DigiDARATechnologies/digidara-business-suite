from authorization import has_permission, require_permission
from flask import Blueprint, jsonify, request, g
import logging
import pymysql
from config import Config
from datetime import datetime, timedelta, date
from services.audit_service import write_audit

family_bp = Blueprint('family', __name__)

_VALID_RELATIONSHIPS_CANONICAL = {
    'husband': 'Husband',
    'wife': 'Wife',
    'spouse': 'Spouse',
    'child': 'Child',
    'son': 'Son',
    'daughter': 'Daughter',
    'children': 'Child',
    'father': 'Father',
    'mother': 'Mother',
    'parent': 'Parent',
    'brother': 'Brother',
    'sister': 'Sister',
    'sibling': 'Sibling',
    'other': 'Other',
}

_DATE_FMT = '%Y-%m-%d'
_log = logging.getLogger(__name__)


def get_db_connection():
    return pymysql.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        port=Config.DB_PORT,
        cursorclass=pymysql.cursors.DictCursor,
    )


def _normalize_relationship(val: str):
    if not val:
        return None
    key = val.strip().lower()
    return _VALID_RELATIONSHIPS_CANONICAL.get(key)


def _parse_date(value, field_name):
    """Return (date_str_or_None, error_str_or_None)."""
    if not value:
        return None, None
    try:
        datetime.strptime(value, _DATE_FMT)
        return value, None
    except ValueError:
        return None, f"{field_name} must be in YYYY-MM-DD format"


def _validate_body(data):
    """Validate POST/PUT body. Returns (cleaned_dict, error_message)."""
    errors = []

    name = str(data.get('name') or '').strip()
    if not name:
        errors.append('name is required')
    elif len(name) > 150:
        errors.append('name must be 150 characters or fewer')

    raw_rel = str(data.get('relationship') or '').strip()
    rel = _normalize_relationship(raw_rel)
    if not rel:
        valid_options = "Husband, Wife, Child, Son, Daughter, Father, Mother, Sibling, Spouse, Other"
        errors.append(f"relationship must be one of: {valid_options}")

    dob, dob_err = _parse_date(data.get('date_of_birth'), 'date_of_birth')
    if dob_err:
        errors.append(dob_err)

    ann, ann_err = _parse_date(data.get('anniversary_date'), 'anniversary_date')
    if ann_err:
        errors.append(ann_err)

    notes = str(data.get('notes') or '').strip() or None

    gender = str(data.get('gender') or '').strip().title() or None
    if gender and gender not in ('Male', 'Female', 'Other'):
        errors.append('gender must be Male, Female or Other')

    occupation = str(data.get('occupation') or '').strip() or None
    if occupation and len(occupation) > 100:
        errors.append('occupation must be 100 characters or fewer')

    is_dependent = 1 if data.get('is_dependent') in (True, 1, '1', 'true', 'True') else 0

    if errors:
        return None, '; '.join(errors)

    return {
        'name': name,
        'relationship': rel,
        'date_of_birth': dob,
        'anniversary_date': ann,
        'notes': notes,
        'gender': gender,
        'occupation': occupation,
        'is_dependent': is_dependent,
    }, None


def next_occurrence(raw, today):
    """Next occurrence (>= today) of a yearly date; Feb 29 falls on Feb 28 in non-leap years."""
    def _in_year(year):
        try:
            return raw.replace(year=year)
        except ValueError:
            return raw.replace(year=year, day=28)
    candidate = _in_year(today.year)
    if candidate < today:
        candidate = _in_year(today.year + 1)
    return candidate


def upcoming_coworker_birthdays(cursor, tenant_id, viewer_employee_id, window_days=30):
    """Birthdays of active co-workers (excluding the viewer) in the next `window_days`."""
    today = datetime.today().date()
    cursor.execute(
        "SELECT id, first_name, last_name, dob, gender, department "
        "FROM employees WHERE tenant_id=%s AND status='Active' AND dob IS NOT NULL",
        (tenant_id,),
    )
    out = []
    for row in cursor.fetchall():
        if viewer_employee_id and row['id'] == viewer_employee_id:
            continue
        when = next_occurrence(row['dob'], today)
        days = (when - today).days
        if days > window_days:
            continue
        g_val = str(row.get('gender') or '').strip().lower()
        possessive = 'her' if g_val in ('female', 'f', 'woman') else 'his' if g_val in ('male', 'm', 'man') else 'their'
        out.append({
            'employee_id': row['id'],
            'name': f"{row['first_name']} {row['last_name']}".strip(),
            'first_name': row['first_name'],
            'department': row.get('department') or 'General',
            'possessive': possessive,
            'event_date': when,
            'days_until': days,
        })
    out.sort(key=lambda x: (x['days_until'], x['name']))
    return out


def _get_target_employee_id(explicit_id=None):
    """Determine target employee_id based on permissions and request."""
    caller_emp_id = getattr(g, 'employee_id', None)
    is_admin = has_permission('employee.read') or has_permission('employee.update') or '*' in getattr(g, 'permissions', frozenset())

    if explicit_id is not None:
        try:
            target_id = int(explicit_id)
            if target_id == caller_emp_id:
                return target_id, None
            if is_admin:
                return target_id, None
            return None, 'Forbidden'
        except (ValueError, TypeError):
            return None, 'Invalid employee_id'

    if caller_emp_id:
        return caller_emp_id, None
    if is_admin:
        # Admin didn't specify an employee_id
        return None, 'employee_id is required for admin actions'

    return None, 'Unauthorized'


# ── GET /api/family ───────────────────────────────────────────────────────────

@family_bp.route('', methods=['GET'])
@family_bp.route('/', methods=['GET'])
def list_family_members():
    """Return family members for the target employee."""
    # Check general read permission
    if not (has_permission('employee.self.read') or has_permission('employee.read') or '*' in getattr(g, 'permissions', frozenset())):
        return jsonify({'success': False, 'message': 'Forbidden', 'code': 'FORBIDDEN'}), 403

    requested_emp_id = request.args.get('employee_id')
    target_emp_id, err = _get_target_employee_id(requested_emp_id)
    if err:
        if err == 'Forbidden':
            return jsonify({'success': False, 'message': 'Forbidden', 'code': 'FORBIDDEN'}), 403
        return jsonify({'success': False, 'message': err}), 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                'SELECT id, employee_id, name, relationship, date_of_birth, anniversary_date, notes, '
                'gender, occupation, is_dependent, created_at, updated_at '
                'FROM employee_family_members '
                'WHERE tenant_id=%s AND employee_id=%s '
                'ORDER BY id ASC',
                (g.tenant_id, target_emp_id),
            )
            rows = cursor.fetchall()
        for row in rows:
            for field in ('date_of_birth', 'anniversary_date', 'created_at', 'updated_at'):
                v = row.get(field)
                if v and hasattr(v, 'isoformat'):
                    row[field] = v.isoformat()
        return jsonify({'success': True, 'data': rows}), 200
    except Exception:
        _log.exception('family_list_failed')
        return jsonify({'success': False, 'message': 'Could not retrieve family members.'}), 500
    finally:
        conn.close()


# ── POST /api/family ──────────────────────────────────────────────────────────

@family_bp.route('', methods=['POST'])
@family_bp.route('/', methods=['POST'])
def add_family_member():
    """Add a new family member for the target employee."""
    if not (has_permission('employee.self.update') or has_permission('employee.update') or '*' in getattr(g, 'permissions', frozenset())):
        return jsonify({'success': False, 'message': 'Forbidden', 'code': 'FORBIDDEN'}), 403

    data = request.get_json(silent=True) or {}
    cleaned, err = _validate_body(data)
    if err:
        return jsonify({'success': False, 'message': err}), 400

    requested_emp_id = data.get('employee_id') or request.args.get('employee_id')
    target_emp_id, id_err = _get_target_employee_id(requested_emp_id)
    if id_err:
        if id_err == 'Forbidden':
            return jsonify({'success': False, 'message': 'Forbidden', 'code': 'FORBIDDEN'}), 403
        return jsonify({'success': False, 'message': id_err}), 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                'INSERT INTO employee_family_members '
                '(tenant_id, employee_id, name, relationship, date_of_birth, anniversary_date, notes, '
                'gender, occupation, is_dependent) '
                'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)',
                (
                    g.tenant_id,
                    target_emp_id,
                    cleaned['name'],
                    cleaned['relationship'],
                    cleaned['date_of_birth'],
                    cleaned['anniversary_date'],
                    cleaned['notes'],
                    cleaned['gender'],
                    cleaned['occupation'],
                    cleaned['is_dependent'],
                ),
            )
            new_id = cursor.lastrowid
        conn.commit()
        write_audit('family_member.create', 'employee_family_members', new_id)
        return jsonify({'success': True, 'data': {'id': new_id}}), 201
    except Exception:
        conn.rollback()
        _log.exception('family_add_failed')
        return jsonify({'success': False, 'message': 'Could not add family member.'}), 500
    finally:
        conn.close()


# ── PUT /api/family/<member_id> ───────────────────────────────────────────────

@family_bp.route('/<int:member_id>', methods=['PUT'])
def update_family_member(member_id):
    """Update a family member."""
    if not (has_permission('employee.self.update') or has_permission('employee.update') or '*' in getattr(g, 'permissions', frozenset())):
        return jsonify({'success': False, 'message': 'Forbidden', 'code': 'FORBIDDEN'}), 403

    data = request.get_json(silent=True) or {}
    cleaned, err = _validate_body(data)
    if err:
        return jsonify({'success': False, 'message': err}), 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT employee_id FROM employee_family_members WHERE id=%s AND tenant_id=%s', (member_id, g.tenant_id))
            existing = cursor.fetchone()
            if not existing:
                return jsonify({'success': False, 'message': 'Family member not found.'}), 404

            is_admin = has_permission('employee.update') or '*' in getattr(g, 'permissions', frozenset())
            if not is_admin and existing['employee_id'] != getattr(g, 'employee_id', None):
                return jsonify({'success': False, 'message': 'Forbidden', 'code': 'FORBIDDEN'}), 403

            cursor.execute(
                'UPDATE employee_family_members '
                'SET name=%s, relationship=%s, date_of_birth=%s, anniversary_date=%s, notes=%s, '
                'gender=%s, occupation=%s, is_dependent=%s '
                'WHERE id=%s AND tenant_id=%s',
                (
                    cleaned['name'],
                    cleaned['relationship'],
                    cleaned['date_of_birth'],
                    cleaned['anniversary_date'],
                    cleaned['notes'],
                    cleaned['gender'],
                    cleaned['occupation'],
                    cleaned['is_dependent'],
                    member_id,
                    g.tenant_id,
                ),
            )
        conn.commit()
        write_audit('family_member.update', 'employee_family_members', member_id)
        return jsonify({'success': True}), 200
    except Exception:
        conn.rollback()
        _log.exception('family_update_failed')
        return jsonify({'success': False, 'message': 'Could not update family member.'}), 500
    finally:
        conn.close()


# ── DELETE /api/family/<member_id> ────────────────────────────────────────────

@family_bp.route('/<int:member_id>', methods=['DELETE'])
def delete_family_member(member_id):
    """Delete a family member."""
    if not (has_permission('employee.self.update') or has_permission('employee.update') or '*' in getattr(g, 'permissions', frozenset())):
        return jsonify({'success': False, 'message': 'Forbidden', 'code': 'FORBIDDEN'}), 403

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT employee_id FROM employee_family_members WHERE id=%s AND tenant_id=%s', (member_id, g.tenant_id))
            existing = cursor.fetchone()
            if not existing:
                return jsonify({'success': False, 'message': 'Family member not found.'}), 404

            is_admin = has_permission('employee.update') or '*' in getattr(g, 'permissions', frozenset())
            if not is_admin and existing['employee_id'] != getattr(g, 'employee_id', None):
                return jsonify({'success': False, 'message': 'Forbidden', 'code': 'FORBIDDEN'}), 403

            cursor.execute(
                'DELETE FROM employee_family_members WHERE id=%s AND tenant_id=%s',
                (member_id, g.tenant_id),
            )
        conn.commit()
        write_audit('family_member.delete', 'employee_family_members', member_id)
        return jsonify({'success': True}), 200
    except Exception:
        conn.rollback()
        _log.exception('family_delete_failed')
        return jsonify({'success': False, 'message': 'Could not delete family member.'}), 500
    finally:
        conn.close()


# ── GET /api/family/upcoming-events ──────────────────────────────────────────

@family_bp.route('/upcoming-events', methods=['GET'])
def upcoming_events():
    """Admin / Dashboard: list birthdays and anniversaries in the next 30 days (tenant-wide)."""
    if not (has_permission('reports.read') or has_permission('employee.read') or '*' in getattr(g, 'permissions', frozenset())):
        return jsonify({'success': False, 'message': 'Forbidden', 'code': 'FORBIDDEN'}), 403

    conn = get_db_connection()
    try:
        today = datetime.today().date()
        horizon = today + timedelta(days=30)
        results = []

        with conn.cursor() as cursor:
            # 1. Family members birthdays & anniversaries
            cursor.execute("""
                SELECT
                    fm.id,
                    fm.employee_id,
                    fm.name            AS member_name,
                    fm.relationship,
                    fm.date_of_birth,
                    fm.anniversary_date,
                    CONCAT(e.first_name, ' ', e.last_name) AS employee_name,
                    e.department
                FROM employee_family_members fm
                JOIN employees e ON e.id = fm.employee_id AND e.tenant_id = fm.tenant_id
                WHERE fm.tenant_id = %s
                  AND (fm.date_of_birth IS NOT NULL OR fm.anniversary_date IS NOT NULL)
            """, (g.tenant_id,))
            family_rows = cursor.fetchall()

            # 2. Employees own date of birth
            cursor.execute("""
                SELECT
                    e.id AS employee_id,
                    CONCAT(e.first_name, ' ', e.last_name) AS employee_name,
                    e.dob,
                    e.department
                FROM employees e
                WHERE e.tenant_id = %s AND e.status = 'Active' AND e.dob IS NOT NULL
            """, (g.tenant_id,))
            employee_rows = cursor.fetchall()

        # Process family members
        for row in family_rows:
            for event_type, date_field in (('Birthday', 'date_of_birth'), ('Anniversary', 'anniversary_date')):
                raw = row.get(date_field)
                if not raw:
                    continue
                try:
                    this_year = raw.replace(year=today.year)
                except ValueError:
                    continue
                if this_year < today:
                    try:
                        this_year = raw.replace(year=today.year + 1)
                    except ValueError:
                        continue
                if this_year > horizon:
                    continue

                days_until = (this_year - today).days
                results.append({
                    'id': f"family_{row['id']}_{event_type.lower()}",
                    'employee_id': row['employee_id'],
                    'employee_name': row['employee_name'],
                    'member_name': row['member_name'],
                    'relationship': row['relationship'],
                    'department': row.get('department') or 'General',
                    'event_type': event_type,
                    'event_date': this_year.strftime('%Y-%m-%d'),
                    'event_display_date': this_year.strftime('%d %b'),
                    'days_until': days_until,
                    'is_employee': False,
                })

        # Process employees own birthdays
        for row in employee_rows:
            raw = row.get('dob')
            if not raw:
                continue
            try:
                this_year = raw.replace(year=today.year)
            except ValueError:
                continue
            if this_year < today:
                try:
                    this_year = raw.replace(year=today.year + 1)
                except ValueError:
                    continue
            if this_year > horizon:
                continue

            days_until = (this_year - today).days
            results.append({
                'id': f"emp_{row['employee_id']}_birthday",
                'employee_id': row['employee_id'],
                'employee_name': row['employee_name'],
                'member_name': row['employee_name'],
                'relationship': 'Employee',
                'department': row.get('department') or 'General',
                'event_type': 'Birthday',
                'event_date': this_year.strftime('%Y-%m-%d'),
                'event_display_date': this_year.strftime('%d %b'),
                'days_until': days_until,
                'is_employee': True,
            })

        results.sort(key=lambda x: (x['days_until'], x['event_type']))
        return jsonify({'success': True, 'data': results, 'count': len(results)}), 200
    except Exception:
        _log.exception('family_upcoming_events_failed')
        return jsonify({'success': False, 'message': 'Could not retrieve upcoming events.'}), 500
    finally:
        conn.close()
