"""Editable monthly salary register (the statutory-style payroll sheet)."""
import json
import logging
import re
from calendar import monthrange
from datetime import datetime

from flask import Blueprint, g, jsonify, request

from authorization import require_permission
from db import get_db_connection
from services.audit_service import close_safely, write_audit

salary_register_bp = Blueprint('salary_register', __name__)
_log = logging.getLogger(__name__)

_MONTH_RE = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')
_TEXT_FIELDS = {'uan': 30, 'esi_no': 30}
_NUMBER_FIELDS = ('actual_sal', 'days_in_month', 'days_worked')
OVERRIDE_FIELDS = ('gross', 'basic', 'da', 'hra', 'epf_wages', 'epf_ee', 'esi_ee',
                   'total_ded', 'net', 'epf_er', 'esi_er')


def _number(value, maximum=10_000_000):
    if value is None or value == '':
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError('numbers only')
    if number != number or number < 0 or number > maximum:
        raise ValueError('number out of range')
    return round(number, 2)


def _clean_row(raw):
    out = {}
    for key, limit in _TEXT_FIELDS.items():
        out[key] = str(raw.get(key) or '').strip()[:limit]
    for key in _NUMBER_FIELDS:
        out[key] = _number(raw.get(key), 366 if key.startswith('days') else 10_000_000)
    overrides = {}
    for key, value in (raw.get('overrides') or {}).items():
        if key in OVERRIDE_FIELDS:
            number = _number(value)
            if number is not None:
                overrides[key] = number
    out['overrides'] = overrides
    return out


def _month_arg():
    month = str(request.args.get('month') or datetime.today().strftime('%Y-%m')).strip()
    return month if _MONTH_RE.match(month) else None


@salary_register_bp.route('', methods=['GET'])
@salary_register_bp.route('/', methods=['GET'])
@require_permission('payroll.read')
def get_register():
    month = _month_arg()
    if not month:
        return jsonify({'success': False, 'message': 'Month must use YYYY-MM format.'}), 400
    year, month_number = map(int, month.split('-'))
    days_in_month = monthrange(year, month_number)[1]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT e.id, e.first_name, e.last_name, e.department,
                   COALESCE(e.basic_salary,0) basic_salary, COALESCE(e.hra,0) hra,
                   COALESCE(e.allowances,0) allowances
            FROM employees e
            WHERE LOWER(TRIM(e.status))='active' AND e.tenant_id=%s
              AND NOT EXISTS (SELECT 1 FROM users u WHERE u.employee_id=e.id
                              AND LOWER(u.role) IN ('admin','administrator'))
            ORDER BY e.id
        """, (g.tenant_id,))
        employees = cursor.fetchall()

        cursor.execute("SELECT employee_id, basic_salary, hra, allowances FROM payroll WHERE tenant_id=%s AND month=%s",
                       (g.tenant_id, month))
        payroll = {r['employee_id']: r for r in cursor.fetchall()}

        cursor.execute("SELECT employee_id, data FROM salary_register WHERE tenant_id=%s AND month=%s",
                       (g.tenant_id, month))
        saved = {}
        for r in cursor.fetchall():
            try:
                saved[r['employee_id']] = json.loads(r['data'])
            except (TypeError, ValueError):
                continue

        cursor.execute("SELECT company_name, address FROM company_profile WHERE tenant_id=%s LIMIT 1", (g.tenant_id,))
        company = cursor.fetchone() or {}

        rows = []
        for index, emp in enumerate(employees, start=1):
            source = payroll.get(emp['id']) or emp
            default_actual = float(source['basic_salary'] or 0) + float(source['hra'] or 0) + float(source['allowances'] or 0)
            data = saved.get(emp['id']) or {}
            rows.append({
                'sl_no': index,
                'employee_id': emp['id'],
                'name': f"{emp['first_name'] or ''} {emp['last_name'] or ''}".strip(),
                'department': emp['department'],
                'uan': data.get('uan', ''),
                'esi_no': data.get('esi_no', ''),
                'actual_sal': data['actual_sal'] if data.get('actual_sal') is not None else default_actual,
                'days_in_month': data['days_in_month'] if data.get('days_in_month') is not None else days_in_month,
                'days_worked': data['days_worked'] if data.get('days_worked') is not None else days_in_month,
                'overrides': data.get('overrides') or {},
                'saved': emp['id'] in saved,
            })
        return jsonify({'success': True, 'data': {
            'month': month, 'days_in_month': days_in_month,
            'company': {'name': company.get('company_name') or '', 'address': company.get('address') or ''},
            'rows': rows,
        }})
    except Exception:
        _log.exception('salary_register_load_failed')
        return jsonify({'success': False, 'message': 'Salary register is temporarily unavailable.'}), 500
    finally:
        close_safely(cursor, conn)


@salary_register_bp.route('/employee/<int:employee_id>', methods=['PATCH'])
@require_permission('payroll.manage')
def save_employee_register(employee_id):
    """Save (or reset) one employee's row for a month without touching the others."""
    month = _month_arg()
    if not month:
        return jsonify({'success': False, 'message': 'Month must use YYYY-MM format.'}), 400
    body = request.get_json(silent=True) or {}
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM employees WHERE tenant_id=%s AND id=%s", (g.tenant_id, employee_id))
        if not cursor.fetchone():
            return jsonify({'success': False, 'message': 'Employee not found.'}), 404
        if body.get('reset'):
            cursor.execute("DELETE FROM salary_register WHERE tenant_id=%s AND month=%s AND employee_id=%s",
                           (g.tenant_id, month, employee_id))
        else:
            try:
                data = _clean_row(body)
            except (TypeError, ValueError, AttributeError):
                return jsonify({'success': False, 'message': 'Invalid salary register values.'}), 400
            cursor.execute(
                "INSERT INTO salary_register (tenant_id, month, employee_id, data) VALUES (%s,%s,%s,%s) "
                "ON DUPLICATE KEY UPDATE data=VALUES(data)",
                (g.tenant_id, month, employee_id, json.dumps(data)))
        conn.commit()
        write_audit('payroll.register.update', 'salary_register', employee_id)
        return jsonify({'success': True})
    except Exception:
        conn.rollback()
        _log.exception('salary_register_employee_save_failed')
        return jsonify({'success': False, 'message': 'Could not save this employee.'}), 500
    finally:
        close_safely(cursor, conn)


@salary_register_bp.route('', methods=['PUT'])
@salary_register_bp.route('/', methods=['PUT'])
@require_permission('payroll.manage')
def save_register():
    month = _month_arg()
    if not month:
        return jsonify({'success': False, 'message': 'Month must use YYYY-MM format.'}), 400
    body = request.get_json(silent=True) or {}
    rows = body.get('rows')
    if not isinstance(rows, list) or len(rows) > 2000:
        return jsonify({'success': False, 'message': 'rows must be a list.'}), 400
    try:
        cleaned = {}
        for raw in rows:
            employee_id = int(raw.get('employee_id'))
            cleaned[employee_id] = _clean_row(raw)
    except (TypeError, ValueError, AttributeError):
        return jsonify({'success': False, 'message': 'Invalid salary register values.'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        saved = 0
        if cleaned:
            placeholders = ','.join(['%s'] * len(cleaned))
            cursor.execute(f"SELECT id FROM employees WHERE tenant_id=%s AND id IN ({placeholders})",
                           (g.tenant_id, *cleaned.keys()))
            allowed = {r['id'] for r in cursor.fetchall()}
            for employee_id, data in cleaned.items():
                if employee_id not in allowed:
                    continue
                cursor.execute(
                    "INSERT INTO salary_register (tenant_id, month, employee_id, data) VALUES (%s,%s,%s,%s) "
                    "ON DUPLICATE KEY UPDATE data=VALUES(data)",
                    (g.tenant_id, month, employee_id, json.dumps(data)))
                saved += 1
        conn.commit()
        write_audit('payroll.register.update', 'salary_register', None)
        return jsonify({'success': True, 'saved': saved})
    except Exception:
        conn.rollback()
        _log.exception('salary_register_save_failed')
        return jsonify({'success': False, 'message': 'Could not save the salary register.'}), 500
    finally:
        close_safely(cursor, conn)
