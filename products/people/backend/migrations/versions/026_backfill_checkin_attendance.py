"""Backfill normalized attendance from check-in sessions created before v025."""


AGGREGATE_SQL = """
    SELECT tenant_id,employee_id,DATE(checkin_time) AS work_date,
           MIN(checkin_time) AS first_checkin,
           MAX(checkout_time) AS last_checkout,
           COALESCE(SUM(CASE WHEN checkout_time IS NOT NULL
               THEN TIMESTAMPDIFF(SECOND,checkin_time,checkout_time) ELSE 0 END),0)/3600 AS worked_hours,
           CASE
               WHEN SUM(work_mode='WFH')=COUNT(*) THEN 'WFH'
               WHEN SUM(work_mode='Office')=COUNT(*) THEN 'GEOFENCE'
               ELSE 'MIXED'
           END AS source,
           CASE
               WHEN SUM(work_mode='WFH')=COUNT(*) THEN 'WFH'
               WHEN HOUR(MIN(checkin_time))>=10 THEN 'Late'
               ELSE 'Present'
           END AS attendance_status
    FROM employee_checkins
    GROUP BY tenant_id,employee_id,DATE(checkin_time)
"""


def upgrade(conn):
    cursor = conn.cursor()
    try:
        # Create the daily row when the legacy session never reached attendance.
        cursor.execute(f"""
            INSERT INTO attendance
                (tenant_id,employee_id,date,check_in_time,check_out_time,total_hours,
                 status,remarks,attendance_source)
            SELECT s.tenant_id,s.employee_id,s.work_date,s.first_checkin,s.last_checkout,
                   s.worked_hours,s.attendance_status,'Backfilled from employee check-in sessions',s.source
            FROM ({AGGREGATE_SQL}) s
            WHERE NOT EXISTS (
                SELECT 1 FROM attendance a
                WHERE a.tenant_id=s.tenant_id AND a.employee_id=s.employee_id AND a.date=s.work_date
            )
        """)

        # Merge legacy sessions into a pre-existing Hikvision/manual day without
        # shrinking its time range or replacing a larger recorded hour total.
        cursor.execute(f"""
            UPDATE attendance a
            JOIN ({AGGREGATE_SQL}) s
              ON s.tenant_id=a.tenant_id AND s.employee_id=a.employee_id AND s.work_date=a.date
            SET a.check_in_time=CASE
                    WHEN a.check_in_time IS NULL OR s.first_checkin<a.check_in_time THEN s.first_checkin
                    ELSE a.check_in_time END,
                a.check_out_time=CASE
                    WHEN s.last_checkout IS NULL THEN a.check_out_time
                    WHEN a.check_out_time IS NULL OR s.last_checkout>a.check_out_time THEN s.last_checkout
                    ELSE a.check_out_time END,
                a.total_hours=GREATEST(COALESCE(a.total_hours,0),s.worked_hours),
                a.status=CASE WHEN a.status IN ('Absent','') OR a.status IS NULL
                    THEN s.attendance_status ELSE a.status END,
                a.attendance_source=CASE
                    WHEN a.attendance_source=s.source OR a.attendance_source='MIXED' THEN a.attendance_source
                    ELSE 'MIXED' END
        """)
    finally:
        cursor.close()
