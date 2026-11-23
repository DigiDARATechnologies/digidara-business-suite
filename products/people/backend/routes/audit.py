from flask import Blueprint, jsonify, request, g
from authorization import require_permission, has_permission
from db import get_db_connection
from services.audit_service import close_safely

audit_bp = Blueprint('audit', __name__)


@audit_bp.route('/audit-logs', methods=['GET'])
@audit_bp.route('/logs', methods=['GET'])
def get_audit_logs():
    """Retrieve immutable, append-only tenant audit events with pagination and filtering.

    Restricted to COMPANY_ADMIN and PLATFORM_SUPER_ADMIN.
    """
    user_role = getattr(g, "user_role", "")
    if user_role not in ("PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN") and not has_permission("audit.read"):
        return jsonify({"success": False, "message": "Access denied"}), 403

    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "error": "Database error"}), 500

    cursor = conn.cursor(dictionary=True)
    try:
        page = max(1, int(request.args.get("page", 1)))
        page_size = min(100, max(1, int(request.args.get("page_size", 25))))
        offset = (page - 1) * page_size

        action_filter = request.args.get("action", "").strip()
        resource_type = request.args.get("resource_type", "").strip()
        actor_id = request.args.get("actor_id", "").strip()
        date_from = request.args.get("date_from", "").strip()
        date_to = request.args.get("date_to", "").strip()

        conditions = []
        params = []

        # Scope by tenant unless PLATFORM_SUPER_ADMIN explicitly queries without it
        if user_role != "PLATFORM_SUPER_ADMIN" or g.tenant_id:
            conditions.append("a.tenant_id = %s")
            params.append(g.tenant_id)

        if action_filter:
            conditions.append("a.action LIKE %s")
            params.append(f"%{action_filter}%")

        if resource_type:
            conditions.append("a.resource_type = %s")
            params.append(resource_type)

        if actor_id and actor_id.isdigit():
            conditions.append("a.actor_id = %s")
            params.append(int(actor_id))

        if date_from:
            conditions.append("a.created_at >= %s")
            params.append(f"{date_from} 00:00:00")

        if date_to:
            conditions.append("a.created_at <= %s")
            params.append(f"{date_to} 23:59:59")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        # Total count
        cursor.execute(f"SELECT COUNT(*) as total FROM audit_events a {where_clause}", tuple(params))
        total_res = cursor.fetchone()
        total = total_res["total"] if total_res else 0

        # Query logs joined with users
        cursor.execute(f"""
            SELECT a.id, a.tenant_id, a.actor_id, a.action, a.resource_type, a.resource_id,
                   a.result, a.ip_address, a.created_at, a.metadata,
                   u.email as actor_email, u.username as actor_name
            FROM audit_events a
            LEFT JOIN users u ON u.id = a.actor_id
            {where_clause}
            ORDER BY a.created_at DESC, a.id DESC
            LIMIT %s OFFSET %s
        """, tuple(params) + (page_size, offset))
        logs = cursor.fetchall()

        # Format dates
        for item in logs:
            if item.get("created_at"):
                item["created_at"] = item["created_at"].isoformat()

        return jsonify({
            "success": True,
            "data": logs,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": -(-total // page_size) if page_size else 1
            }
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        close_safely(cursor, conn)
