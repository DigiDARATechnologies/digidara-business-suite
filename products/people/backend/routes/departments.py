from flask import Blueprint, g, jsonify, request

from authorization import require_permission
from db import get_db_connection
from services.audit_service import close_safely, write_audit
from services.workforce_validation import ValidationError, validate_department_name

departments_bp = Blueprint("departments", __name__)


def _name(data):
    if not isinstance(data, dict):
        raise ValidationError("Expected an object.")
    return validate_department_name((data or {}).get("name"))


@departments_bp.route("", methods=["GET"])
@departments_bp.route("/", methods=["GET"])
@require_permission("department.read")
def list_departments():
    include_inactive = request.args.get("include_inactive") == "true"
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        query = "SELECT id,name,is_active,created_at,updated_at FROM departments WHERE tenant_id=%s"
        if not include_inactive:
            query += " AND is_active=TRUE"
        cursor.execute(query + " ORDER BY name", (g.tenant_id,))
        return jsonify(success=True, data=cursor.fetchall())
    finally:
        close_safely(cursor, conn)


@departments_bp.route("", methods=["POST"])
@departments_bp.route("/", methods=["POST"])
@require_permission("department.manage")
def create_department():
    try:
        name = _name(request.get_json(silent=True))
    except ValidationError as error:
        return jsonify(success=False, message=str(error)), 400
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id,is_active FROM departments WHERE tenant_id=%s AND LOWER(name)=LOWER(%s) FOR UPDATE", (g.tenant_id, name))
        existing = cursor.fetchone()
        if existing:
            if existing["is_active"]:
                return jsonify(success=False, message="Department already exists."), 409
            cursor.execute("UPDATE departments SET is_active=TRUE,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", (existing["id"], g.tenant_id))
            department_id = existing["id"]
        else:
            cursor.execute("INSERT INTO departments (tenant_id,name,is_active) VALUES (%s,%s,TRUE)", (g.tenant_id, name))
            department_id = cursor.lastrowid
        conn.commit(); write_audit("department.create", "department", department_id)
        return jsonify(success=True, data={"id": department_id, "name": name, "is_active": True}), 201
    except Exception:
        conn.rollback(); raise
    finally:
        close_safely(cursor, conn)


@departments_bp.route("/<int:department_id>", methods=["PUT"])
@require_permission("department.manage")
def update_department(department_id):
    try:
        name = _name(request.get_json(silent=True))
    except ValidationError as error:
        return jsonify(success=False, message=str(error)), 400
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id,name FROM departments WHERE id=%s AND tenant_id=%s FOR UPDATE", (department_id, g.tenant_id))
        current = cursor.fetchone()
        if not current: return jsonify(success=False, message="Not found"), 404
        cursor.execute("SELECT id FROM departments WHERE tenant_id=%s AND LOWER(name)=LOWER(%s) AND id<>%s", (g.tenant_id, name, department_id))
        if cursor.fetchone(): return jsonify(success=False, message="Department already exists."), 409
        cursor.execute("UPDATE departments SET name=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", (name, department_id, g.tenant_id))
        cursor.execute("UPDATE employees SET department=%s WHERE tenant_id=%s AND department_id=%s", (name, g.tenant_id, department_id))
        conn.commit(); write_audit("department.update", "department", department_id)
        return jsonify(success=True, data={"id": department_id, "name": name})
    except Exception:
        conn.rollback(); raise
    finally:
        close_safely(cursor, conn)


@departments_bp.route("/<int:department_id>/active", methods=["PUT"])
@require_permission("department.manage")
def set_department_active(department_id):
    active = (request.get_json(silent=True) or {}).get("is_active")
    if type(active) is not bool: return jsonify(success=False, message="is_active must be boolean."), 400
    conn = get_db_connection(); cursor = conn.cursor()
    try:
        cursor.execute("UPDATE departments SET is_active=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", (active, department_id, g.tenant_id))
        if not cursor.rowcount: return jsonify(success=False, message="Not found"), 404
        conn.commit(); write_audit("department.deactivate" if not active else "department.activate", "department", department_id)
        return jsonify(success=True, data={"id": department_id, "is_active": active})
    except Exception:
        conn.rollback(); raise
    finally:
        close_safely(cursor, conn)
