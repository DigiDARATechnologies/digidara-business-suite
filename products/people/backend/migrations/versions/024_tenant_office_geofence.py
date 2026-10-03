"""Store the primary attendance office independently for every tenant."""


def _column(cursor, table, column):
    cursor.execute(
        "SELECT 1 FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s",
        (table, column),
    )
    return bool(cursor.fetchone())


def upgrade(conn):
    cursor = conn.cursor()
    try:
        if not _column(cursor, "company_profile", "office_latitude"):
            cursor.execute("ALTER TABLE company_profile ADD COLUMN office_latitude DECIMAL(10,7) NULL")
        if not _column(cursor, "company_profile", "office_longitude"):
            cursor.execute("ALTER TABLE company_profile ADD COLUMN office_longitude DECIMAL(10,7) NULL")
        if not _column(cursor, "company_profile", "geofence_radius_meters"):
            cursor.execute("ALTER TABLE company_profile ADD COLUMN geofence_radius_meters INT NULL")

        # Preserve the legacy single-office behavior for organizations that
        # already had GPS fencing enabled. New organizations must configure
        # their own office before enabling the fence.
        cursor.execute("""
            UPDATE company_profile
            SET office_latitude=COALESCE(office_latitude, 10.8315000),
                office_longitude=COALESCE(office_longitude, 78.6937000),
                geofence_radius_meters=COALESCE(geofence_radius_meters, 100)
            WHERE gps_fence=TRUE
        """)
        cursor.execute("ALTER TABLE company_profile MODIFY COLUMN gps_fence BOOLEAN DEFAULT FALSE")
    finally:
        cursor.close()
