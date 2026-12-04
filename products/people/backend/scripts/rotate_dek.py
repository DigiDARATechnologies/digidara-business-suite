"""CLI job to rotate encrypted employee columns to a target key version with zero downtime."""
import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from db import get_db_connection
from services.crypto_service import crypto_service


ENCRYPTED_COLUMNS = (
    ("bank_account", "bank_account_encrypted"),
    ("bank_ifsc", "bank_ifsc_encrypted"),
    ("bank_holder", "bank_holder_encrypted"),
    ("pan", "pan_encrypted"),
    ("basic_salary", "basic_salary_encrypted"),
)


def rotate_employees(target_version: str, batch_size: int = 200) -> int:
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    updated = 0
    try:
        cursor.execute(
            "SELECT id, tenant_id, bank_account_encrypted, bank_ifsc_encrypted, "
            "bank_holder_encrypted, pan_encrypted, basic_salary_encrypted FROM employees"
        )
        rows = cursor.fetchall() or []
        for idx, row in enumerate(rows, 1):
            sets = []
            params = []
            for plain_field, enc_col in ENCRYPTED_COLUMNS:
                val = row.get(enc_col)
                if val and not str(val).startswith(f"{target_version}:"):
                    rotated = crypto_service.rotate_key(
                        val, tenant_id=row["tenant_id"], record_id=row["id"],
                        field_name=plain_field, target_version=target_version,
                    )
                    if rotated:
                        sets.append(f"{enc_col}=%s")
                        params.append(rotated)
            if sets:
                params.extend([row["id"], row["tenant_id"]])
                cursor.execute(f"UPDATE employees SET {', '.join(sets)} WHERE id=%s AND tenant_id=%s", tuple(params))
                updated += 1
            if idx % batch_size == 0:
                conn.commit()
        conn.commit()
        return updated
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rotate encrypted employee fields to a new key version.")
    parser.add_argument("--target-version", default="v2", help="Target key version (e.g. v2)")
    args = parser.parse_args()
    count = rotate_employees(args.target_version)
    print(f"Rotated {count} employee records to {args.target_version}")
