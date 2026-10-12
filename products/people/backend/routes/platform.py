import json
import math
import hashlib
import re
import secrets
from datetime import timedelta
from functools import wraps

from services.plan_service import trial_values
from flask import Blueprint, g, jsonify, request

from db import get_db_connection
from services.audit_service import close_safely, write_audit
from services.activation_delivery import deliver_activation
from services.employee_numbers import next_employee_number
from services.password_policy import hash_password
from services.tenant_deletion import delete_tenant_data
from services.tenant_file_cleanup import CONTENT, DOCUMENT, PROFILE, retry_cleanup, schedule
from services.workforce_validation import EMAIL_RE, ValidationError, generated_username, validate_employee_payload
from session_security import revoke_user_sessions


platform_bp = Blueprint("platform", __name__)

PLATFORM_ROLE = "PLATFORM_SUPER_ADMIN"
TENANT_STATUSES = frozenset({"ACTIVE", "SUSPENDED"})
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def require_platform_super_admin(func):
    """Platform operations must never be authorized by tenant-admin permissions."""
    @wraps(func)
    def wrapped(*args, **kwargs):
        if getattr(g, "user_role", None) != PLATFORM_ROLE:
            return jsonify({
                "success": False,
                "error": "Platform administrator access required",
                "code": "PLATFORM_ADMIN_REQUIRED",
            }), 403
        return func(*args, **kwargs)
    return wrapped


def _positive_int(value, default, maximum=None):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    parsed = max(1, parsed)
    return min(parsed, maximum) if maximum else parsed


def _serialize(row):
    if not row:
        return row
    result = dict(row)
    for key, value in tuple(result.items()):
        if isinstance(value, timedelta):
            total_minutes = int(value.total_seconds() // 60)
            result[key] = f"{total_minutes // 60:02d}:{total_minutes % 60:02d}"
        elif hasattr(value, "isoformat"):
            result[key] = value.isoformat()
    return result


def _slug(value):
    slug = re.sub(r"[^a-z0-9]+", "-", str(value or "").strip().lower()).strip("-")
    if not slug or len(slug) > 100 or not SLUG_RE.fullmatch(slug):
        raise ValueError("Organization slug must use lowercase letters, numbers, and hyphens.")
    return slug


@platform_bp.route("/organizations", methods=["POST"])
@require_platform_super_admin
def create_organization():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name") or "").strip()
    admin_name = str(data.get("admin_name") or "").strip()
    admin_email = str(data.get("admin_email") or "").strip().lower()
    country = str(data.get("country") or "India").strip()
    timezone = str(data.get("timezone") or "Asia/Kolkata").strip()
    currency = str(data.get("currency") or "INR").strip().upper()
    try:
        slug = _slug(data.get("slug") or name)
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    if not name or len(name) > 255:
        return jsonify({"success": False, "error": "Organization name must contain 1 to 255 characters."}), 400
    if not admin_name or len(admin_name) > 200:
        return jsonify({"success": False, "error": "Administrator name is required."}), 400
    if len(admin_email) > 255 or not EMAIL_RE.fullmatch(admin_email):
        return jsonify({"success": False, "error": "A valid administrator email is required."}), 400
    if not country or len(country) > 100 or not timezone or len(timezone) > 100 or not CURRENCY_RE.fullmatch(currency):
        return jsonify({"success": False, "error": "Country, timezone, or currency is invalid."}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    activation_token = secrets.token_urlsafe(32)
    try:
        cursor.execute("SELECT id FROM tenants WHERE slug=%s", (slug,))
        if cursor.fetchone():
            return jsonify({"success": False, "error": "That organization slug already exists."}), 409
        cursor.execute("""
            INSERT INTO tenants (name,slug,status,country,timezone,currency,plan_code,subscription_status,current_period_end)
            VALUES (%s,%s,'ACTIVE',%s,%s,%s,%s,%s,%s)
        """, (name, slug, country, timezone, currency, *trial_values()))
        tenant_id = cursor.lastrowid
        cursor.execute("INSERT INTO company_profile (tenant_id,company_name) VALUES (%s,%s)", (tenant_id, name))
        parts = admin_name.split(None, 1)
        first_name, last_name = parts[0], parts[1] if len(parts) > 1 else ""
        employee_number = next_employee_number(cursor, tenant_id)
        cursor.execute("""
            INSERT INTO employees
                (tenant_id,employee_number,first_name,last_name,email,designation,department,status)
            VALUES (%s,%s,%s,%s,%s,'Administrator','Administration','Active')
        """, (tenant_id, employee_number, first_name, last_name, admin_email))
        employee_id = cursor.lastrowid
        username = generated_username(first_name, employee_id)
        password_hash = hash_password(secrets.token_urlsafe(32))
        cursor.execute("""
            INSERT INTO users (tenant_id,employee_id,username,email,password_hash,role,account_status)
            VALUES (%s,%s,%s,%s,%s,'Admin','Suspended')
        """, (tenant_id, employee_id, username, admin_email, password_hash))
        user_id = cursor.lastrowid
        cursor.execute("""
            INSERT INTO employee_credentials (tenant_id,employee_id,username,password,role,account_status)
            VALUES (%s,%s,%s,%s,'Admin','Suspended')
        """, (tenant_id, employee_id, username, password_hash))
        cursor.execute("""
            INSERT INTO tenant_memberships (tenant_id,user_id,employee_id,role,status)
            VALUES (%s,%s,%s,'COMPANY_ADMIN','ACTIVATION_REQUIRED')
        """, (tenant_id, user_id, employee_id))
        cursor.execute("""
            INSERT INTO account_activation_tokens (user_id,token_hash,expires_at)
            VALUES (%s,%s,DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 24 HOUR))
        """, (user_id, hashlib.sha256(activation_token.encode()).hexdigest()))
        token_id = cursor.lastrowid
        conn.commit()
    except Exception as error:
        conn.rollback()
        if getattr(error, "errno", None) == 1062:
            return jsonify({"success": False, "error": "The organization, administrator email, or username already exists."}), 409
        raise
    finally:
        close_safely(cursor, conn)

    delivery = deliver_activation(admin_email, activation_token, token_id)
    write_audit("platform.organization.create", "tenant", tenant_id, new_values={"name": name, "slug": slug})
    return jsonify({
        "success": True,
        "message": "Organization created. The administrator activation invitation was sent." if delivery["activation_email_sent"] else "Organization created, but the activation email was not sent.",
        "data": {"id": tenant_id, "name": name, "slug": slug, "admin_email": admin_email},
        **delivery,
    }), 201


@platform_bp.route("/organizations", methods=["GET"])
@require_platform_super_admin
def list_organizations():
    page = _positive_int(request.args.get("page"), 1)
    page_size = _positive_int(request.args.get("page_size"), 20, 100)
    search = str(request.args.get("search") or "").strip()[:200]
    status = str(request.args.get("status") or "").strip().upper()
    if status and status not in {"ACTIVE", "INACTIVE", "SUSPENDED"}:
        return jsonify({"success": False, "error": "Invalid organization status"}), 400

    clauses = []
    params = []
    if search:
        pattern = f"%{search}%"
        clauses.append("""(
            t.name LIKE %s OR t.slug LIKE %s OR EXISTS (
                SELECT 1
                FROM tenant_memberships stm
                JOIN users su ON su.id=stm.user_id
                WHERE stm.tenant_id=t.id
                  AND stm.role IN ('COMPANY_ADMIN','PLATFORM_SUPER_ADMIN')
                  AND su.email LIKE %s
            )
        )""")
        params.extend((pattern, pattern, pattern))
    if status:
        clauses.append("t.status=%s")
        params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(f"SELECT COUNT(*) AS total FROM tenants t {where}", tuple(params))
        total = int((cursor.fetchone() or {}).get("total") or 0)
        offset = (page - 1) * page_size
        cursor.execute(f"""
            SELECT
                t.id, t.name, t.slug, t.status, t.country, t.timezone, t.currency,
                t.created_at, t.updated_at,
                COALESCE(cp.company_name, t.name) AS display_name,
                COALESCE(ec.employee_count, 0) AS employee_count,
                COALESCE(ec.active_employee_count, 0) AS active_employee_count,
                (
                    SELECT u.email
                    FROM tenant_memberships tm
                    JOIN users u ON u.id=tm.user_id
                    WHERE tm.tenant_id=t.id
                      AND tm.role IN ('COMPANY_ADMIN','PLATFORM_SUPER_ADMIN')
                    ORDER BY CASE tm.role WHEN 'COMPANY_ADMIN' THEN 0 ELSE 1 END, tm.id
                    LIMIT 1
                ) AS admin_email,
                (
                    SELECT COALESCE(NULLIF(TRIM(CONCAT_WS(' ', e.first_name, e.last_name)), ''), u.username)
                    FROM tenant_memberships tm
                    JOIN users u ON u.id=tm.user_id
                    LEFT JOIN employees e ON e.id=tm.employee_id AND e.tenant_id=tm.tenant_id
                    WHERE tm.tenant_id=t.id
                      AND tm.role IN ('COMPANY_ADMIN','PLATFORM_SUPER_ADMIN')
                    ORDER BY CASE tm.role WHEN 'COMPANY_ADMIN' THEN 0 ELSE 1 END, tm.id
                    LIMIT 1
                ) AS admin_name
            FROM tenants t
            LEFT JOIN company_profile cp ON cp.tenant_id=t.id
            LEFT JOIN (
                SELECT tenant_id,
                       COUNT(*) AS employee_count,
                       SUM(CASE WHEN LOWER(TRIM(status))='active' THEN 1 ELSE 0 END) AS active_employee_count
                FROM employees
                GROUP BY tenant_id
            ) ec ON ec.tenant_id=t.id
            {where}
            ORDER BY t.created_at DESC, t.id DESC
            LIMIT %s OFFSET %s
        """, (*params, page_size, offset))
        rows = [_serialize(row) for row in cursor.fetchall()]
        for row in rows:
            row["is_current_organization"] = row["id"] == getattr(g, "tenant_id", None)
        for row in rows:
            row["is_current_organization"] = row["id"] == getattr(g, "tenant_id", None)
        return jsonify({
            "success": True,
            "data": rows,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": max(1, math.ceil(total / page_size)),
            },
        })
    finally:
        close_safely(cursor, conn)


@platform_bp.route("/organizations/<int:tenant_id>", methods=["GET"])
@require_platform_super_admin
def get_organization(tenant_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT t.id, t.name, t.slug, t.status, t.country, t.timezone, t.currency,
                   t.created_at, t.updated_at,
                   cp.company_name, cp.address, cp.contact, cp.tax_id, cp.support_email,
                   cp.shift_start, cp.shift_end,
                   COALESCE(ec.employee_count, 0) AS employee_count,
                   COALESCE(ec.active_employee_count, 0) AS active_employee_count
            FROM tenants t
            LEFT JOIN company_profile cp ON cp.tenant_id=t.id
            LEFT JOIN (
                SELECT tenant_id, COUNT(*) AS employee_count,
                       SUM(CASE WHEN LOWER(TRIM(status))='active' THEN 1 ELSE 0 END) AS active_employee_count
                FROM employees GROUP BY tenant_id
            ) ec ON ec.tenant_id=t.id
            WHERE t.id=%s
        """, (tenant_id,))
        organization = cursor.fetchone()
        if not organization:
            return jsonify({"success": False, "error": "Organization not found"}), 404

        cursor.execute("""
            SELECT tm.id AS membership_id, tm.role, tm.status,
                   u.id AS user_id, u.username, u.email, u.account_status,
                   tm.employee_id,
                   COALESCE(NULLIF(TRIM(CONCAT_WS(' ', e.first_name, e.last_name)), ''), u.username) AS name
            FROM tenant_memberships tm
            JOIN users u ON u.id=tm.user_id
            LEFT JOIN employees e ON e.id=tm.employee_id AND e.tenant_id=tm.tenant_id
            WHERE tm.tenant_id=%s
              AND tm.role IN ('PLATFORM_SUPER_ADMIN','COMPANY_ADMIN','HR_ADMIN')
            ORDER BY CASE tm.role
                WHEN 'PLATFORM_SUPER_ADMIN' THEN 0
                WHEN 'COMPANY_ADMIN' THEN 1
                ELSE 2 END, tm.id
        """, (tenant_id,))
        administrators = [_serialize(row) for row in cursor.fetchall()]

        cursor.execute("""
            SELECT id, action, resource_type, resource_id, result, created_at, metadata
            FROM audit_events
            WHERE tenant_id=%s
            ORDER BY created_at DESC, id DESC
            LIMIT 20
        """, (tenant_id,))
        audit_events = []
        for row in cursor.fetchall():
            item = _serialize(row)
            if isinstance(item.get("metadata"), str):
                try:
                    item["metadata"] = json.loads(item["metadata"])
                except (TypeError, ValueError):
                    item["metadata"] = None
            audit_events.append(item)

        return jsonify({
            "success": True,
            "data": {
                "organization": _serialize(organization),
                "administrators": administrators,
                "recent_audit_events": audit_events,
                "is_current_organization": tenant_id == getattr(g, "tenant_id", None),
            },
        })
    finally:
        close_safely(cursor, conn)


@platform_bp.route("/organizations/<int:tenant_id>/status", methods=["PATCH"])
@require_platform_super_admin
def update_organization_status(tenant_id):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status") or "").strip().upper()
    if new_status not in TENANT_STATUSES:
        return jsonify({"success": False, "error": "Status must be ACTIVE or SUSPENDED"}), 400
    if tenant_id == getattr(g, "tenant_id", None):
        return jsonify({
            "success": False,
            "error": "The organization hosting your current platform session cannot be suspended here.",
            "code": "CURRENT_ORGANIZATION_PROTECTED",
        }), 409

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, name, slug, status FROM tenants WHERE id=%s FOR UPDATE", (tenant_id,))
        tenant = cursor.fetchone()
        if not tenant:
            return jsonify({"success": False, "error": "Organization not found"}), 404
        old_status = tenant["status"]
        if old_status != new_status:
            cursor.execute("UPDATE tenants SET status=%s WHERE id=%s", (new_status, tenant_id))
            write_audit(
                "platform.organization.status.update",
                "tenant",
                tenant_id,
                old_values={"status": old_status},
                new_values={"status": new_status},
                metadata={"organization_slug": tenant["slug"]},
                connection=conn,
            )
        conn.commit()
        return jsonify({
            "success": True,
            "message": f"{tenant['name']} is now {new_status.lower()}.",
            "data": {"id": tenant_id, "status": new_status},
        })
    except Exception:
        conn.rollback()
        raise
    finally:
        close_safely(cursor, conn)


@platform_bp.route("/organizations/<int:tenant_id>", methods=["DELETE"])
@require_platform_super_admin
def delete_organization(tenant_id):
    if tenant_id == getattr(g, "tenant_id", None):
        return jsonify({"success": False, "error": "The current platform organization cannot be deleted."}), 409
    data = request.get_json(silent=True) or {}
    confirmation = str(data.get("confirm_slug") or "").strip().lower()
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id,name,slug FROM tenants WHERE id=%s FOR UPDATE", (tenant_id,))
        tenant = cursor.fetchone()
        if not tenant:
            return jsonify({"success": False, "error": "Organization not found"}), 404
        if confirmation != tenant["slug"]:
            return jsonify({"success": False, "error": "Enter the exact organization slug to confirm permanent deletion."}), 400
        tenant_snapshot = dict(tenant)
        cursor.execute("SELECT file_path FROM employee_documents WHERE tenant_id=%s", (tenant_id,))
        documents = [row["file_path"] for row in cursor.fetchall() if row.get("file_path")]
        cursor.execute("SELECT profile_picture FROM employees WHERE tenant_id=%s", (tenant_id,))
        profiles = [row["profile_picture"] for row in cursor.fetchall() if row.get("profile_picture")]
        cursor.execute("SELECT attachment_path FROM announcements WHERE tenant_id=%s", (tenant_id,))
        content = [row["attachment_path"] for row in cursor.fetchall() if row.get("attachment_path")]
        cursor.execute("SELECT attachment_path FROM company_policies WHERE tenant_id=%s", (tenant_id,))
        content.extend(row["attachment_path"] for row in cursor.fetchall() if row.get("attachment_path"))
        schedule(cursor, DOCUMENT, documents)
        schedule(cursor, PROFILE, profiles)
        schedule(cursor, CONTENT, content)
        delete_tenant_data(cursor, tenant_id)
        write_audit(
            "platform.organization.delete",
            "tenant",
            tenant_id,
            old_values=tenant_snapshot,
            metadata={
                "permanent": True,
                "files_scheduled": len(set(documents)) + len(set(profiles)) + len(set(content)),
            },
            connection=conn,
        )
        conn.commit()
        cleanup_pending = not retry_cleanup()
        return jsonify({
            "success": True,
            "message": f"{tenant['name']} was permanently deleted.",
            "cleanup_pending": cleanup_pending,
        })
    except Exception:
        conn.rollback()
        raise
    finally:
        close_safely(cursor, conn)


@platform_bp.route("/organizations/<int:tenant_id>/employees", methods=["GET"])
@require_platform_super_admin
def list_organization_employees(tenant_id):
    page = _positive_int(request.args.get("page"), 1)
    page_size = _positive_int(request.args.get("page_size"), 20, 100)
    search = str(request.args.get("search") or "").strip()[:100]
    clauses = ["e.tenant_id=%s"]
    params = [tenant_id]
    if search:
        pattern = f"%{search}%"
        clauses.append("(CONCAT_WS(' ',e.first_name,e.last_name) LIKE %s OR e.email LIKE %s OR e.employee_number=%s)")
        params.extend((pattern, pattern, int(search) if search.isdigit() else -1))
    where = " AND ".join(clauses)
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM tenants WHERE id=%s", (tenant_id,))
        if not cursor.fetchone():
            return jsonify({"success": False, "error": "Organization not found"}), 404
        cursor.execute(f"SELECT COUNT(*) AS total FROM employees e WHERE {where}", tuple(params))
        total = int((cursor.fetchone() or {}).get("total") or 0)
        cursor.execute(f"""
            SELECT e.id,e.employee_number,e.first_name,e.last_name,e.email,e.phone,e.department,
                   e.designation,e.status,e.joining_date,tm.role AS membership_role,tm.status AS membership_status,
                   u.id AS user_id,u.account_status
            FROM employees e
            LEFT JOIN tenant_memberships tm ON tm.employee_id=e.id AND tm.tenant_id=e.tenant_id
            LEFT JOIN users u ON u.id=tm.user_id
            WHERE {where}
            ORDER BY e.employee_number,e.id
            LIMIT %s OFFSET %s
        """, (*params, page_size, (page - 1) * page_size))
        rows = [_serialize(row) for row in cursor.fetchall()]
        return jsonify({"success": True, "data": rows, "pagination": {
            "page": page, "page_size": page_size, "total": total,
            "total_pages": max(1, math.ceil(total / page_size)),
        }})
    finally:
        close_safely(cursor, conn)


@platform_bp.route("/organizations/<int:tenant_id>/employees", methods=["POST"])
@require_platform_super_admin
def create_organization_employee(tenant_id):
    data = request.get_json(silent=True) or {}
    try:
        validated = validate_employee_payload(data, require_identity=True)
    except ValidationError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    activation_token = secrets.token_urlsafe(32)
    try:
        cursor.execute("SELECT id,status FROM tenants WHERE id=%s FOR UPDATE", (tenant_id,))
        tenant = cursor.fetchone()
        if not tenant:
            return jsonify({"success": False, "error": "Organization not found"}), 404
        if tenant["status"] != "ACTIVE":
            return jsonify({"success": False, "error": "Activate the organization before adding employees."}), 409
        email = validated["email"]
        cursor.execute("SELECT id FROM employees WHERE tenant_id=%s AND email=%s", (tenant_id, email))
        if cursor.fetchone():
            return jsonify({"success": False, "error": "An employee with this email already exists in this organization."}), 409
        employee_number = next_employee_number(cursor, tenant_id)
        cursor.execute("""
            INSERT INTO employees
                (tenant_id,employee_number,first_name,last_name,email,phone,department,designation,status,joining_date,employment_type)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'Active',%s,%s)
        """, (
            tenant_id, employee_number, validated["first_name"], validated["last_name"], email,
            validated.get("phone", ""), validated.get("department", "General") or "General",
            validated.get("designation", "Employee") or "Employee", data.get("joining_date") or None,
            validated.get("employment_type", "Full-time") or "Full-time",
        ))
        employee_id = cursor.lastrowid
        username = generated_username(validated["first_name"], employee_id)
        password_hash = hash_password(secrets.token_urlsafe(32))
        cursor.execute("""
            INSERT INTO users (tenant_id,employee_id,username,email,password_hash,role,account_status)
            VALUES (%s,%s,%s,%s,%s,'Employee','Suspended')
        """, (tenant_id, employee_id, username, email, password_hash))
        user_id = cursor.lastrowid
        cursor.execute("""
            INSERT INTO employee_credentials (tenant_id,employee_id,username,password,role,account_status)
            VALUES (%s,%s,%s,%s,'Employee','Suspended')
        """, (tenant_id, employee_id, username, password_hash))
        cursor.execute("""
            INSERT INTO tenant_memberships (tenant_id,user_id,employee_id,role,status)
            VALUES (%s,%s,%s,'EMPLOYEE','ACTIVATION_REQUIRED')
        """, (tenant_id, user_id, employee_id))
        cursor.execute("""
            INSERT INTO account_activation_tokens (user_id,token_hash,expires_at)
            VALUES (%s,%s,DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 24 HOUR))
        """, (user_id, hashlib.sha256(activation_token.encode()).hexdigest()))
        token_id = cursor.lastrowid
        conn.commit()
    except Exception as error:
        conn.rollback()
        if getattr(error, "errno", None) == 1062:
            return jsonify({"success": False, "error": "The employee account already exists."}), 409
        raise
    finally:
        close_safely(cursor, conn)
    delivery = deliver_activation(email, activation_token, token_id)
    write_audit("platform.organization.employee.create", "employee", employee_id, new_values={"tenant_id": tenant_id, "email": email})
    return jsonify({"success": True, "message": "Employee added and invited." if delivery["activation_email_sent"] else "Employee added, but the activation email was not sent.", "data": {"id": employee_id, "employee_number": employee_number, "email": email}, **delivery}), 201


@platform_bp.route("/organizations/<int:tenant_id>/employees/<int:employee_id>/status", methods=["PATCH"])
@require_platform_super_admin
def update_organization_employee_status(tenant_id, employee_id):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status") or "").strip().upper()
    if new_status not in {"ACTIVE", "SUSPENDED"}:
        return jsonify({"success": False, "error": "Status must be ACTIVE or SUSPENDED"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT e.id,e.email,tm.id AS membership_id,tm.user_id,tm.role,tm.status,
                   u.account_status,t.status AS tenant_status
            FROM employees e
            JOIN tenant_memberships tm ON tm.employee_id=e.id AND tm.tenant_id=e.tenant_id
            JOIN users u ON u.id=tm.user_id AND u.tenant_id=tm.tenant_id
            JOIN tenants t ON t.id=tm.tenant_id
            WHERE e.id=%s AND e.tenant_id=%s
            FOR UPDATE
        """, (employee_id, tenant_id))
        account = cursor.fetchone()
        if not account:
            return jsonify({"success": False, "error": "Employee account not found"}), 404
        if account["role"] == "PLATFORM_SUPER_ADMIN" or account["user_id"] == getattr(g, "user_id", None):
            return jsonify({"success": False, "error": "The current platform administrator cannot be suspended here."}), 409
        if account["role"] not in {"COMPANY_ADMIN", "HR_ADMIN", "EMPLOYEE"}:
            return jsonify({"success": False, "error": "This account cannot be managed from the organization employee list."}), 409
        if new_status == "ACTIVE" and account["tenant_status"] != "ACTIVE":
            return jsonify({"success": False, "error": "Activate the organization before activating its employee accounts."}), 409
        if account["status"] == "ACTIVATION_REQUIRED":
            return jsonify({"success": False, "error": "This employee must complete account activation first."}), 409

        old_status = account["status"]
        if old_status != new_status:
            user_status = "Active" if new_status == "ACTIVE" else "Suspended"
            cursor.execute(
                "UPDATE tenant_memberships SET status=%s WHERE id=%s AND tenant_id=%s",
                (new_status, account["membership_id"], tenant_id),
            )
            cursor.execute(
                "UPDATE users SET account_status=%s WHERE id=%s AND tenant_id=%s",
                (user_status, account["user_id"], tenant_id),
            )
            cursor.execute(
                "UPDATE employee_credentials SET account_status=%s WHERE employee_id=%s AND tenant_id=%s",
                (user_status, employee_id, tenant_id),
            )
            if account["role"] == "EMPLOYEE":
                cursor.execute(
                    "UPDATE employees SET status=%s WHERE id=%s AND tenant_id=%s",
                    ("Active" if new_status == "ACTIVE" else "Terminated", employee_id, tenant_id),
                )
            if new_status == "SUSPENDED":
                revoke_user_sessions(cursor, account["user_id"], "platform_employee_suspension")
            write_audit(
                "platform.organization.employee.status.update",
                "tenant_membership",
                account["membership_id"],
                old_values={"status": old_status},
                new_values={"status": new_status},
                metadata={"tenant_id": tenant_id, "employee_id": employee_id, "email": account["email"]},
                connection=conn,
            )
        conn.commit()
        action = "activated" if new_status == "ACTIVE" else "suspended"
        return jsonify({
            "success": True,
            "message": f"{account['email']} was {action}.",
            "data": {"id": employee_id, "status": new_status},
        })
    except Exception:
        conn.rollback()
        raise
    finally:
        close_safely(cursor, conn)


@platform_bp.route("/organizations/<int:tenant_id>/employees/<int:employee_id>", methods=["DELETE"])
@require_platform_super_admin
def delete_organization_employee(tenant_id, employee_id):
    data = request.get_json(silent=True) or {}
    confirmation = str(data.get("confirm_email") or "").strip().lower()
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT e.id,e.email,tm.user_id,tm.role
            FROM employees e
            LEFT JOIN tenant_memberships tm ON tm.employee_id=e.id AND tm.tenant_id=e.tenant_id
            WHERE e.id=%s AND e.tenant_id=%s
            FOR UPDATE
        """, (employee_id, tenant_id))
        employee = cursor.fetchone()
        if not employee:
            return jsonify({"success": False, "error": "Employee not found"}), 404
        if employee.get("role") != "EMPLOYEE":
            return jsonify({"success": False, "error": "Organization administrators cannot be deleted from the employee list."}), 409
        if confirmation != employee["email"].lower():
            return jsonify({"success": False, "error": "Enter the exact employee email to confirm permanent deletion."}), 400
        cursor.execute("DELETE FROM employees WHERE id=%s AND tenant_id=%s", (employee_id, tenant_id))
        if employee.get("user_id"):
            # Google identities are credentials, not historical records. Remove
            # them before the user so a later account with the same Google
            # subject can be linked without violating the unique constraint.
            cursor.execute(
                "DELETE FROM user_identities WHERE user_id=%s AND tenant_id=%s",
                (employee["user_id"], tenant_id),
            )
            cursor.execute("DELETE FROM users WHERE id=%s AND tenant_id=%s", (employee["user_id"], tenant_id))
        write_audit("platform.organization.employee.delete", "employee", employee_id, old_values={"tenant_id": tenant_id, "email": employee["email"]}, metadata={"permanent": True}, connection=conn)
        conn.commit()
        return jsonify({"success": True, "message": f"{employee['email']} was permanently deleted."})
    except Exception:
        conn.rollback()
        raise
    finally:
        close_safely(cursor, conn)
