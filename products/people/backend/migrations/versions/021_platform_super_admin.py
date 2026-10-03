"""Assign platform ownership only inside the original DigiDARA tenant.

Existing customer-tenant administrators remain COMPANY_ADMIN.  On an upgraded
installation, the earliest active DigiDARA company administrator becomes the
platform owner when no platform owner has already been assigned.
"""


def upgrade(conn):
    cursor = conn.cursor()
    try:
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
