from authorization import require_permission
from flask import Blueprint, jsonify, request, g, current_app
import logging
import pymysql
import json
from datetime import datetime, timedelta, timezone, date
from config import Config
from authorization import can_access_employee
from services.audit_service import write_audit
from services import payroll_integrity as integrity

admin_payroll_bp = Blueprint('admin_payroll', __name__)
logger = logging.getLogger(__name__)


def payroll_unavailable():
    return jsonify({
        "success": False,
        "message": "Payroll unavailable",
        "code": "PAYROLL_UNAVAILABLE",
    }), 500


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


@admin_payroll_bp.route('', methods=['GET'])
@require_permission("payroll.read")
def get_payroll():
    month = request.args.get('month', datetime.today().strftime('%Y-%m'))
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # Deleting an employee is a soft delete (employees.status becomes
            # 'Terminated'), so every operational listing must exclude them or a
            # deleted employee keeps showing up on the payments page.
            query = """
                SELECT p.*, e.employee_number, e.first_name, e.last_name, e.department, e.upi_id
                FROM payroll p
                JOIN employees e ON p.employee_id=e.id AND p.tenant_id=e.tenant_id
                WHERE p.month=%s AND p.tenant_id=%s AND e.status != 'Terminated'
                ORDER BY e.id ASC
            """
            cursor.execute(query, (month, g.tenant_id))
            results = cursor.fetchall()
            cursor.execute("SELECT employee_id, data FROM salary_register WHERE tenant_id=%s AND month=%s", (g.tenant_id, month))
            register = {}
            for row in cursor.fetchall():
                try:
                    register[row['employee_id']] = json.loads(row['data'])
                except (TypeError, ValueError):
                    continue
            for r in results:
                if hasattr(r.get('payment_date'), 'isoformat'):
                    r['payment_date'] = r['payment_date'].isoformat()
                for key in ('basic_salary', 'hra', 'allowances', 'pf_deduction', 'tds', 'deductions', 'net_salary'):
                    if r.get(key) is not None:
                        r[key] = float(r[key])
                r['register'] = register.get(r['employee_id'])
            return jsonify({"success": True, "data": results}), 200
    except Exception:
        logger.exception("Failed to fetch payroll")
        return payroll_unavailable()
    finally:
        conn.close()

@admin_payroll_bp.route('/history', methods=['GET'])
@require_permission("payroll.read")
def get_payroll_history():
    """Return all payroll records across all months for the history page."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT p.id, p.employee_id, p.month, p.basic_salary, p.hra, p.allowances,
                       p.allowance_type, p.allowance_reason, p.allowance_manually_updated,
                       p.pf_deduction, p.tds, p.deductions, p.net_salary, p.status, p.payment_date,
                       e.employee_number, e.first_name, e.last_name, e.department
                FROM payroll p
                JOIN employees e ON p.employee_id=e.id AND p.tenant_id=e.tenant_id
                WHERE p.tenant_id=%s AND e.status != 'Terminated'
                ORDER BY p.month DESC, e.id ASC
            """, (g.tenant_id,))
            results = cursor.fetchall()
            # Attach the salary-register sheet (days worked, EPF/ESI, overrides) saved for each month.
            cursor.execute("SELECT employee_id, month, data FROM salary_register WHERE tenant_id=%s", (g.tenant_id,))
            register = {}
            for row in cursor.fetchall():
                try:
                    register[(row['employee_id'], row['month'])] = json.loads(row['data'])
                except (TypeError, ValueError):
                    continue
            for r in results:
                if hasattr(r.get('payment_date'), 'isoformat'):
                    r['payment_date'] = r['payment_date'].isoformat()
                for key in ('basic_salary', 'hra', 'allowances', 'pf_deduction', 'tds', 'deductions', 'net_salary'):
                    if r.get(key) is not None:
                        r[key] = float(r[key])
                r['register'] = register.get((r['employee_id'], r['month']))
            return jsonify({"success": True, "data": results}), 200
    except Exception:
        logger.exception("Failed to fetch payroll history")
        return payroll_unavailable()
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
            cursor.execute("""
                SELECT p.id, p.employee_id, e.employee_number, p.month, p.basic_salary, p.hra, p.allowances,
                       p.allowance_type, p.allowance_reason, p.allowance_manually_updated,
                       p.pf_deduction, p.tds, p.deductions, p.net_salary, p.status, p.payment_date
                FROM payroll p
                JOIN employees e ON e.id=p.employee_id AND e.tenant_id=p.tenant_id
                WHERE p.employee_id=%s AND p.tenant_id=%s
                ORDER BY p.month DESC
            """, (employee_id, g.tenant_id))
            results = cursor.fetchall()
            cursor.execute("SELECT month, data FROM salary_register WHERE tenant_id=%s AND employee_id=%s",
                           (g.tenant_id, employee_id))
            register = {}
            for row in cursor.fetchall():
                try:
                    register[row['month']] = json.loads(row['data'])
                except (TypeError, ValueError):
                    continue
            for r in results:
                if hasattr(r.get('payment_date'), 'isoformat'):
                    r['payment_date'] = r['payment_date'].isoformat()
                for key in ('basic_salary', 'hra', 'allowances', 'pf_deduction', 'tds', 'deductions', 'net_salary'):
                    if r.get(key) is not None:
                        r[key] = float(r[key])
                r['register'] = register.get(r['month'])
            return jsonify({"success": True, "data": results}), 200
    except Exception:
        logger.exception("Failed to fetch employee payroll")
        return payroll_unavailable()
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
            # Explain a zero-generation result instead of reporting it as a
            # successful no-op. Salary-less employees are intentionally skipped.
            cursor.execute("""
                SELECT
                    COUNT(*) AS active_count,
                    COALESCE(SUM(CASE WHEN
                        (COALESCE(e.basic_salary,0) + COALESCE(e.hra,0) + COALESCE(e.allowances,0)) <= 0
                        THEN 1 ELSE 0 END), 0) AS salary_missing_count
                FROM employees e
                LEFT JOIN users u ON e.id = u.employee_id
                WHERE e.status='Active' AND e.tenant_id=%s
                AND (u.role IS NULL OR u.role NOT IN ('Admin', 'Administrator'))
            """, (g.tenant_id,))
            candidates = cursor.fetchone() or {}
            generated_count = integrity.generate(conn,g.tenant_id,month,refresh_pf=True)

            conn.commit()
            active_count = int(candidates.get('active_count') or 0)
            salary_missing_count = int(candidates.get('salary_missing_count') or 0)
            if generated_count:
                message = f"{generated_count} payroll records generated successfully for {month}."
            elif active_count == 0:
                message = "No payroll records generated because there are no eligible active employees."
            elif salary_missing_count == active_count:
                message = "No payroll records generated. Set salary details for eligible employees first."
            else:
                message = f"No new payroll records generated for {month}; records already exist for employees with salary details."
            return jsonify({
                "success": True,
                "message": message,
                "count": generated_count,
                "eligible_count": active_count - salary_missing_count,
                "salary_missing_count": salary_missing_count,
            }), 200
    except integrity.PayrollError as error:
        conn.rollback()
        return jsonify({"success":False,"code":error.code,"message":integrity.message(error.code)}),error.status
    except Exception:
        conn.rollback()
        current_app.logger.exception("payroll_action_failed")
        return jsonify({"success": False, "message": "Payroll is temporarily unavailable. Please try again."}), 500
    finally:
        conn.close()


@admin_payroll_bp.route('/<int:id>/set-salary', methods=['PATCH'])
@require_permission("payroll.manage")
def set_salary(id):
    """Admin manually sets / edits salary for a payroll record."""
    data = request.json or {}

    conn = get_db_connection()
    try:
        net=integrity.update_draft(conn,g.tenant_id,id,data)
        conn.commit()
        write_audit("payroll.update", "payroll", id)
        return jsonify({"success":True,"message":"Salary updated","data":{"net_salary":float(net)}}),200
    except integrity.PayrollError as error:
        conn.rollback(); return jsonify({"success":False,"code":error.code,"message":integrity.message(error.code)}),error.status
    except Exception:
        conn.rollback()
        current_app.logger.exception("payroll_action_failed")
        return jsonify({"success":False,"message":"Payroll is temporarily unavailable. Please try again."}),500
    finally:
        conn.close()


@admin_payroll_bp.route('/process/<int:id>', methods=['PUT'])
@require_permission("payroll.finalize")
def process_payroll_single(id):
    """Mark a payroll record Paid and preserve the date of its first paid transition.

    The settlement date may be supplied by the administrator (for example when an
    earlier payment is being recorded after the fact). Without it the payment is
    stamped with today's date exactly as before.
    """
    data = request.get_json(silent=True) or {}
    reference = date.fromisoformat(get_payment_date())
    try:
        moment = integrity.settlement_moment(datetime.now(), data.get('payment_date'), reference)
    except integrity.PayrollError as error:
        return jsonify({"success": False, "code": error.code}), error.status
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            payment,created=integrity.settle(conn,g.tenant_id,id,g.user_id,moment)
            payment_date=payment['settled_at']

            if hasattr(payment_date, 'isoformat'):
                payment_date = payment_date.isoformat()

            conn.commit()
            write_audit("payroll.finalize", "payroll", id)
            return jsonify({
                "success": True,
                "message": "Payment processed successfully",
                "payment_date": payment_date
            }), 200
    except integrity.PayrollError as error:
        conn.rollback(); return jsonify({"success":False,"code":error.code,"message":integrity.message(error.code)}),error.status
    except Exception:
        conn.rollback()
        current_app.logger.exception("payroll_action_failed")
        return jsonify({"success": False, "message": "Payroll is temporarily unavailable. Please try again."}), 500
    finally:
        conn.close()


@admin_payroll_bp.route('/<int:id>/payment-date', methods=['PATCH'])
@require_permission("payroll.finalize")
def set_payment_date(id):
    """Record or correct the settlement date of an already paid payroll record."""
    data = request.get_json(silent=True) or {}
    reference = date.fromisoformat(get_payment_date())
    try:
        day = integrity.payment_day(data.get('payment_date'), reference)
    except integrity.PayrollError as error:
        return jsonify({"success": False, "code": error.code}), error.status
    conn = get_db_connection()
    try:
        recorded = integrity.reschedule(conn,g.tenant_id,id,g.user_id,day)
        conn.commit()
        write_audit("payroll.payment_date", "payroll", id, metadata={"payment_date": recorded})
        return jsonify({"success": True, "message": "Payment date updated", "payment_date": recorded}), 200
    except integrity.PayrollError as error:
        conn.rollback(); return jsonify({"success":False,"code":error.code}),error.status
    except Exception:
        conn.rollback()
        return jsonify({"success": False, "message": "Payroll unavailable"}), 500
    finally:
        conn.close()


@admin_payroll_bp.route('/process-all', methods=['POST'])
@require_permission("payroll.finalize")
def process_all_payroll():
    data = request.json or {}
    month = data.get('month', datetime.today().strftime('%Y-%m'))
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            integrity.month(month)
            cursor.execute("SELECT id FROM payroll WHERE tenant_id=%s AND month=%s AND status IN ('Pending','Finalized') ORDER BY id FOR UPDATE",(g.tenant_id,month))
            identifiers=[row['id'] for row in cursor.fetchall()]
            count=0
            for identifier in identifiers:
                _,created=integrity.settle(conn,g.tenant_id,identifier,g.user_id,datetime.now())
                count += int(created)
            conn.commit()
            write_audit("payroll.finalize.bulk", "payroll", metadata={"month": month, "count": count})
            return jsonify({"success": True, "message": f"{count} payments processed", "count": count}), 200
    except integrity.PayrollError as error:
        conn.rollback(); return jsonify({"success":False,"code":error.code,"message":integrity.message(error.code)}),error.status
    except Exception:
        conn.rollback()
        current_app.logger.exception("payroll_action_failed")
        return jsonify({"success": False, "message": "Payroll is temporarily unavailable. Please try again."}), 500
    finally:
        conn.close()


@admin_payroll_bp.route('/<int:id>/finalize',methods=['POST'])
@require_permission('payroll.finalize')
def finalize_payroll(id):
    conn=get_db_connection()
    try:
        row=integrity.finalize(conn,g.tenant_id,id,g.user_id,datetime.now())
        conn.commit()
        return jsonify(success=True,data={'id':id,'status':row['status']}),200
    except integrity.PayrollError as error:
        conn.rollback(); return jsonify(success=False,code=error.code,message=integrity.message(error.code)),error.status
    finally: conn.close()


@admin_payroll_bp.route('/<int:id>/adjustments',methods=['GET','POST'])
@require_permission('payroll.manage')
def payroll_adjustments(id):
    conn=get_db_connection()
    try:
        integrity.payroll(conn,g.tenant_id,id)
        cursor=conn.cursor()
        if request.method=='POST':
            data=request.get_json(silent=True) or {}
            identifier=integrity.adjust(conn,g.tenant_id,id,g.user_id,data.get('adjustment_type'),data.get('amount'),data.get('reason'))
            conn.commit()
            return jsonify(success=True,data={'id':identifier}),201
        cursor.execute('SELECT id,payroll_id,adjustment_type,amount,reason,created_by,created_at FROM payroll_adjustments WHERE tenant_id=%s AND payroll_id=%s ORDER BY id',(g.tenant_id,id))
        rows=cursor.fetchall(); cursor.close()
        for row in rows: row['amount']=float(row['amount'])
        return jsonify(success=True,data=rows),200
    except integrity.PayrollError as error:
        conn.rollback(); return jsonify(success=False,code=error.code,message=integrity.message(error.code)),error.status
    finally: conn.close()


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
                    SUM(CASE WHEN p.status = 'Paid'    THEN 1 ELSE 0 END) as paid_count,
                    SUM(CASE WHEN p.status = 'Pending' THEN 1 ELSE 0 END) as pending_count,
                    SUM(p.net_salary)  as total_payroll,
                    SUM(p.deductions)  as total_deductions
                FROM payroll p
                JOIN employees e ON p.employee_id=e.id AND p.tenant_id=e.tenant_id
                WHERE p.month=%s AND p.tenant_id=%s AND e.status != 'Terminated'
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
    except Exception:
        logger.exception("Failed to fetch payroll summary")
        return payroll_unavailable()
    finally:
        conn.close()
