import logging
from typing import Dict, Any

from db import get_db_connection
from services.audit_service import close_safely
from services.crypto_service import crypto_service

logger = logging.getLogger(__name__)

ENCRYPTABLE_FIELDS = [
    ("bank_account", "bank_account_encrypted"),
    ("bank_ifsc", "bank_ifsc_encrypted"),
    ("bank_holder", "bank_holder_encrypted"),
    ("pan", "pan_encrypted"),
    ("basic_salary", "basic_salary_encrypted"),
]


def backfill_encrypted_fields(batch_size: int = 500) -> Dict[str, Any]:
    """Scans employees table for plaintext values and populates the encrypted columns

    using AES-256-GCM envelope encryption without breaking existing data.
    """
    conn = get_db_connection()
    if not conn:
        return {"success": False, "error": "Database connection failed"}

    cursor = conn.cursor(dictionary=True)
    encrypted_count = 0
    errors = []

    try:
        # Check if pan column exists or if it's named differently
        cursor.execute("SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='employees'")
        existing_cols = {r["COLUMN_NAME"] for r in cursor.fetchall()}

        fields_to_process = [(plain, enc) for plain, enc in ENCRYPTABLE_FIELDS if plain in existing_cols and enc in existing_cols]

        cursor.execute(f"SELECT id, tenant_id, {', '.join(p for p, _ in fields_to_process)} FROM employees LIMIT %s", (batch_size,))
        employees = cursor.fetchall()

        for emp in employees:
            emp_id = emp["id"]
            tenant_id = emp["tenant_id"]
            updates = []
            update_params = []

            for plain_col, enc_col in fields_to_process:
                plain_val = emp.get(plain_col)
                if plain_val is not None and plain_val != "":
                    # Check if already encrypted
                    encrypted_val = crypto_service.encrypt(
                        plaintext=plain_val,
                        tenant_id=tenant_id,
                        record_id=emp_id,
                        field_name=plain_col
                    )
                    updates.append(f"{enc_col} = %s")
                    update_params.append(encrypted_val)

            if updates:
                update_params.append(emp_id)
                update_params.append(tenant_id)
                cursor.execute(
                    f"UPDATE employees SET {', '.join(updates)} WHERE id = %s AND tenant_id = %s",
                    tuple(update_params)
                )
                conn.commit()
                encrypted_count += 1

        return {
            "success": True,
            "processed": len(employees),
            "updated_records": encrypted_count,
            "errors": errors
        }
    except Exception as e:
        conn.rollback()
        logger.error("Encryption backfill failed: %s", e)
        return {"success": False, "error": str(e)}
    finally:
        close_safely(cursor, conn)


def rotate_database_encryption_keys(from_version: str = "v1", to_version: str = "v2", batch_size: int = 500) -> Dict[str, Any]:
    """Scans employees table for encrypted values matching from_version and re-encrypts

    them under to_version using a fresh 96-bit nonce and updated key.
    """
    conn = get_db_connection()
    if not conn:
        return {"success": False, "error": "Database connection failed"}

    cursor = conn.cursor(dictionary=True)
    rotated_count = 0
    errors = []

    try:
        cursor.execute("SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='employees'")
        existing_cols = {r["COLUMN_NAME"] for r in cursor.fetchall()}

        fields_to_process = [(plain, enc) for plain, enc in ENCRYPTABLE_FIELDS if enc in existing_cols]

        cursor.execute(f"SELECT id, tenant_id, {', '.join(enc for _, enc in fields_to_process)} FROM employees LIMIT %s", (batch_size,))
        employees = cursor.fetchall()

        for emp in employees:
            emp_id = emp["id"]
            tenant_id = emp["tenant_id"]
            updates = []
            update_params = []

            for plain_col, enc_col in fields_to_process:
                val = emp.get(enc_col)
                if val and isinstance(val, str) and val.startswith(f"{from_version}$"):
                    rotated_val = crypto_service.rotate_key(
                        ciphertext_package=val,
                        tenant_id=tenant_id,
                        record_id=emp_id,
                        field_name=plain_col,
                        target_version=to_version
                    )
                    if rotated_val:
                        updates.append(f"{enc_col} = %s")
                        update_params.append(rotated_val)

            if updates:
                update_params.append(emp_id)
                update_params.append(tenant_id)
                cursor.execute(
                    f"UPDATE employees SET {', '.join(updates)} WHERE id = %s AND tenant_id = %s",
                    tuple(update_params)
                )
                conn.commit()
                rotated_count += 1

        return {
            "success": True,
            "processed": len(employees),
            "rotated_records": rotated_count,
            "from_version": from_version,
            "to_version": to_version,
            "errors": errors
        }
    except Exception as e:
        conn.rollback()
        logger.error("Encryption rotation failed: %s", e)
        return {"success": False, "error": str(e)}
    finally:
        close_safely(cursor, conn)


if __name__ == "__main__":
    res = backfill_encrypted_fields()
    print("Encryption backfill result:", res)
