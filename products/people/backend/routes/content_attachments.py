"""Private, tenant-scoped attachments for published company content."""
import mimetypes
import os
import uuid

from flask import jsonify, send_file
from werkzeug.utils import secure_filename

ROOT = os.path.abspath(os.environ.get("PRIVATE_DOCUMENT_ROOT", os.path.join(os.path.dirname(__file__), "..", "private_uploads", "documents")))
ATTACHMENT_ROOT = os.path.join(ROOT, "company_content")
MAX_BYTES = int(os.environ.get("DOCUMENT_MAX_BYTES", 10 * 1024 * 1024))
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "doc", "docx"}
os.makedirs(ATTACHMENT_ROOT, exist_ok=True)


def validate_upload(file):
    if not file or not file.filename:
        return None, jsonify(success=False, message="Choose a document to upload."), 400
    original = secure_filename(file.filename)
    extension = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if not original or extension not in ALLOWED_EXTENSIONS:
        return None, jsonify(success=False, message="Allowed file types: PDF, PNG, JPG, DOC and DOCX."), 400
    header = file.stream.read(8192)
    file.stream.seek(0, os.SEEK_END); size = file.stream.tell(); file.stream.seek(0)
    valid = (extension == "pdf" and header.startswith(b"%PDF")) or (extension == "png" and header.startswith(b"\x89PNG\r\n\x1a\n")) or (extension in {"jpg", "jpeg"} and header.startswith(b"\xff\xd8\xff")) or (extension == "docx" and header.startswith(b"PK")) or (extension == "doc" and header.startswith(b"\xd0\xcf\x11\xe0"))
    if not valid:
        return None, jsonify(success=False, message="File content does not match its document type."), 400
    if size <= 0 or size > MAX_BYTES:
        return None, jsonify(success=False, message="Document must be no larger than 10 MB."), 413
    return (original, extension, size), None, None


def save_upload(file, extension):
    stored = f"{uuid.uuid4().hex}.{extension}"
    file.save(os.path.join(ATTACHMENT_ROOT, stored))
    return stored


def remove_upload(stored):
    if not stored:
        return
    path = os.path.abspath(os.path.join(ATTACHMENT_ROOT, os.path.basename(stored)))
    if os.path.commonpath([ATTACHMENT_ROOT, path]) == ATTACHMENT_ROOT:
        try: os.remove(path)
        except FileNotFoundError: pass


def attachment_response(stored, original_name):
    if not stored or not original_name:
        return jsonify(success=False, message="Attachment not found."), 404
    path = os.path.abspath(os.path.join(ATTACHMENT_ROOT, os.path.basename(stored)))
    if os.path.commonpath([ATTACHMENT_ROOT, path]) != ATTACHMENT_ROOT or not os.path.isfile(path):
        return jsonify(success=False, message="Attachment not found."), 404
    ext = os.path.splitext(original_name)[1].lower().lstrip(".")
    inline_safe = ext in {"pdf", "png", "jpg", "jpeg"}
    response = send_file(path, as_attachment=not inline_safe, download_name=secure_filename(original_name), mimetype=mimetypes.guess_type(original_name)[0])
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
