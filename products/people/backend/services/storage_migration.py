import hashlib
import logging
import os
from typing import Dict, Any

from db import get_db_connection
from services.audit_service import close_safely
from services.storage_service import storage_service, inspect_magic_bytes

logger = logging.getLogger(__name__)

PRIVATE_ROOT = os.path.abspath(
    os.environ.get("PRIVATE_DOCUMENT_ROOT", os.path.join(os.path.dirname(__file__), "..", "private_uploads", "documents"))
)
LEGACY_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "uploads", "documents"))


def find_existing_file(name: str) -> str:
    safe_name = os.path.basename(name)
    for root in (PRIVATE_ROOT, LEGACY_ROOT):
        path = os.path.abspath(os.path.join(root, safe_name))
        if os.path.commonpath([root, path]) == root and os.path.isfile(path):
            return path
    return ""


def migrate_existing_documents(batch_size: int = 100) -> Dict[str, Any]:
    """Transfers unmigrated local documents to cloud/isolated storage,

    verifying file integrity with SHA-256 checksums without deleting original files.
    """
    conn = get_db_connection()
    if not conn:
        return {"success": False, "error": "Database connection failed"}

    cursor = conn.cursor(dictionary=True)
    migrated_count = 0
    missing_count = 0
    errors = []

    try:
        cursor.execute(
            """SELECT id, tenant_id, employee_id, document_name, file_path
               FROM employee_documents
               WHERE storage_key IS NULL
               LIMIT %s""",
            (batch_size,)
        )
        rows = cursor.fetchall()

        for doc in rows:
            doc_id = doc["id"]
            tenant_id = doc["tenant_id"]
            employee_id = doc["employee_id"]
            doc_name = doc["document_name"]
            file_path = doc["file_path"]

            local_disk_path = find_existing_file(file_path)
            if not local_disk_path:
                missing_count += 1
                logger.warning("Local document not found for doc ID %s: %s", doc_id, file_path)
                continue

            try:
                with open(local_disk_path, "rb") as f:
                    file_bytes = f.read()

                ext = doc_name.rsplit(".", 1)[-1].lower() if "." in doc_name else "pdf"
                detected = inspect_magic_bytes(file_bytes[:8192], ext) or "application/octet-stream"

                storage_key, checksum, size = storage_service.upload(
                    tenant_id=tenant_id,
                    employee_id=employee_id,
                    file_data=file_bytes,
                    original_filename=doc_name,
                    content_type=detected
                )

                # Verify checksum before updating database
                computed_verify = hashlib.sha256(file_bytes).hexdigest()
                if computed_verify != checksum:
                    raise ValueError("Checksum verification failed after storage upload")

                cursor.execute(
                    """UPDATE employee_documents
                       SET storage_backend = %s, storage_key = %s, file_checksum = %s
                       WHERE id = %s""",
                    (storage_service.backend_name, storage_key, checksum, doc_id)
                )
                conn.commit()
                migrated_count += 1
            except Exception as e:
                conn.rollback()
                errors.append(f"Doc {doc_id}: {str(e)}")
                logger.error("Failed to migrate document %s: %s", doc_id, e)

        return {
            "success": True,
            "processed": len(rows),
            "migrated": migrated_count,
            "missing_local_files": missing_count,
            "errors": errors
        }
    finally:
        close_safely(cursor, conn)


if __name__ == "__main__":
    result = migrate_existing_documents()
    print("Migration result:", result)
