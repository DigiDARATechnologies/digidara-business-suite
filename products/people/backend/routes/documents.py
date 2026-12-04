import mimetypes
import os
import uuid

from flask import Blueprint, g, jsonify, request, send_file, redirect
from werkzeug.utils import secure_filename

from authorization import can_access_employee, has_permission
from db import get_db_connection
from services.audit_service import write_audit, close_safely
from services.document_cleanup import schedule_cleanup, retry_cleanup
from services.export_security import scan_bytes_clamav
from services.storage_service import storage_service, inspect_magic_bytes

documents_bp = Blueprint("documents", __name__)
PRIVATE_ROOT = os.path.abspath(os.environ.get("PRIVATE_DOCUMENT_ROOT", os.path.join(os.path.dirname(__file__), "..", "private_uploads", "documents")))
LEGACY_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "uploads", "documents"))
MAX_BYTES = int(os.environ.get("DOCUMENT_MAX_BYTES", 10 * 1024 * 1024))
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "doc", "docx", "csv"}

# Document slots that only accept one kind of file. An identity document must be
# uploaded as a PDF and the passport photograph must be an image, so an
# arbitrary picture can no longer be stored in those slots. Slots that are not
# listed here keep the generic allowed-type behaviour above.
PDF_ONLY = (("pdf", "application/pdf"),)
IMAGE_ONLY = (("png", "image/png"), ("jpg", "image/jpeg"), ("jpeg", "image/jpeg"))
DOCUMENT_TYPE_RULES = {
    "Aadhar Card": {"formats": PDF_ONLY, "description": "PDF file"},
    "PAN Card": {"formats": PDF_ONLY, "description": "PDF file"},
    "Passport Photo": {"formats": IMAGE_ONLY, "description": "PNG or JPG image"},
}

os.makedirs(PRIVATE_ROOT, exist_ok=True)


def _authorized(employee_id, permission):
    return has_permission(permission) and can_access_employee(employee_id, "documents.read", "employee.read")


def document_type_error(document_name, extension, detected):
    """Return the reason a file cannot fill this document slot, or None.

    The extension alone is not trusted: a renamed image keeps its image magic
    bytes, so the detected content type must match the slot as well.
    """
    # Normalize document name for case-insensitive and spelling-variant matching
    normalized_name = document_name.lower().strip()
    
    # Map variants to canonical names
    name_mapping = {
        "aadhar card": "Aadhar Card",
        "aadhaar card": "Aadhar Card",
        "aadhar": "Aadhar Card",
        "aadhaar": "Aadhar Card",
        "pan card": "PAN Card",
        "pan": "PAN Card",
        "passport photo": "Passport Photo",
        "passport": "Passport Photo",
    }
    
    canonical_name = name_mapping.get(normalized_name, document_name)
    rule = DOCUMENT_TYPE_RULES.get(canonical_name)
    if rule is None or (extension, detected) in rule["formats"]:
        return None
    return f"{canonical_name} must be uploaded as a {rule['description']}."


def _detected_mime(header, extension):
    for magic, mime in ((b"%PDF", "application/pdf"), (b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg")):
        if header.startswith(magic):
            return mime
    if extension == "docx" and header.startswith(b"PK"):
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    if extension == "doc" and header.startswith(b"\xd0\xcf\x11\xe0"):
        return "application/msword"
    return "text/csv" if extension == "csv" else None


def _stored_path(name):
    safe_name = os.path.basename(name)
    for root in (PRIVATE_ROOT, LEGACY_ROOT):
        path = os.path.abspath(os.path.join(root, safe_name))
        if os.path.commonpath([root, path]) == root and os.path.isfile(path):
            return path
    return None


@documents_bp.route("/upload", methods=["POST"])
def upload_document():
    file = request.files.get("file")
    document_name = str(request.form.get("document_name", "")).strip()
    requested_employee = request.form.get("employee_id")
    employee_id = int(requested_employee) if requested_employee else getattr(g, "employee_id", None)
    if not file or not file.filename or not document_name or not employee_id:
        return jsonify({"success": False, "message": "File, document name and employee are required"}), 400
    if not _authorized(employee_id, "documents.upload"):
        return jsonify({"success": False, "message": "Not found"}), 404
    safe_original = secure_filename(file.filename)
    extension = safe_original.rsplit(".", 1)[-1].lower() if "." in safe_original else ""
    if extension not in ALLOWED_EXTENSIONS:
        return jsonify({"success": False, "message": "File type is not allowed"}), 400
    header = file.stream.read(8192)
    detected = _detected_mime(header, extension)
    file.stream.seek(0, os.SEEK_END)
    size = file.stream.tell()
    file.stream.seek(0)
    if not detected:
        return jsonify({"success": False, "message": "File content does not match an allowed type"}), 400
    type_error = document_type_error(document_name, extension, detected)
    if type_error:
        return jsonify({"success": False, "message": type_error}), 400
    if size <= 0 or size > MAX_BYTES:
        return jsonify({"success": False, "message": "File exceeds the allowed size"}), 413
    clean, scan_reason = scan_bytes_clamav(header)
    if not clean:
        return jsonify({"success": False, "message": scan_reason}), 400

    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    internal_name = f"{uuid.uuid4().hex}.{extension}"
    path = os.path.join(PRIVATE_ROOT, internal_name)
    committed = False
    commit_started = False
    old_path = None
    try:
        cursor.execute("SELECT id FROM employees WHERE id=%s AND tenant_id=%s FOR UPDATE", (employee_id, g.tenant_id))
        if not cursor.fetchone():
            return jsonify({"success": False, "message": "Not found"}), 404
        cursor.execute('SELECT file_path, storage_key FROM employee_documents WHERE employee_id=%s AND tenant_id=%s AND document_name=%s FOR UPDATE', (employee_id,g.tenant_id,document_name))
        previous = cursor.fetchone()
        old_path = previous['file_path'] if previous else None
        old_storage_key = previous.get('storage_key') if previous else None

        # Read stream for storage service upload & checksum
        file.stream.seek(0)
        file_bytes = file.stream.read()

        storage_key, checksum, _ = storage_service.upload(
            g.tenant_id, employee_id, file_bytes, safe_original, detected
        )

        with open(path, "wb") as f:
            f.write(file_bytes)

        cursor.execute("""INSERT INTO employee_documents (tenant_id,employee_id,document_name,file_path,storage_backend,storage_key,file_checksum)
                          VALUES (%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE file_path=VALUES(file_path),
                          storage_backend=VALUES(storage_backend), storage_key=VALUES(storage_key),
                          file_checksum=VALUES(file_checksum), uploaded_at=CURRENT_TIMESTAMP""",
                       (g.tenant_id, employee_id, document_name, internal_name, storage_service.backend_name, storage_key, checksum))
        document_id = cursor.lastrowid
        schedule_cleanup(cursor, old_path)
        commit_started = True
        conn.commit()
        committed = True
        if old_storage_key and old_storage_key != storage_key:
            storage_service.delete(old_storage_key)
        write_audit("document.upload", "employee_document", document_id, metadata={"employee_id": employee_id, "mime": detected, "size": size})
        pending = bool(old_path) and not retry_cleanup(old_path)
        return jsonify({"success": True, "message": "Document uploaded successfully", "cleanup_pending": pending, "storage_key": storage_key}), 201
    except Exception:
        if not committed:
            conn.rollback()
            # A lost commit acknowledgement is ambiguous: retain the file rather
            # than risk deleting content referenced by a successful commit.
            if not commit_started:
                try: os.remove(path)
                except FileNotFoundError: pass
        raise
    finally:
        close_safely(cursor, conn)


@documents_bp.route("/<int:employee_id>", methods=["GET"])
def get_documents(employee_id):
    if not _authorized(employee_id, "documents.read"):
        return jsonify({"success": False, "message": "Not found"}), 404
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id,employee_id,document_name,uploaded_at FROM employee_documents WHERE tenant_id=%s AND employee_id=%s", (g.tenant_id, employee_id))
        return jsonify({"success": True, "data": cursor.fetchall()})
    finally:
        close_safely(cursor, conn)


@documents_bp.route("/document/<int:document_id>/download", methods=["GET"])
def download_document(document_id):
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM employee_documents WHERE id=%s AND tenant_id=%s", (document_id, g.tenant_id))
        document = cursor.fetchone()
        if not document or not _authorized(document["employee_id"], "documents.read"):
            return jsonify({"success": False, "message": "Not found"}), 404

        download_name = secure_filename(document["document_name"]) or "document"

        if document.get("storage_key"):
            try:
                download_meta = storage_service.get_download_url_or_stream(
                    document["storage_key"], expires_in=900, filename=download_name
                )
                if "signed_url" in download_meta and download_meta["signed_url"]:
                    write_audit("document.download", "employee_document", document_id)
                    if request.headers.get("Accept") == "application/json" or request.args.get("json") == "1":
                        return jsonify({"success": True, "download_url": download_meta["signed_url"], "expires_in": 900})
                    return redirect(download_meta["signed_url"], code=302)
                elif "stream" in download_meta:
                    response = send_file(
                        download_meta["stream"],
                        as_attachment=True,
                        download_name=download_name,
                        mimetype=download_meta.get("content_type") or mimetypes.guess_type(download_name)[0]
                    )
                    response.headers["Cache-Control"] = "no-store"
                    write_audit("document.download", "employee_document", document_id)
                    return response
            except Exception as e:
                pass  # Fall back to legacy local path if storage provider fails

        path = _stored_path(document["file_path"])
        if not path: return jsonify({"success": False, "message": "File not found"}), 404
        response = send_file(path, as_attachment=True, download_name=download_name, mimetype=mimetypes.guess_type(path)[0])
        response.headers["Cache-Control"] = "no-store"
        write_audit("document.download", "employee_document", document_id)
        return response
    finally:
        close_safely(cursor, conn)


@documents_bp.route("/view/<path:_filename>", methods=["GET"])
def legacy_public_view_disabled(_filename):
    return jsonify({"success": False, "message": "Use the authenticated document download endpoint"}), 404


@documents_bp.route("/document/<int:document_id>", methods=["DELETE"])
def delete_document(document_id):
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM employee_documents WHERE id=%s AND tenant_id=%s FOR UPDATE", (document_id, g.tenant_id))
        document = cursor.fetchone()
        if not document or not _authorized(document["employee_id"], "documents.delete"):
            return jsonify({"success": False, "message": "Not found"}), 404
        cursor.execute("DELETE FROM employee_documents WHERE id=%s AND tenant_id=%s", (document_id, g.tenant_id))
        schedule_cleanup(cursor, document['file_path'])
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        close_safely(cursor, conn)
    pending = not retry_cleanup(document['file_path'])
    write_audit('document.delete', 'employee_document', document_id)
    return jsonify(success=True, message='Document deleted successfully', cleanup_pending=pending)
