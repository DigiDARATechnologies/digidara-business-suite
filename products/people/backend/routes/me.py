from flask import Blueprint, g, jsonify

from db import get_db_connection

me_bp = Blueprint("me", __name__)


def _employee_required():
    return getattr(g, "employee_id", None)


from serializers.employee_serializer import serialize_me_profile


@me_bp.route("/profile", methods=["GET"])
def profile():
    if not _employee_required(): return jsonify({"success": False, "message": "Employee profile unavailable"}), 404
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM employees WHERE id=%s AND tenant_id=%s", (g.employee_id, g.tenant_id))
        employee = cursor.fetchone()
        return (jsonify({"success": True, "data": serialize_me_profile(employee)}), 200) if employee else (jsonify({"success": False, "message": "Not found"}), 404)
    finally: cursor.close(); conn.close()


@me_bp.route("/attendance", methods=["GET"])
def attendance():
    if not _employee_required(): return jsonify({"success": False, "message": "Employee profile unavailable"}), 404
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM attendance WHERE employee_id=%s AND tenant_id=%s ORDER BY date DESC", (g.employee_id, g.tenant_id))
        return jsonify({"success": True, "data": cursor.fetchall()})
    finally: cursor.close(); conn.close()


@me_bp.route("/leave", methods=["GET"])
def leave():
    if not _employee_required(): return jsonify({"success": False, "message": "Employee profile unavailable"}), 404
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM leave_requests WHERE employee_id=%s AND tenant_id=%s ORDER BY created_at DESC", (g.employee_id, g.tenant_id))
        return jsonify({"success": True, "data": cursor.fetchall()})
    finally: cursor.close(); conn.close()


@me_bp.route("/documents", methods=["GET"])
def documents():
    if not _employee_required(): return jsonify({"success": False, "message": "Employee profile unavailable"}), 404
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id,document_name,uploaded_at FROM employee_documents WHERE employee_id=%s AND tenant_id=%s", (g.employee_id, g.tenant_id))
        return jsonify({"success": True, "data": cursor.fetchall()})
    finally: cursor.close(); conn.close()
