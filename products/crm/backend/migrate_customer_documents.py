"""Upgrade customer document metadata and move legacy content out of MySQL.

Run once before deploying the filesystem-backed document code. It can be
restarted safely: rows with a storage_key are skipped.
"""

import base64
import binascii
import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv


load_dotenv(Path(__file__).with_name(".env"))


def main():
    root = Path(os.getenv("CUSTOMER_DOCUMENT_DIR", "customer_documents"))
    if not root.is_absolute():
        root = Path(__file__).resolve().parent / root
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix":
        root.chmod(0o700)

    connection = pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "digidara_crm12"),
        charset="utf8mb4",
        autocommit=False,
    )
    moved = 0
    try:
        with connection.cursor() as cursor:
            cursor.execute("SHOW COLUMNS FROM customer_documents LIKE 'storage_key'")
            if not cursor.fetchone():
                cursor.execute("ALTER TABLE customer_documents ADD COLUMN storage_key VARCHAR(64) NULL")
            cursor.execute("SHOW INDEX FROM customer_documents WHERE Key_name = 'uq_customer_documents_storage_key'")
            if not cursor.fetchone():
                cursor.execute("ALTER TABLE customer_documents ADD UNIQUE KEY uq_customer_documents_storage_key (storage_key)")
            cursor.execute("SHOW COLUMNS FROM customer_documents LIKE 'content_base64'")
            column = cursor.fetchone()
            if column and column[2] == "NO":
                cursor.execute("ALTER TABLE customer_documents MODIFY COLUMN content_base64 LONGTEXT NULL")
            connection.commit()

            cursor.execute("SELECT id, content_base64 FROM customer_documents WHERE storage_key IS NULL ORDER BY id")
            legacy_rows = cursor.fetchall()
            for document_id, encoded in legacy_rows:
                if not encoded:
                    raise RuntimeError(f"Legacy document {document_id} has no content")
                try:
                    content = base64.b64decode(encoded or "", validate=True)
                except (ValueError, binascii.Error) as error:
                    raise RuntimeError(f"Legacy document {document_id} has invalid base64") from error
                key = os.urandom(16).hex()
                path = root / key
                descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(descriptor, "wb") as output:
                    output.write(content)
                try:
                    cursor.execute(
                        "UPDATE customer_documents SET storage_key = %s, content_base64 = NULL, file_size = %s "
                        "WHERE id = %s AND storage_key IS NULL",
                        (key, len(content), document_id),
                    )
                    connection.commit()
                    moved += 1
                except Exception:
                    connection.rollback()
                    path.unlink(missing_ok=True)
                    raise
    finally:
        connection.close()
    print(f"Customer document migration complete: {moved} legacy documents moved")


if __name__ == "__main__":
    main()
