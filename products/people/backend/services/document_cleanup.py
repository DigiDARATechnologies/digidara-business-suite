"""Bounded document-file compensation. Retry explicitly; no background scheduler."""
import logging
import os
from db import get_db_connection
from services.audit_service import close_safely

logger = logging.getLogger(__name__)


def schedule_cleanup(cursor, file_path):
    if file_path:
        cursor.execute('INSERT INTO document_file_cleanup (file_path) VALUES (%s) ON DUPLICATE KEY UPDATE file_path=VALUES(file_path)', (file_path,))


def retry_cleanup(file_path=None):
    """Return False when cleanup remains pending. Never changes business success."""
    conn = cursor = None
    complete = True
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query = 'SELECT id,file_path FROM document_file_cleanup'
        cursor.execute(query + (' WHERE file_path=%s' if file_path else '') + ' ORDER BY id LIMIT 100', (file_path,) if file_path else ())
        pending = cursor.fetchall()
        backend = os.path.dirname(os.path.dirname(__file__))
        roots = [os.path.abspath(os.environ.get('PRIVATE_DOCUMENT_ROOT', os.path.join(backend,'private_uploads','documents'))), os.path.abspath(os.path.join(backend,'uploads','documents'))]
        for item in pending:
            cursor.execute('SELECT 1 FROM employee_documents WHERE file_path=%s LIMIT 1', (item['file_path'],))
            if cursor.fetchone():
                complete = False  # A referenced file must never be removed.
                continue
            try:
                name = os.path.basename(item['file_path'])
                for root in roots:
                    path = os.path.abspath(os.path.join(root, name))
                    if os.path.commonpath([root,path]) != root:
                        raise ValueError('Invalid document path')
                    try: os.remove(path)
                    except FileNotFoundError: pass
                cursor.execute('DELETE FROM document_file_cleanup WHERE id=%s', (item['id'],))
                conn.commit()
            except Exception:
                conn.rollback()
                logger.warning('document_cleanup_pending')
                complete = False
        cursor.execute('SELECT 1 FROM document_file_cleanup' + (' WHERE file_path=%s' if file_path else '') + ' LIMIT 1', (file_path,) if file_path else ())
        if cursor.fetchone(): complete = False
    except Exception:
        logger.warning('document_cleanup_unavailable')
        complete = False
    finally:
        close_safely(cursor, conn)
    return complete


if __name__ == '__main__':
    raise SystemExit(0 if retry_cleanup() else 1)
