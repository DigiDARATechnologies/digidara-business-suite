from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from authorization import can_access_employee, require_permission
from services import payroll_integrity as integrity
from datetime import datetime

payments_bp = Blueprint('payments', __name__)
# --- EMPLOYEE PAYMENTS ---
@payments_bp.route('', methods=['GET'])
@payments_bp.route('/', methods=['GET'])
@require_permission("payroll.read")
def get_payments():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = """
        SELECT p.id, e.first_name, e.last_name, p.month, 
               p.basic_salary, p.bonus, p.deductions, p.net_salary, p.status as payment_status
        FROM payments p
        JOIN employees e ON p.employee_id=e.id AND p.tenant_id=e.tenant_id
        WHERE p.tenant_id=%s AND e.status != 'Terminated'
        ORDER BY p.month DESC
    """
    cursor.execute(query, (g.tenant_id,))
    payments = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify({'success': True, 'data': payments})

@payments_bp.route('', methods=['POST'])
@payments_bp.route('/', methods=['POST'])
@require_permission("payroll.manage")
def create_payment():
    data = request.get_json(silent=True) or {}
    payroll_id=data.get('payroll_id')
    if type(payroll_id) is not int:
        return jsonify({'success':False,'code':'PAYROLL_REQUIRED'}),400
    conn = get_db_connection()
    try:
        payment,created=integrity.settle(conn,g.tenant_id,payroll_id,g.user_id,datetime.now())
        conn.commit()
        return jsonify({'success':True,'message':'Payment settled','payment_id':payment['id'],'created':created})
    except integrity.PayrollError as error:
        conn.rollback(); return jsonify({'success':False,'code':error.code}),error.status
    finally: conn.close()

@payments_bp.route('/employee/<int:emp_id>', methods=['GET'])
def get_employee_payments(emp_id):
    if not can_access_employee(emp_id, "payroll.self.read", "payroll.read"):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM payments WHERE employee_id=%s AND tenant_id=%s ORDER BY month DESC", (emp_id, g.tenant_id))
    records = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify({'success': True, 'data': records})
