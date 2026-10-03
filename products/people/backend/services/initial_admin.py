"""Optional first-admin provisioning; never reconcile existing identities by email."""
from config import Config
from db import get_db_connection
from services.password_policy import hash_password
from services.employee_numbers import next_employee_number


def provision_initial_admin():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT COUNT(*) FROM users')
        if cursor.fetchone()[0]:
            return
        if not Config.ADMIN_EMAIL and not Config.ADMIN_PASSWORD:
            return  # Schema-only setup is supported.
        if not Config.ADMIN_EMAIL or not Config.ADMIN_PASSWORD:
            raise ValueError('Both ADMIN_EMAIL and ADMIN_PASSWORD are required for first-admin provisioning')
        password_hash = hash_password(Config.ADMIN_PASSWORD)
        cursor.execute("SELECT id FROM tenants WHERE slug='digidara' FOR UPDATE")
        tenant_id = cursor.fetchone()[0]
        employee_number = next_employee_number(cursor, tenant_id)
        cursor.execute("INSERT INTO employees (tenant_id,first_name,last_name,email,designation,department,employee_number) VALUES (%s,'Admin','User',%s,'Administrator','Staff',%s)", (tenant_id, Config.ADMIN_EMAIL, employee_number))
        employee_id = cursor.lastrowid
        cursor.execute("INSERT INTO users (tenant_id,employee_id,username,email,password_hash,role) VALUES (%s,%s,'admin',%s,%s,'Admin')", (tenant_id, employee_id, Config.ADMIN_EMAIL, password_hash))
        user_id = cursor.lastrowid
        cursor.execute("INSERT INTO tenant_memberships (tenant_id,user_id,employee_id,role,status) VALUES (%s,%s,%s,'PLATFORM_SUPER_ADMIN','ACTIVE')", (tenant_id, user_id, employee_id))
        cursor.execute("INSERT INTO employee_credentials (tenant_id,employee_id,username,password,role) VALUES (%s,%s,'admin',%s,'Admin')", (tenant_id, employee_id, password_hash))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
