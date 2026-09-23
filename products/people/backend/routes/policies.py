from flask import Blueprint, g, jsonify, request

from authorization import require_permission
from db import get_db_connection
from services.audit_service import close_safely, write_audit
from routes.content_attachments import attachment_response, remove_upload, save_upload, validate_upload

policies_bp = Blueprint("policies", __name__)


def _body(data):
    data = data or {}; title = str(data.get("title", "")).strip(); content = str(data.get("content", "")).strip()
    if not title or len(title) > 255 or not content or len(content) > 20000: return None
    return title, content


@policies_bp.route("", methods=["GET"])
@policies_bp.route("/", methods=["GET"])
@require_permission("policies.read")
def list_policies():
    manage = "policies.manage" in getattr(g, "permissions", ()) or "*" in getattr(g, "permissions", ())
    query = "SELECT id,title,content,is_published,attachment_name,created_at,updated_at FROM company_policies WHERE tenant_id=%s"
    if not manage: query += " AND is_published=TRUE"
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(query + " ORDER BY updated_at DESC,id DESC", (g.tenant_id,))
        return jsonify(success=True, data=cursor.fetchall())
    finally: close_safely(cursor, conn)


@policies_bp.route("", methods=["POST"])
@policies_bp.route("/", methods=["POST"])
@require_permission("policies.manage")
def create_policy():
    body = _body(request.get_json(silent=True))
    if not body: return jsonify(success=False, message="Title and content are required."), 400
    conn = get_db_connection(); cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO company_policies (tenant_id,title,content,is_published) VALUES (%s,%s,%s,FALSE)", (g.tenant_id, *body)); policy_id=cursor.lastrowid
        conn.commit(); write_audit("policy.create", "company_policy", policy_id)
        return jsonify(success=True, data={"id": policy_id, "title": body[0], "content": body[1], "is_published": False}), 201
    except Exception:
        conn.rollback(); raise
    finally: close_safely(cursor, conn)


@policies_bp.route("/<int:policy_id>", methods=["PUT"])
@require_permission("policies.manage")
def update_policy(policy_id):
    body = _body(request.get_json(silent=True))
    if not body: return jsonify(success=False, message="Title and content are required."), 400
    conn=get_db_connection(); cursor=conn.cursor()
    try:
        cursor.execute("UPDATE company_policies SET title=%s,content=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", (*body, policy_id, g.tenant_id))
        if not cursor.rowcount: return jsonify(success=False,message="Not found"),404
        conn.commit(); write_audit("policy.update","company_policy",policy_id); return jsonify(success=True)
    except Exception:
        conn.rollback(); raise
    finally: close_safely(cursor,conn)


@policies_bp.route("/<int:policy_id>/published", methods=["PUT"])
@require_permission("policies.manage")
def set_policy_published(policy_id):
    published=(request.get_json(silent=True) or {}).get("is_published")
    if type(published) is not bool:return jsonify(success=False,message="is_published must be boolean."),400
    conn=get_db_connection();cursor=conn.cursor()
    try:
        cursor.execute("UPDATE company_policies SET is_published=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s",(published,policy_id,g.tenant_id))
        if not cursor.rowcount:return jsonify(success=False,message="Not found"),404
        conn.commit();write_audit("policy.publish" if published else "policy.deactivate","company_policy",policy_id);return jsonify(success=True)
    except Exception:
        conn.rollback();raise
    finally:close_safely(cursor,conn)


@policies_bp.route("/<int:policy_id>", methods=["DELETE"])
@require_permission("policies.manage")
def delete_policy(policy_id):
    conn=get_db_connection(); cursor=conn.cursor(dictionary=True); removed=None
    try:
        cursor.execute("SELECT attachment_path FROM company_policies WHERE id=%s AND tenant_id=%s FOR UPDATE", (policy_id,g.tenant_id)); item=cursor.fetchone()
        if not item: return jsonify(success=False,message="Not found"),404
        cursor.execute("DELETE FROM company_policies WHERE id=%s AND tenant_id=%s", (policy_id,g.tenant_id))
        conn.commit(); removed=item["attachment_path"]; write_audit("policy.delete","company_policy",policy_id)
        return jsonify(success=True)
    except Exception:
        conn.rollback(); raise
    finally:
        remove_upload(removed); close_safely(cursor,conn)


@policies_bp.route("/<int:policy_id>/attachment", methods=["POST"])
@require_permission("policies.manage")
def upload_policy_attachment(policy_id):
    validated, response, status = validate_upload(request.files.get("file"))
    if response: return response, status
    name, extension, size = validated; conn=get_db_connection(); cursor=conn.cursor(dictionary=True)
    stored = None
    try:
        cursor.execute("SELECT attachment_path FROM company_policies WHERE id=%s AND tenant_id=%s FOR UPDATE", (policy_id,g.tenant_id)); current=cursor.fetchone()
        if not current: return jsonify(success=False,message="Not found"),404
        stored=save_upload(request.files["file"], extension)
        cursor.execute("UPDATE company_policies SET attachment_name=%s,attachment_path=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", (name,stored,policy_id,g.tenant_id)); conn.commit()
        remove_upload(current["attachment_path"]); write_audit("policy.attachment.upload","company_policy",policy_id,metadata={"size":size})
        return jsonify(success=True,data={"attachment_name":name})
    except Exception:
        conn.rollback(); remove_upload(stored); raise
    finally: close_safely(cursor,conn)


@policies_bp.route("/<int:policy_id>/attachment", methods=["GET"])
@require_permission("policies.read")
def view_policy_attachment(policy_id):
    manage = "policies.manage" in getattr(g, "permissions", ()) or "*" in getattr(g, "permissions", ())
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        query = "SELECT attachment_name,attachment_path FROM company_policies WHERE id=%s AND tenant_id=%s"
        if not manage: query += " AND is_published=TRUE"
        cursor.execute(query, (policy_id, g.tenant_id)); item = cursor.fetchone()
        if not item: return jsonify(success=False, message="Not found"), 404
        write_audit("policy.attachment.view", "company_policy", policy_id); return attachment_response(item["attachment_path"], item["attachment_name"])
    finally: close_safely(cursor, conn)


@policies_bp.route("/<int:policy_id>/attachment", methods=["DELETE"])
@require_permission("policies.manage")
def delete_policy_attachment(policy_id):
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True); removed = None
    try:
        cursor.execute("SELECT attachment_path FROM company_policies WHERE id=%s AND tenant_id=%s FOR UPDATE", (policy_id, g.tenant_id)); item = cursor.fetchone()
        if not item: return jsonify(success=False, message="Not found"), 404
        cursor.execute("UPDATE company_policies SET attachment_name=NULL,attachment_path=NULL,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND tenant_id=%s", (policy_id, g.tenant_id))
        conn.commit(); removed = item["attachment_path"]; write_audit("policy.attachment.delete", "company_policy", policy_id)
        return jsonify(success=True)
    except Exception:
        conn.rollback(); raise
    finally:
        remove_upload(removed); close_safely(cursor, conn)
