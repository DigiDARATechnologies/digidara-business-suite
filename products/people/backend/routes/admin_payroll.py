from authorization import require_permission
from flask import Blueprint, jsonify, request, g
import pymysql
from datetime import datetime, timedelta, timezone
from config import Config
from authorization import can_access_employee
from services.audit_service import write_audit

admin_payroll_bp = Blueprint('admin_payroll', __name__)
_allowance_schema_ready = False


def get_payment_date():
    """Return the calendar date on which payment is processed in India."""
    india_timezone = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(india_timezone).strftime('%Y-%m-%d')

def get_db_connection():
    return pymysql.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        port=Config.DB_PORT,
        cursorclass=pymysql.cursors.DictCursor
    )


def ensure_allowance_audit_schema(cursor, conn):
    """Add allowance audit fields for databases created before this feature."""
    global _allowance_schema_ready
    if _allowance_schema_ready:
        return

    columns = {
        'allowance_type': "VARCHAR(100) NULL",
        'allowance_reason': "VARCHAR(500) NULL",
        'allowance_manually_updated': "BOOLEAN DEFAULT FALSE",
    }
    for column, definition in columns.items():
        cursor.execute(f"SHOW COLUMNS FROM payroll LIKE '{column}'")
        if not cursor.fetchone():
            cursor.execute(f"ALTER TABLE payroll ADD COLUMN {column} {definition}")
    conn.commit()
    _allowance_schema_ready = True

@admin_payroll_bp.route('', methods=['GET'])
@require_permission("payroll.read")
def get_payroll():
    month = request.args.get('month', datetime.today().strftime('%Y-%m'))
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            ensure_allowance_audit_schema(cursor, conn)
            query = """
                SELECT p.*, e.first_name, e.last_name, e.department, e.upi_id
                FROM payroll p
                JOIN employees e ON p.employee_id=e.id AND p.tenant_id=e.tenant_id
                WHERE p.month=%s AND p.tenant_id=%s
                ORDER BY e.id ASC
            """
            cursor.execute(query, (month, g.tenant_id))
            results = cursor.fetchall()
            for r in results:
                if hasattr(r.get('payment_date'), 'isoformat'):
                    r['payment_date'] = r['payment_date'].isoformat()
                for key in ('basic_salary', 'hra', 'allowances', 'pf_deduction', 'tds', 'deductions', 'net_salary'):
                    if r.get(key) is not None:
                        r[key] = float(r[key])
            return jsonify({"success": True, "data": results}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()

@admin_payroll_bp.route('/history', methods=['GET'])
@require_permission("payroll.read")
def get_payroll_history():
    """Return all payroll records across all months for the history page."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            ensure_allowance_audit_schema(cursor, conn)
            cursor.execute("""
                SELECT p.id, p.employee_id, p.month, p.basic_salary, p.hra, p.allowances,
                       p.allowance_type, p.allowance_reason, p.allowance_manually_updated,
                       p.pf_deduction, p.tds, p.deductions, p.net_salary, p.status, p.payment_date,
                       e.first_name, e.last_name, e.department
                FROM payroll p
                JOIN employees e ON p.employee_id=e.id AND p.tenant_id=e.tenant_id
                WHERE p.tenant_id=%s
                ORDER BY p.month DESC, e.id ASC
            """, (g.tenant_id,))
            results = cursor.fetchall()
            for r in results:
                if hasattr(r.get('payment_date'), 'isoformat'):
                    r['payment_date'] = r['payment_date'].isoformat()
                for key in ('basic_salary', 'hra', 'allowances', 'pf_deduction', 'tds', 'deductions', 'net_salary'):
                    if r.get(key) is not None:
                        r[key] = float(r[key])
            return jsonify({"success": True, "data": results}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()

@admin_payroll_bp.route('/employee/<int:employee_id>', methods=['GET'])
def get_employee_payroll(employee_id):
    """Return all payroll records for a specific employee (used by employee self-service)."""
    # Security check: Ensure employee can only view their own payroll, unless they are admin
    if not can_access_employee(employee_id, "payroll.self.read", "payroll.read"):
        return jsonify({"success": False, "message": "Not found"}), 404
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            ensure_allowance_audit_schema(cursor, conn)
            cursor.execute("""
                SELECT id, employee_id, month, basic_salary, hra, allowances,
                       allowance_type, allowance_reason, allowance_manually_updated,
                       pf_deduction, tds, deductions, net_salary, status, payment_date
                FROM payroll
                WHERE employee_id=%s AND tenant_id=%s
                ORDER BY month DESC
            """, (employee_id, g.tenant_id))
            results = cursor.fetchall()
            for r in results:
                if hasattr(r.get('payment_date'), 'isoformat'):
                    r['payment_date'] = r['payment_date'].isoformat()
                for key in ('basic_salary', 'hra', 'allowances', 'pf_deduction', 'tds', 'deductions', 'net_salary'):
                    if r.get(key) is not None:
                        r[key] = float(r[key])
            return jsonify({"success": True, "data": results}), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()

@admin_payroll_bp.route('/generate', methods=['POST'])
@require_permission("payroll.manage")
def generate_payroll():
    data = request.json or {}
    # Get current month or provided month
    month = data.get('month', datetime.today().strftime('%Y-%m'))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            ensure_allowance_audit_schema(cursor, conn)
            # Fetch active employees, excluding admin accounts using role check
            # Use COALESCE to handle manual employees with NULL roles
            cursor.execute("""
                SELECT e.id, e.basic_salary, e.hra, e.allowances, e.pf_deduction, e.tds 
                FROM employees e
                LEFT JOIN users u ON e.id = u.employee_id
                WHERE e.status='Active' AND e.tenant_id=%s
                AND (u.role IS NULL OR u.role NOT IN ('Admin', 'Administrator'))
            """, (g.tenant_id,))
            employees = cursor.fetchall()

            generated_count = 0
            for emp in employees:
                # Check if payroll already exists for this month
                cursor.execute(
                    "SELECT id FROM payroll WHERE tenant_id=%s AND employee_id=%s AND month=%s",
                    (g.tenant_id, emp['id'], month)
                )
                if not cursor.fetchone():
                    # Ensure numeric values
                    base_sal = float(emp['basic_salary'] or 0)
                    hra = float(emp['hra'] or 0)
                    allowances = float(emp['allowances'] or 0)
                    pf_deduction = float(emp['pf_deduction'] or 0)
                    tds = float(emp['tds'] or 0)
                    
                    total_deductions = round(pf_deduction + tds, 2)
                    net_salary = round(base_sal + hra + allowances - total_deductions, 2)

                    cursor.execute("""
                        INSERT INTO payroll
                            (tenant_id, employee_id, month, basic_salary, hra, allowances, pf_deduction, tds, deductions, net_salary, status)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Pending')
                    """, (g.tenant_id, emp['id'], month, base_sal, hra, allowances, pf_deduction, tds, total_deductions, net_salary))
                    generated_count += 1

            conn.commit()
            return jsonify({
                "success": True,
                "message": f"{generated_count} payroll records generated successfully for {month}.",
                "count": generated_count
            }), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()


@admin_payroll_bp.route('/<int:id>/set-salary', methods=['PATCH'])
@require_permission("payroll.manage")
def set_salary(id):
    """Admin manually sets / edits salary for a payroll record."""
    data = request.json or {}

    def safe_float(val):
        try:
            return float(val)
        except (TypeError, ValueError):
            return 0.0

    basic_salary = safe_float(data.get('basic_salary'))
    hra          = safe_float(data.get('hra'))
    allowances   = safe_float(data.get('allowances'))
    pf_deduction = safe_float(data.get('pf_deduction'))
    tds          = safe_float(data.get('tds'))
    allowance_type = str(data.get('allowance_type') or '').strip()[:100] or None
    allowance_reason = str(data.get('allowance_reason') or '').strip()[:500] or None
    if allowances > 0 and (not allowance_type or not allowance_reason):
        return jsonify({
            "success": False,
            "message": "Allowance type and admin reason are required when allowances are greater than zero."
        }), 400

    deductions  = round(pf_deduction + tds, 2)
    net_salary  = round(basic_salary + hra + allowances - deductions, 2)

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            ensure_allowance_audit_schema(cursor, conn)
            cursor.execute("""
                UPDATE payroll
                SET basic_salary = %s, hra = %s, allowances = %s,
                    allowance_type = %s, allowance_reason = %s,
                    allowance_manually_updated = %s,
                    pf_deduction = %s, tds = %s,
                    deductions = %s, net_salary = %s
                WHERE id=%s AND tenant_id=%s
            """, (
                basic_salary, hra, allowances,
                allowance_type, allowance_reason, bool(allowance_type or allowance_reason),
                pf_deduction, tds, deductions, net_salary, id, g.tenant_id
            ))

            if cursor.rowcount == 0:
                return jsonify({"success": False, "message": "Record not found"}), 404

            conn.commit()
            write_audit("payroll.update", "payroll", id, metadata={"allowance_changed": bool(allowance_type or allowance_reason)})
            return jsonify({
                "success": True,
                "message": "Salary updated",
                "data": {
                    "basic_salary": basic_salary,
                    "hra": hra,
                    "allowances": allowances,
                    "allowance_type": allowance_type,
                    "allowance_reason": allowance_reason,
                    "allowance_manually_updated": bool(allowance_type or allowance_reason),
                    "pf_deduction": pf_deduction,
                    "tds": tds,
                    "deductions": deductions,
                    "net_salary": net_salary
                }
            }), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()


@admin_payroll_bp.route('/process/<int:id>', methods=['PUT'])
@require_permission("payroll.finalize")
def process_payroll_single(id):
    """Mark a payroll record Paid and preserve the date of its first paid transition."""
    conn = get_db_connection()
    try:
        today = get_payment_date()
        with conn.cursor() as cursor:
            cursor.execute("SELECT status, payment_date FROM payroll WHERE id=%s AND tenant_id=%s", (id, g.tenant_id))
            payroll_record = cursor.fetchone()
            if not payroll_record:
                return jsonify({"success": False, "message": "Record not found"}), 404

            payment_date = (
                payroll_record.get('payment_date')
                if payroll_record.get('status') == 'Paid' and payroll_record.get('payment_date')
                else today
            )
            cursor.execute(
                "UPDATE payroll SET status='Paid', payment_date=%s WHERE id=%s AND tenant_id=%s",
                (payment_date, id, g.tenant_id)
            )

            if hasattr(payment_date, 'isoformat'):
                payment_date = payment_date.isoformat()

            conn.commit()
            write_audit("payroll.finalize", "payroll", id)
            return jsonify({
                "success": True,
                "message": "Payment processed successfully",
                "payment_date": payment_date
            }), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()


@admin_payroll_bp.route('/process-all', methods=['POST'])
@require_permission("payroll.finalize")
def process_all_payroll():
    data = request.json or {}
    month = data.get('month', datetime.today().strftime('%Y-%m'))
    conn = get_db_connection()
    try:
        today = get_payment_date()
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE payroll SET status='Paid', payment_date=%s WHERE tenant_id=%s AND month=%s AND status='Pending'",
                (today, g.tenant_id, month)
            )
            count = cursor.rowcount
            conn.commit()
            write_audit("payroll.finalize.bulk", "payroll", metadata={"month": month, "count": count})
            return jsonify({"success": True, "message": f"{count} payments processed", "count": count}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()


@admin_payroll_bp.route('/summary', methods=['GET'])
@require_permission("payroll.read")
def get_payroll_summary():
    month = request.args.get('month', datetime.today().strftime('%Y-%m'))
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT
                    COUNT(*) as total_records,
                    SUM(CASE WHEN status = 'Paid'    THEN 1 ELSE 0 END) as paid_count,
                    SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END) as pending_count,
                    SUM(net_salary)  as total_payroll,
                    SUM(deductions)  as total_deductions
                FROM payroll
                WHERE month=%s AND tenant_id=%s
            """, (month, g.tenant_id))
            summary = cursor.fetchone()

            return jsonify({
                "success": True,
                "data": {
                    "total_payroll":    float(summary['total_payroll']    or 0),
                    "paid_count":       int(summary['paid_count']         or 0),
                    "pending_count":    int(summary['pending_count']      or 0),
                    "total_deductions": float(summary['total_deductions'] or 0),
                    "net_payroll":      float(summary['total_payroll']    or 0)
                }
            }), 200
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()
