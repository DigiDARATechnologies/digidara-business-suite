import psycopg2
import psycopg2.extras
import mysql.connector
from config import Config
from db import get_db_connection
from datetime import datetime
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class HikCentralSync:
    def __init__(self):
        self.pg_config = {
            'host': Config.PG_HOST,
            'user': Config.PG_USER,
            'password': Config.PG_PASSWORD,
            'database': Config.PG_NAME,
            'port': Config.PG_PORT,
            'connect_timeout': 10,
            'options': '-c statement_timeout=60000'
        }

    def get_pg_connection(self):
        return psycopg2.connect(**self.pg_config)

    def sync_data(self, owner_tenant_id=None, connection=None):
        """Sync HikCentral data to MySQL attendance.

        N13: owner_tenant_id must be the explicitly resolved tenant that owns
        the legacy integration.  If omitted the method resolves it from Config
        (backward compat for direct __main__ invocation only).  All employee-ID
        lookups are scoped to this single owner tenant; foreign-ID collisions are
        rejected before any write.
        """
        logger.info("Starting HikCentral synchronization...")
        pg_conn = None
        my_conn = None
        my_cur = None
        try:
            # Durable jobs own this connection and commit attendance with completion.
            my_conn = connection if connection is not None else get_db_connection()
            my_cur = my_conn.cursor(dictionary=True)
            if owner_tenant_id is None:
                my_cur.execute("SELECT id FROM tenants WHERE slug=%s AND status='ACTIVE'", (Config.LEGACY_INTEGRATION_OWNER_SLUG,))
            else:
                my_cur.execute("SELECT id FROM tenants WHERE id=%s AND slug=%s AND status='ACTIVE'", (owner_tenant_id, Config.LEGACY_INTEGRATION_OWNER_SLUG))
            legacy_tenant = my_cur.fetchone()
            if not legacy_tenant:
                raise RuntimeError("Legacy integration owner tenant is unavailable")
            tenant_id = legacy_tenant['id']

            pg_conn = self.get_pg_connection()
            pg_cur = pg_conn.cursor(cursor_factory=psycopg2.extras.DictCursor) if hasattr(psycopg2.extras, 'DictCursor') else pg_conn.cursor()
            
            # Fetch latest records from HikCentral (filtering out very old test data)
            pg_cur.execute("""
                SELECT employee_id, person_name, access_datetime, direction, department 
                FROM access_records 
                WHERE access_datetime > '2025-01-01'
                ORDER BY access_datetime ASC 
            """)
            records = pg_cur.fetchall()
            
            synced_count = 0
            for row in records:
                if isinstance(row, dict):
                    emp_id_val = row['employee_id']
                    name = row['person_name']
                    dt = row['access_datetime']
                    direction = row['direction']
                    dept = row['department']
                else:
                    emp_id_val, name, dt, direction, dept = row[0:5]

                if not emp_id_val or not dt: continue

                # N13: Reject non-integer or non-exact external IDs to prevent coercion attacks
                if type(emp_id_val) is not int:
                    logger.warning("record_rejected: invalid_external_id_type")
                    continue

                # Strip timezone info to keep it exactly as it appears in HikCentral
                if hasattr(dt, 'replace'):
                    dt = dt.replace(tzinfo=None)

                # N13: Verify the external ID maps to an employee in the configured owner tenant
                my_cur.execute("SELECT id, tenant_id FROM employees WHERE id=%s", (emp_id_val,))
                emp = my_cur.fetchone()

                if emp and emp['tenant_id'] != tenant_id:
                    # External ID collides with an employee in a different tenant — reject safely
                    logger.warning("record_rejected: external_id_collision")
                    continue

                if not emp:
                    # Create basic employee profile for the owner tenant only
                    names = str(name).split(' ', 1)
                    fname = names[0]
                    lname = names[1] if len(names) > 1 else "User"
                    
                    my_cur.execute("""
                        INSERT IGNORE INTO employees (id, tenant_id, first_name, last_name, email, department, designation, status)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """, (emp_id_val, tenant_id, fname, lname, f"{emp_id_val}@company.com", dept or "Staff", "Imported", "Active"))
                    if my_cur.rowcount != 1:
                        my_cur.execute("SELECT id, tenant_id FROM employees WHERE id=%s", (emp_id_val,))
                        raced = my_cur.fetchone()
                        if not raced or raced['tenant_id'] != tenant_id:
                            logger.warning("record_rejected: external_id_collision")
                            continue
                    mysql_emp_id = emp_id_val
                else:
                    mysql_emp_id = emp['id']

                # 2. Logic: First punch of day is IN, any later punch updates OUT
                att_date = dt.date()
                
                my_cur.execute("SELECT id,check_in_time,check_out_time FROM attendance WHERE tenant_id=%s AND employee_id=%s AND date=%s", (tenant_id, mysql_emp_id, att_date))
                existing = my_cur.fetchone()
                
                if not existing:
                    # New record for the day
                    status = 'Present'
                    if dt.date() == datetime.now().date():
                        logger.info(f"Adding NEW record for ({mysql_emp_id}) on {att_date} at {dt.time()}")
                    
                    # If first swipe is after 2 PM, it's likely actually a check-out 
                    if dt.hour >= 14:
                        my_cur.execute("""
                            INSERT INTO attendance (tenant_id, employee_id, date, check_out_time, total_hours, status, remarks)
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """, (tenant_id, mysql_emp_id, att_date, dt, 0.0, status, f"Synced: {direction or 'Late Swipe'}"))
                    else:
                        if dt.hour >= 10: status = 'Late'
                        my_cur.execute("""
                            INSERT INTO attendance (tenant_id, employee_id, date, check_in_time, status, remarks)
                            VALUES (%s, %s, %s, %s, %s, %s)
                        """, (tenant_id, mysql_emp_id, att_date, dt, status, f"Synced: {direction or 'Entry'}"))
                else:
                    # Record already exists for this day. 
                    # If this swipe is earlier than check_in, it's the new check_in.
                    # If this swipe is later than check_in, it's the check_out.
                    
                    if existing['check_in_time'] and dt < existing['check_in_time']:
                        # New earlier punch found
                        my_cur.execute("UPDATE attendance SET check_in_time=%s WHERE id=%s AND tenant_id=%s", (dt, existing['id'], tenant_id))
                    elif not existing['check_in_time'] or dt > existing['check_in_time']:
                        # This is a later punch (Check-Out)
                        start = existing['check_in_time'] or dt
                        diff = dt - start
                        total_hours = round(diff.total_seconds() / 3600, 2)
                        my_cur.execute("""
                            UPDATE attendance 
                            SET check_out_time = %s, total_hours = %s 
                            WHERE id=%s AND tenant_id=%s
                        """, (dt, total_hours, existing['id'], tenant_id))
                
                synced_count += 1
            
            if connection is None:
                my_conn.commit()
            logger.info(f"Successfully synced {synced_count} records.")
            return True, synced_count
            
        except Exception as e:
            logger.error("HikCentral synchronization failed")
            if my_conn: my_conn.rollback()
            return False, 'integration_sync_failed'
        finally:
            if my_cur: my_cur.close()
            if pg_conn: pg_conn.close()
            if my_conn and connection is None: my_conn.close()

if __name__ == "__main__":
    sync = HikCentralSync()
    sync.sync_data()
