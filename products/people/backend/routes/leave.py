from flask import Blueprint, request, jsonify, g
from db import get_db_connection
from services.whatsapp_service import WhatsAppService
from datetime import datetime, timedelta
from company_holidays import company_holiday_dates
from authorization import can_access_employee, has_permission

leave_bp = Blueprint('leave', __name__)

@leave_bp.route('/apply', methods=['POST'])
def apply_leave():
    data = request.get_json(silent=True) or {}
    requested_employee_id = data.get('employee_id')

    # PBA-01: Reject non-integer employee IDs before any lookup
    if requested_employee_id is not None:
        if type(requested_employee_id) is not int:
            return jsonify({'success': False, 'message': 'Not found'}), 404

    employee_id = requested_employee_id if has_permission('employee.read') else getattr(g, 'employee_id', None)
    if not employee_id or (requested_employee_id and not can_access_employee(requested_employee_id)):
        return jsonify({'success': False, 'message': 'Not found'}), 404

    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Database connection error'}), 500

    cursor = conn.cursor(dictionary=True)
    try:
        # PBA-01: Ensure employee exists and belongs to the authenticated tenant BEFORE any write or notification
        cursor.execute("SELECT id, first_name, last_name FROM employees WHERE id = %s AND tenant_id = %s", (employee_id, g.tenant_id))
        employee_record = cursor.fetchone()
        if not employee_record:
            return jsonify({'success': False, 'message': 'Employee not found'}), 404
    finally:
        cursor.close()
        conn.close()
    
    required_fields = ['leave_type', 'start_date', 'end_date', 'reason', 'contact_number']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'success': False, 'message': f'Missing required field: {field}'}), 400
    if data.get('total_days') is None:
        return jsonify({'success': False, 'message': 'Missing required field: total_days'}), 400

    try:
        leave_start = datetime.strptime(str(data.get('start_date'))[:10], '%Y-%m-%d').date()
        leave_end = datetime.strptime(str(data.get('end_date'))[:10], '%Y-%m-%d').date()
        if leave_end < leave_start:
            return jsonify({'success': False, 'message': 'End date cannot be before start date.'}), 400
    except (TypeError, ValueError):
        return jsonify({'success': False, 'message': 'Leave dates must use YYYY-MM-DD format.'}), 400

    holiday_dates = company_holiday_dates(leave_start, leave_end)
    requested_total = float(data.get('total_days') or 0)
    if requested_total == 0.5 and leave_start == leave_end:
        total_days = 0 if leave_start in holiday_dates else 0.5
    else:
        current = leave_start
        total_days = 0
        while current <= leave_end:
            if current not in holiday_dates:
                total_days += 1
            current += timedelta(days=1)

    if total_days <= 0:
        return jsonify({
            'success': False,
            'message': 'The selected date range contains only company holidays; leave is not required.'
        }), 400
            
    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Database connection error'}), 500
        
    cursor = conn.cursor()
    
    try:
        query = """
            INSERT INTO leave_requests 
            (tenant_id, employee_id, leave_type, start_date, end_date, total_days, reason, contact_number)
            SELECT %s, id, %s, %s, %s, %s, %s, %s
            FROM employees WHERE id=%s AND tenant_id=%s
        """
        values = (
            g.tenant_id,
            data.get('leave_type'),
            data.get('start_date'),
            data.get('end_date'),
            total_days,
            data.get('reason'),
            data.get('contact_number'),
            employee_id,
            g.tenant_id,
        )

        cursor.execute(query, values)
        if cursor.rowcount != 1:
            conn.rollback()
            return jsonify({'success': False, 'message': 'Employee not found'}), 404
        leave_request_id = cursor.lastrowid
        conn.commit()

        whatsapp_sent = False
        whatsapp_message = "WhatsApp notification skipped."
        try:
            employee_cursor = conn.cursor(dictionary=True)
            employee_cursor.execute(
                """
                SELECT first_name, last_name
                FROM employees
                WHERE id = %s AND tenant_id=%s
                """,
                (employee_id, g.tenant_id)
            )
            employee = employee_cursor.fetchone() or {}
            employee_cursor.close()
            employee_name = (
                f"{employee.get('first_name', '')} {employee.get('last_name', '')}"
            ).strip() or f"Employee #{data.get('employee_id')}"

            whatsapp_sent, whatsapp_message = WhatsAppService.send_leave_application_alert({
                'request_id': leave_request_id,
                'employee_name': employee_name,
                'leave_type': data.get('leave_type'),
                'start_date': data.get('start_date'),
                'end_date': data.get('end_date'),
                'total_days': total_days,
                'reason': data.get('reason'),
                'contact_number': data.get('contact_number'),
            })
            if whatsapp_sent:
                print(f"--- [WHATSAPP] Leave alert sent for request #{leave_request_id} ---")
            else:
                print(f"--- [WHATSAPP] Leave alert not sent: {whatsapp_message} ---")
        except Exception as whatsapp_error:
            whatsapp_message = "WhatsApp notification unavailable."
            print(f"--- [WHATSAPP] Leave alert failed: {whatsapp_message} ---")
        
        return jsonify({
            'success': True, 
            'message': 'Leave request submitted successfully.\nYour request is waiting for admin approval.',
            'leave_request_id': leave_request_id,
            'whatsapp_sent': whatsapp_sent
        })
        
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"❌ LEAVE APPLICATION ERROR: {e}\n{error_details}")
        conn.rollback()
        return jsonify({'success': False, 'message': f'Server Error: {str(e)}'}), 500
    finally:
        cursor.close()
        conn.close()

@leave_bp.route('/history/<int:employee_id>', methods=['GET'])
def get_leave_history(employee_id):
    if not can_access_employee(employee_id):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Database connection error'}), 500
    cursor = conn.cursor(dictionary=True)
    try:
        query = """
            SELECT id, leave_type, start_date, end_date, total_days, reason, status, admin_remark, created_at
            FROM leave_requests
            WHERE employee_id = %s AND tenant_id=%s
            ORDER BY created_at DESC
        """
        cursor.execute(query, (employee_id, g.tenant_id))
        history = cursor.fetchall()
        return jsonify({'success': True, 'data': history})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@leave_bp.route('/stats/<int:employee_id>', methods=['GET'])
def get_leave_stats(employee_id):
    if not can_access_employee(employee_id):
        return jsonify({'success': False, 'message': 'Not found'}), 404
    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Database connection error'}), 500
    cursor = conn.cursor(dictionary=True)
    try:
        # Get count of pending Requests
        cursor.execute("SELECT COUNT(*) as count FROM leave_requests WHERE employee_id=%s AND tenant_id=%s AND status='Pending'", (employee_id, g.tenant_id))
        pending = cursor.fetchone()['count']
        
        return jsonify({'success': True, 'data': {'pending': pending}})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@leave_bp.route('/cancel/<int:leave_id>', methods=['DELETE'])
def cancel_leave(leave_id):
    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Database connection error'}), 500
    cursor = conn.cursor()
    try:
        # Only allow cancelling Pending leaves
        if has_permission('employee.read'):
            query = "DELETE FROM leave_requests WHERE id=%s AND tenant_id=%s AND status='Pending'"
            params = (leave_id, g.tenant_id)
        else:
            query = "DELETE FROM leave_requests WHERE id=%s AND tenant_id=%s AND employee_id=%s AND status='Pending'"
            params = (leave_id, g.tenant_id, g.employee_id)
        cursor.execute(query, params)
        conn.commit()
        
        if cursor.rowcount == 0:
            return jsonify({'success': False, 'message': 'Leave request either not found or already processed.'}), 400
            
        return jsonify({'success': True, 'message': 'Leave application cancelled successfully.'})
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()
