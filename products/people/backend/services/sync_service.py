"""HikCentral attendance import through explicit tenant-owned employee mappings."""
from datetime import datetime
import hashlib
import logging
import os
import re
import secrets

import psycopg2
import psycopg2.extras

from db import get_db_connection
from services.integration_config import IntegrationError
from services.integration_mappings import normalize_external_id, resolve, save_mapping
from services.password_policy import hash_password
from services.employee_numbers import next_employee_number

logger = logging.getLogger(__name__)


def auto_provision_enabled():
    return os.environ.get('HIKCENTRAL_AUTO_PROVISION', 'false').strip().lower() in ('1', 'true', 'yes')


def provider_name(row, external):
    first = str(row['first_name'] or '').strip()
    last = str(row['last_name'] or '').strip()
    if not first and not last:
        parts = re.split(r'\s+', str(row['person_name'] or '').strip())
        first = parts[0] if parts else 'HikCentral'
        last = ' '.join(parts[1:]) if len(parts) > 1 else f'Employee {external}'
    return first[:100] or 'HikCentral', last[:100] or f'Employee {external}'


def ensure_employee_account(connection, cursor, tenant_id, employee_id, email):
    cursor.execute('SELECT id FROM users WHERE tenant_id=%s AND employee_id=%s',
                   (tenant_id, employee_id))
    existing = cursor.fetchone()
    if existing:
        cursor.execute('SELECT username FROM users WHERE id=%s', (existing['id'],))
        username = cursor.fetchone()['username']
        if username.startswith('hikcentral_'):
            cursor.execute('''SELECT id FROM users
                              WHERE tenant_id=%s AND username=%s AND id<>%s''',
                           (tenant_id, email, existing['id']))
            if cursor.fetchone():
                raise RuntimeError('Automatic HikCentral email username is already in use')
            cursor.execute('UPDATE users SET username=%s WHERE id=%s', (email, existing['id']))
            cursor.execute('''UPDATE employee_credentials SET username=%s
                              WHERE tenant_id=%s AND employee_id=%s''',
                           (email, tenant_id, employee_id))
        return None
    activation_token = secrets.token_urlsafe(32)
    password_hash = hash_password(secrets.token_urlsafe(32))
    username = email
    cursor.execute('''INSERT INTO users
                      (tenant_id,employee_id,username,email,password_hash,role,account_status)
                      VALUES (%s,%s,%s,%s,%s,'Employee','Suspended')''',
                   (tenant_id, employee_id, username, email, password_hash))
    user_id = cursor.lastrowid
    cursor.execute('''INSERT INTO employee_credentials
                      (tenant_id,employee_id,username,password,role,account_status)
                      VALUES (%s,%s,%s,%s,'Employee','Suspended')''',
                   (tenant_id, employee_id, username, password_hash))
    cursor.execute('''INSERT INTO tenant_memberships
                      (tenant_id,user_id,employee_id,role,status)
                      VALUES (%s,%s,%s,'EMPLOYEE','ACTIVATION_REQUIRED')''',
                   (tenant_id, user_id, employee_id))
    cursor.execute('''INSERT INTO account_activation_tokens
                      (user_id,token_hash,expires_at)
                      VALUES (%s,%s,DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 24 HOUR))''',
                   (user_id, hashlib.sha256(activation_token.encode()).hexdigest()))
    return {'email': email, 'token': activation_token, 'token_id': cursor.lastrowid}


def auto_provision_employee(connection, cursor, tenant_id, integration_id, external, row):
    domain = os.environ.get('HIKCENTRAL_EMAIL_DOMAIN', '').strip().lower()
    if not re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,}', domain):
        raise RuntimeError('HIKCENTRAL_EMAIL_DOMAIN is missing or invalid')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._%+-]*', external):
        raise RuntimeError('HikCentral employee ID cannot form an email address')
    email = f'{external}@{domain}'
    cursor.execute('SELECT id FROM employees WHERE tenant_id=%s AND email=%s FOR UPDATE',
                   (tenant_id, email))
    existing = cursor.fetchone()
    if existing:
        employee_id = existing['id']
        first_name, _ = provider_name(row, external)
    else:
        first_name, last_name = provider_name(row, external)
        employee_number = next_employee_number(cursor, tenant_id)
        cursor.execute('''INSERT INTO employees
                          (tenant_id,first_name,last_name,email,status,employee_number)
                          VALUES (%s,%s,%s,%s,'Active',%s)''',
                       (tenant_id, first_name, last_name, email, employee_number))
        employee_id = cursor.lastrowid
    save_mapping(connection, tenant_id, None, integration_id,
                 {'entity_type': 'employee', 'external_id': external,
                  'local_entity_id': employee_id, 'enabled': True})
    activation = ensure_employee_account(connection, cursor, tenant_id, employee_id, email)
    logger.info('HikCentral employee provisioned: external_id=%s local_entity_id=%s',
                external, employee_id)
    return employee_id, activation


def reconcile_auto_usernames(cursor, tenant_id):
    domain = os.environ.get('HIKCENTRAL_EMAIL_DOMAIN', '').strip().lower()
    if not re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,}', domain):
        raise RuntimeError('HIKCENTRAL_EMAIL_DOMAIN is missing or invalid')
    cursor.execute('''SELECT u.id, u.employee_id, u.email
                      FROM users u
                      WHERE u.tenant_id=%s AND u.username LIKE 'hikcentral_%%'
                      AND u.email LIKE %s''', (tenant_id, f'%@{domain}'))
    for user in cursor.fetchall():
        cursor.execute('''SELECT id FROM users
                          WHERE tenant_id=%s AND username=%s AND id<>%s''',
                       (tenant_id, user['email'], user['id']))
        if cursor.fetchone():
            raise RuntimeError('Automatic HikCentral email username is already in use')
        cursor.execute('UPDATE users SET username=%s WHERE id=%s',
                       (user['email'], user['id']))
        cursor.execute('''UPDATE employee_credentials SET username=%s
                          WHERE tenant_id=%s AND employee_id=%s''',
                       (user['email'], tenant_id, user['employee_id']))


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
            if auto_provision_enabled():
                reconcile_auto_usernames(my_cur, tenant_id)
            pg_conn = self.get_pg_connection()
            pg_cur = pg_conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            pg_cur.execute("""SELECT employee_id, person_name, first_name, last_name,
                                     access_datetime, direction, department
                              FROM access_records WHERE access_datetime > '2025-01-01'
                              ORDER BY access_datetime ASC""")
            summary = dict(processed=0, skipped_unmapped=0, skipped_invalid=0, duplicates=0, failed=0)
            pending_activations = []
            for row in pg_cur.fetchall():
                try:
                    external = row['employee_id'] if isinstance(row, dict) else row[0]
                    dt = row['access_datetime'] if isinstance(row, dict) else row[4]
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
                    if auto_provision_enabled():
                        mysql_emp_id, activation = auto_provision_employee(
                            my_conn, my_cur, tenant_id, integration_id, external, row
                        )
                        if activation:
                            pending_activations.append(activation)
                    else:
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
                                          (tenant_id,employee_id,date,check_out_time,total_hours,status,remarks,attendance_source)
                                          VALUES (%s,%s,%s,%s,0,'Present','Synced: Late Swipe','HIKVISION')''',
                                       (tenant_id, mysql_emp_id, dt.date(), dt))
                    else:
                        my_cur.execute('''INSERT INTO attendance
                                          (tenant_id,employee_id,date,check_in_time,status,remarks,attendance_source)
                                          VALUES (%s,%s,%s,%s,%s,'Synced: Entry','HIKVISION')''',
                                       (tenant_id, mysql_emp_id, dt.date(), dt, 'Late' if dt.hour >= 10 else 'Present'))
                elif existing['check_in_time'] and dt < existing['check_in_time']:
                    my_cur.execute("""UPDATE attendance SET check_in_time=%s,
                                      attendance_source=CASE WHEN attendance_source IN ('HIKVISION','MIXED')
                                          THEN attendance_source ELSE 'MIXED' END
                                      WHERE id=%s AND tenant_id=%s""",
                                   (dt, existing['id'], tenant_id))
                elif ((not existing['check_in_time'] or dt > existing['check_in_time'])
                      and (not existing['check_out_time'] or dt > existing['check_out_time'])):
                    start = existing['check_in_time'] or dt
                    hours = round((dt - start).total_seconds() / 3600, 2)
                    my_cur.execute('''UPDATE attendance SET check_out_time=%s,total_hours=%s,
                                      attendance_source=CASE WHEN attendance_source IN ('HIKVISION','MIXED')
                                          THEN attendance_source ELSE 'MIXED' END
                                      WHERE id=%s AND tenant_id=%s''',
                                   (dt, hours, existing['id'], tenant_id))
                else:
                    summary['duplicates'] += 1
                    continue
                summary['processed'] += 1
            if connection is None:
                my_conn.commit()
            summary['_pending_activations'] = pending_activations
            log_summary = {key: value for key, value in summary.items() if key != '_pending_activations'}
            logger.info('HikCentral synchronization completed: %s', log_summary)
            return True, summary
        except Exception:
            # Keep provider payloads and exception text out of application logs.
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
