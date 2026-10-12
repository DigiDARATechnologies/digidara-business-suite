from importlib import import_module
from pathlib import Path


def test_checkin_backfill_migration_is_installed_after_attendance_source():
    versions = sorted(
        path.name for path in
        (Path(__file__).resolve().parents[2] / "migrations" / "versions").glob("[0-9][0-9][0-9]_*.py")
    )
    start = versions.index("024_tenant_office_geofence.py")
    assert versions[start:start + 3] == [
        "024_tenant_office_geofence.py",
        "025_attendance_source.py",
        "026_backfill_checkin_attendance.py",
    ]


def test_tenant_office_geofence_migration_is_rerun_safe_and_tenant_scoped():
    migration = import_module("migrations.versions.024_tenant_office_geofence")
    source = Path(migration.__file__).read_text()
    assert source.count('if not _column(cursor, "company_profile"') == 3
    assert "office_latitude" in source
    assert "office_longitude" in source
    assert "geofence_radius_meters" in source
    assert "WHERE gps_fence=TRUE" in source


def test_attendance_source_migration_backfills_existing_provider_records():
    migration = import_module("migrations.versions.025_attendance_source")
    source = Path(migration.__file__).read_text()
    assert "attendance_source" in source
    assert "HIKVISION" in source
    assert "WFH" in source
    assert "WHERE attendance_source='MANUAL'" in source


def test_geofence_and_hikvision_write_normalized_attendance_sources():
    root = Path(__file__).resolve().parents[2]
    checkin = (root / "routes" / "checkin.py").read_text()
    hikvision = (root / "services" / "sync_service.py").read_text()
    attendance = (root / "routes" / "attendance.py").read_text()
    assert "'GEOFENCE'" in checkin
    assert "attendance_source" in checkin
    assert "'HIKVISION'" in hikvision
    assert "'MIXED'" in hikvision
    assert "a.attendance_source" in attendance


def test_legacy_checkin_sessions_are_backfilled_without_overwriting_larger_history():
    migration = import_module("migrations.versions.026_backfill_checkin_attendance")
    source = Path(migration.__file__).read_text()
    assert "FROM employee_checkins" in source
    assert "WHERE NOT EXISTS" in source
    assert "Backfilled from employee check-in sessions" in source
    assert "GREATEST(COALESCE(a.total_hours,0),s.worked_hours)" in source
    assert "a.attendance_source='MIXED'" in source
