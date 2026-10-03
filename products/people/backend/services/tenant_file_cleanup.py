"""Durable, reference-aware cleanup for files owned by deleted tenants."""

import logging
import os

from db import get_db_connection
from services.audit_service import close_safely

logger = logging.getLogger(__name__)

DOCUMENT = "employee_document"
PROFILE = "profile_picture"
CONTENT = "company_content"
VALID_STORAGE_TYPES = {DOCUMENT, PROFILE, CONTENT}


def schedule(cursor, storage_type, file_paths):
    if storage_type not in VALID_STORAGE_TYPES:
        raise ValueError("Unsupported tenant file storage type")
    for file_path in {str(value).strip() for value in file_paths if value}:
        cursor.execute("""
            INSERT INTO tenant_file_cleanup (storage_type,file_path)
            VALUES (%s,%s)
            ON DUPLICATE KEY UPDATE file_path=VALUES(file_path)
        """, (storage_type, file_path))


def _root(storage_type):
    backend = os.path.dirname(os.path.dirname(__file__))
    document_root = os.path.abspath(os.environ.get(
        "PRIVATE_DOCUMENT_ROOT", os.path.join(backend, "private_uploads", "documents")
    ))
    if storage_type == DOCUMENT:
        return document_root
    if storage_type == CONTENT:
        return os.path.abspath(os.path.join(document_root, "company_content"))
    return os.path.abspath(os.environ.get(
        "PROFILE_PICTURE_ROOT", os.path.join(backend, "private_uploads", "profile_pictures")
    ))


def _still_referenced(cursor, storage_type, file_path):
    if storage_type == DOCUMENT:
        cursor.execute("SELECT 1 FROM employee_documents WHERE file_path=%s LIMIT 1", (file_path,))
    elif storage_type == PROFILE:
        cursor.execute("SELECT 1 FROM employees WHERE profile_picture=%s LIMIT 1", (file_path,))
    else:
        cursor.execute("""
            SELECT 1 FROM announcements WHERE attachment_path=%s
            UNION ALL
            SELECT 1 FROM company_policies WHERE attachment_path=%s
            LIMIT 1
        """, (file_path, file_path))
    return bool(cursor.fetchone())


def retry_cleanup(limit=100):
    """Process queued files; return True only when no pending rows remain."""
    conn = cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT id,storage_type,file_path
            FROM tenant_file_cleanup
            ORDER BY id
            LIMIT %s
        """, (max(1, min(int(limit), 500)),))
        for item in cursor.fetchall():
            try:
                storage_type = item["storage_type"]
                file_path = item["file_path"]
                if storage_type not in VALID_STORAGE_TYPES:
                    raise ValueError("Unsupported tenant file storage type")
                if _still_referenced(cursor, storage_type, file_path):
                    raise RuntimeError("File is still referenced")
                name = os.path.basename(file_path)
                if name != file_path or not name:
                    raise ValueError("Invalid stored file name")
                root = _root(storage_type)
                path = os.path.abspath(os.path.join(root, name))
                if os.path.commonpath([root, path]) != root:
                    raise ValueError("File path escaped its storage root")
                try:
                    os.remove(path)
                except FileNotFoundError:
                    pass
                cursor.execute("DELETE FROM tenant_file_cleanup WHERE id=%s", (item["id"],))
                conn.commit()
            except Exception as error:
                conn.rollback()
                cursor.execute("""
                    UPDATE tenant_file_cleanup
                    SET attempts=attempts+1,last_error=%s
                    WHERE id=%s
                """, (str(error)[:500], item["id"]))
                conn.commit()
                logger.warning("tenant_file_cleanup_pending id=%s", item["id"])
        cursor.execute("SELECT 1 FROM tenant_file_cleanup LIMIT 1")
        return cursor.fetchone() is None
    except Exception:
        if conn:
            conn.rollback()
        logger.exception("tenant_file_cleanup_unavailable")
        return False
    finally:
        close_safely(cursor, conn)
