"""Assign platform ownership only inside the original DigiDARA tenant.

Existing customer-tenant administrators remain COMPANY_ADMIN.  On an upgraded
installation, the earliest active DigiDARA company administrator becomes the
platform owner when no platform owner has already been assigned.
"""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        # Restored production dumps retain the original database account as
        # this trigger's DEFINER. The disposable real-data migration gate uses
        # a different account, so any membership UPDATE would otherwise fail
        # with MySQL 1449. Recreate the application-owned trigger under the
        # current migration account without changing its behavior.
        cursor.execute("DROP TRIGGER IF EXISTS people_session_membership_revoke")
        cursor.execute("""
            CREATE TRIGGER people_session_membership_revoke
            AFTER UPDATE ON tenant_memberships FOR EACH ROW
            BEGIN
                IF NEW.status <> 'ACTIVE'
                   OR OLD.user_id <> NEW.user_id
                   OR OLD.tenant_id <> NEW.tenant_id
                   OR NOT (OLD.employee_id <=> NEW.employee_id) THEN
                    UPDATE refresh_tokens
                    SET revoked_at=COALESCE(revoked_at,CURRENT_TIMESTAMP)
                    WHERE membership_id=OLD.id;
                END IF;
            END
        """)

        cursor.execute("""
            SELECT tm.id
            FROM tenant_memberships tm
            JOIN tenants t ON t.id=tm.tenant_id
            WHERE t.slug='digidara' AND tm.role='PLATFORM_SUPER_ADMIN'
            LIMIT 1
        """)
        if cursor.fetchone():
            return

        cursor.execute("""
            SELECT tm.id
            FROM tenant_memberships tm
            JOIN tenants t ON t.id=tm.tenant_id
            JOIN users u ON u.id=tm.user_id
            WHERE t.slug='digidara'
              AND tm.role='COMPANY_ADMIN'
              AND tm.status='ACTIVE'
              AND u.account_status='Active'
            ORDER BY tm.id
            LIMIT 1
            FOR UPDATE
        """)
        candidate = cursor.fetchone()
        if candidate:
            cursor.execute(
                "UPDATE tenant_memberships SET role='PLATFORM_SUPER_ADMIN' WHERE id=%s",
                (candidate[0],),
            )
    finally:
        cursor.close()
