from authorization import require_permission
from flask import Blueprint, request, jsonify, g
from db import get_db_connection
import logging
import mysql.connector
import datetime
from authorization import can_access_employee, has_permission

activity_bp = Blueprint('activity', __name__)
logger = logging.getLogger(__name__)

# --- ADMIN: ASSIGN TASK (Step 2) ---
@activity_bp.route('', methods=['POST'])
@activity_bp.route('/', methods=['POST'])
@require_permission("employee.update")
def assign_task():
    data = request.json
    employee_id = data.get('employee_id')
    task_title = data.get('task_title')
    deadline = data.get('deadline')
    
    if not all([employee_id, task_title, deadline]):
        return jsonify({"success": False, "message": "Missing required fields"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        insert_query = """
        INSERT INTO activity (tenant_id, employee_id, task_title, deadline, status, created_at)
        SELECT %s, id, %s, %s, 'pending', NOW() FROM employees WHERE id=%s AND tenant_id=%s
        """
        cursor.execute(insert_query, (g.tenant_id, task_title, deadline, employee_id, g.tenant_id))
        if cursor.rowcount != 1: return jsonify({"success": False, "message": "Employee not found"}), 404
        conn.commit()
        
        cursor.close()
        conn.close()
        return jsonify({"success": True, "message": "Task assigned successfully"}), 201
    except mysql.connector.Error:
        logger.exception('task_assign_failed')
        return jsonify({"success": False, "message": "Unable to assign the task right now."}), 500

# --- EMPLOYEE: GET MY TASKS (Step 3) ---
@activity_bp.route('/employee/<int:employee_id>', methods=['GET'])
def get_employee_tasks(employee_id):
    if not can_access_employee(employee_id): return jsonify({"success": False, "message": "Not found"}), 404
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        query = """
        SELECT id, task_title, deadline, status, completion_note, completed_at, created_at 
        FROM activity 
        WHERE employee_id=%s AND tenant_id=%s
        ORDER BY deadline ASC
        """
        cursor.execute(query, (employee_id, g.tenant_id))
        tasks = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        # Add overdue status logic for frontend (Step 7)
        today = datetime.date.today()
        for task in tasks:
            # deadline is a date object from mysql
            if task['status'] == 'pending' and task['deadline'] < today:
                task['is_overdue'] = True
            else:
                task['is_overdue'] = False
                
        return jsonify({"success": True, "data": tasks}), 200
    except mysql.connector.Error:
        logger.exception('employee_tasks_failed')
        return jsonify({"success": False, "message": "Unable to load tasks right now."}), 500

# --- EMPLOYEE: MARK AS DONE (Step 4 & 5) ---
@activity_bp.route('/<int:task_id>/complete', methods=['PUT'])
def complete_task(task_id):
    data = request.json
    completion_note = data.get('completion_note')
    
    if not completion_note or len(completion_note.strip()) < 5:
        return jsonify({"success": False, "message": "Completion note is required (min 5 characters)"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        update_query = """
        UPDATE activity 
        SET status = 'completed', 
            completion_note = %s, 
            completed_at = NOW(),
            updated_at = NOW()
        WHERE id=%s AND tenant_id=%s AND (%s OR employee_id=%s)
        """
        cursor.execute(update_query, (completion_note, task_id, g.tenant_id, has_permission('employee.read'), g.employee_id))
        if cursor.rowcount != 1: return jsonify({"success": False, "message": "Not found"}), 404
        conn.commit()
        
        cursor.close()
        conn.close()
        return jsonify({"success": True, "message": "Task marked as completed"}), 200
    except mysql.connector.Error:
        logger.exception('task_complete_failed')
        return jsonify({"success": False, "message": "Unable to update the task right now."}), 500

# --- ADMIN: VIEW ALL ACTIVITIES (Step 5) ---
@activity_bp.route('/admin/all', methods=['GET'])
@require_permission("employee.read")
def get_all_activities():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        query = """
        SELECT e.first_name, e.last_name, e.employee_number, a.id, a.employee_id, a.task_title, a.deadline, a.status, a.completion_note, a.completed_at, a.created_at
        FROM activity a
        JOIN employees e ON a.employee_id=e.id AND a.tenant_id=e.tenant_id
        WHERE a.tenant_id=%s
        ORDER BY a.created_at DESC
        """
        cursor.execute(query, (g.tenant_id,))
        activities = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        today = datetime.date.today()
        for activity in activities:
            activity['employee_name'] = f"{activity['first_name']} {activity['last_name']}".strip()
            if activity['status'] == 'pending' and activity['deadline'] < today:
                activity['is_overdue'] = True
            else:
                activity['is_overdue'] = False
                
        return jsonify({"success": True, "data": activities}), 200
    except mysql.connector.Error:
        logger.exception('admin_activities_failed')
        return jsonify({"success": False, "message": "Unable to load activities right now."}), 500
