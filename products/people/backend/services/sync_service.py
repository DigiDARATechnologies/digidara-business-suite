"""HikCentral attendance import through explicit tenant-owned employee mappings."""
from datetime import datetime
import logging

import psycopg2
import psycopg2.extras

from db import get_db_connection
from services.integration_config import IntegrationError
from services.integration_mappings import normalize_external_id, resolve

logger = logging.getLogger(__name__)


class HikCentralSync:
    def __init__(self):
        self.pg_config = None

    def get_pg_connection(self):
        if self.pg_config is None:
            raise RuntimeError('Integration ownership has not been resolved')
        return psycopg2.connect(**self.pg_config)

    def sync_data(self, owner_tenant_id=None, connection=None, integration_id=None):
        """Caller-owned transactions commit attendance with durable job completion.

        Legacy callers may omit integration_id; it resolves only from the approved
        database ownership row, never an environment tenant or provider employee ID.
        """
        pg_conn = pg_cur = my_conn = my_cur = None
        self.pg_config = None
        try:
            my_conn = connection if connection is not None else get_db_connection()
            from services.integration_execution import owned_hikcentral_id, prepare_hikcentral
            if integration_id is None:
                owner_tenant_id, integration_id = owned_hikcentral_id(my_conn, owner_tenant_id)
            self.pg_config = prepare_hikcentral(my_conn, owner_tenant_id, integration_id)
            tenant_id = owner_tenant_id
            my_cur = my_conn.cursor(dictionary=True)
            pg_conn = self.get_pg_connection()
            pg_cur = pg_conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            pg_cur.execute("""SELECT employee_id, person_name, access_datetime, direction, department
                              FROM access_records WHERE access_datetime > '2025-01-01'
                              ORDER BY access_datetime ASC""")
            summary = dict(processed=0, skipped_unmapped=0, skipped_invalid=0, duplicates=0, failed=0)
            for row in pg_cur.fetchall():
                try:
                    external = row['employee_id'] if isinstance(row, dict) else row[0]
                    dt = row['access_datetime'] if isinstance(row, dict) else row[2]
                    external = normalize_external_id(external)
                    if not isinstance(dt, datetime):
                        raise ValueError('Invalid timestamp')
                    # Preserve the existing provider wall-clock attendance semantics.
                    dt = dt.replace(tzinfo=None)
                except (IntegrationError, ValueError, TypeError, KeyError, IndexError):
                    summary['skipped_invalid'] += 1
                    logger.warning('record_rejected: invalid_provider_record')
                    continue
                mysql_emp_id = resolve(my_conn, tenant_id, integration_id, 'employee', external)
                if mysql_emp_id is None:
                    summary['skipped_unmapped'] += 1
                    logger.warning('record_rejected: unmapped_identity')
                    continue
                my_cur.execute('''SELECT id,check_in_time,check_out_time FROM attendance
                                  WHERE tenant_id=%s AND employee_id=%s AND date=%s''',
                               (tenant_id, mysql_emp_id, dt.date()))
                existing = my_cur.fetchone()
                if not existing:
                    if dt.hour >= 14:
                        my_cur.execute('''INSERT INTO attendance
                                          (tenant_id,employee_id,date,check_out_time,total_hours,status,remarks)
                                          VALUES (%s,%s,%s,%s,0,'Present','Synced: Late Swipe')''',
                                       (tenant_id, mysql_emp_id, dt.date(), dt))
                    else:
                        my_cur.execute('''INSERT INTO attendance
                                          (tenant_id,employee_id,date,check_in_time,status,remarks)
                                          VALUES (%s,%s,%s,%s,%s,'Synced: Entry')''',
                                       (tenant_id, mysql_emp_id, dt.date(), dt, 'Late' if dt.hour >= 10 else 'Present'))
                elif existing['check_in_time'] and dt < existing['check_in_time']:
                    my_cur.execute('UPDATE attendance SET check_in_time=%s WHERE id=%s AND tenant_id=%s',
                                   (dt, existing['id'], tenant_id))
                elif ((not existing['check_in_time'] or dt > existing['check_in_time'])
                      and (not existing['check_out_time'] or dt > existing['check_out_time'])):
                    start = existing['check_in_time'] or dt
                    hours = round((dt - start).total_seconds() / 3600, 2)
                    my_cur.execute('''UPDATE attendance SET check_out_time=%s,total_hours=%s
                                      WHERE id=%s AND tenant_id=%s''',
                                   (dt, hours, existing['id'], tenant_id))
                else:
                    summary['duplicates'] += 1
                    continue
                summary['processed'] += 1
            if connection is None:
                my_conn.commit()
            logger.info('HikCentral synchronization completed: %s', summary)
            return True, summary
        except Exception:
            logger.error('HikCentral synchronization failed')
            if my_conn is not None:
                my_conn.rollback()
            return False, 'integration_sync_failed'
        finally:
            for resource in (pg_cur, pg_conn, my_cur, my_conn if connection is None else None):
                if resource is not None:
                    try:
                        resource.close()
                    except Exception:
                        logger.warning('integration_cleanup_unavailable')
            self.pg_config = None


if __name__ == '__main__':
    from scheduler import sync_hikcentral
    sync_hikcentral()
