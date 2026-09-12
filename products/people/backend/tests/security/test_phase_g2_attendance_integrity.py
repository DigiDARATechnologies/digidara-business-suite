"""G2 geofence, attendance-session, migration and report integrity."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from decimal import Decimal
import inspect

import mysql.connector
import pytest

from services import attendance_integrity as integrity
from test_phase_a import state
from db import get_db_connection


@pytest.mark.parametrize("lat,lon", [(-90,-180),(90,180),(0,0),(10.8315,78.6937),(Decimal('1.2'),Decimal('2.3'))])
def test_coordinates_valid(lat,lon):
    assert integrity.coordinates(lat,lon)==(Decimal(str(lat)),Decimal(str(lon)))


@pytest.mark.parametrize("lat,lon", [(91,0),(-91,0),(0,181),(0,-181),('NaN',0),('Infinity',0),(0,'-Infinity'),(True,0),(0,False),(None,0),(0,None),('x',0)])
def test_coordinates_invalid(lat,lon):
    with pytest.raises(integrity.AttendanceError): integrity.coordinates(lat,lon)


@pytest.mark.parametrize("value,expected", [(None,'0'),(0,'0'),('0.1','0.1'),(25,'25'),(50,'50')])
def test_accuracy_valid(value,expected): assert integrity.accuracy(value)==Decimal(expected)


@pytest.mark.parametrize("value", [-1,50.01,100,'NaN','Infinity','-Infinity',True,False,'bad',[],{}])
def test_accuracy_invalid(value):
    with pytest.raises(integrity.AttendanceError): integrity.accuracy(value)


class Cursor:
    def __init__(self,row): self.row=row; self.sql=[]
    def execute(self,sql,params): self.sql.append((sql,params))
    def fetchone(self): return self.row


def test_missing_profile_enforces_and_exact_location_passes():
    result=integrity.geofence(Cursor(None),7,10,20,0,10,20,100)
    assert result['enabled'] and result['distance']==0


def test_explicit_disabled_profile_preserved_without_coordinates():
    result=integrity.geofence(Cursor({'gps_fence':0}),7,None,None,'bad',10,20,100)
    assert not result['enabled']


def test_accuracy_tolerance_is_capped():
    cursor=Cursor({'gps_fence':1})
    result=integrity.geofence(cursor,7,0,0,50,0,0,100)
    assert result['effective_radius']==Decimal('125')


def test_just_outside_effective_boundary_rejected(monkeypatch):
    monkeypatch.setattr(integrity,'distance_meters',lambda *a:Decimal('125.0001'))
    with pytest.raises(integrity.AttendanceError): integrity.geofence(Cursor(None),1,0,0,50,0,0,100)


def test_exact_effective_boundary_allowed(monkeypatch):
    monkeypatch.setattr(integrity,'distance_meters',lambda *a:Decimal('125'))
    assert integrity.geofence(Cursor(None),1,0,0,50,0,0,100)['distance']==125


@pytest.mark.parametrize('start,end',[(datetime(2026,9,8,22),datetime(2026,9,9,6)),(datetime(2026,9,9,9),datetime(2026,9,9,9))])
def test_checkout_order_valid(start,end): integrity.validate_checkout(start,end)


@pytest.mark.parametrize('start,end',[(datetime(2026,9,9,9),datetime(2026,9,9,8)),(None,datetime.now()),(datetime.now(),None),('x','y')])
def test_checkout_order_invalid(start,end):
    with pytest.raises(integrity.AttendanceError): integrity.validate_checkout(start,end)


def test_migration_and_historical_rows_preserved(state):
    state['sql']("INSERT INTO employee_checkins(tenant_id,employee_id,checkin_time,checkout_time,status) VALUES(1,101,'2026-09-01 09:00','2026-09-01 18:00','Checked Out')")
    assert state['sql']("SELECT COUNT(*) n FROM employee_checkins WHERE tenant_id=1 AND employee_id=101",rows=True)[0]['n']==1
    assert state['sql']("SELECT COUNT(*) n FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND INDEX_NAME='uq_checkins_one_open_session'",rows=True)[0]['n']>=1


def _open_session():
    conn=get_db_connection(); cur=conn.cursor()
    try:
        cur.execute("INSERT INTO employee_checkins(tenant_id,employee_id,open_employee_id,checkin_time,status) VALUES(1,101,101,'2026-09-09 09:00','Checked In')")
        conn.commit(); return 'ok'
    except mysql.connector.IntegrityError:
        conn.rollback(); return 'duplicate'
    finally: cur.close(); conn.close()


def test_concurrent_open_session_database_guard(state):
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(lambda _: _open_session(),range(2)))
    assert sorted(results)==['duplicate','ok']
    assert state['sql']("SELECT COUNT(*) n FROM employee_checkins WHERE tenant_id=1 AND employee_id=101 AND checkout_time IS NULL",rows=True)[0]['n']==1


def test_open_session_guard_is_tenant_scoped(state):
    state['sql']("INSERT INTO employee_checkins(tenant_id,employee_id,open_employee_id,checkin_time,status) VALUES(1,101,101,'2026-09-09 09:00','Checked In')")
    state['sql']("INSERT INTO employee_checkins(tenant_id,employee_id,open_employee_id,checkin_time,status) VALUES(2,201,201,'2026-09-09 09:00','Checked In')")
    assert state['sql']("SELECT COUNT(*) n FROM employee_checkins WHERE checkout_time IS NULL",rows=True)[0]['n']==2


def test_routes_lock_and_overnight_query_are_explicit():
    import routes.checkin as route
    source=inspect.getsource(route)
    assert 'FOR UPDATE' in source
    assert 'checkout_time IS NULL' in source
    checkout=inspect.getsource(route.create_checkout)
    assert 'DATE(checkin_time)=%s AND checkout_time IS NULL' not in checkout
    assert "alreadyCheckedOut" in checkout


def test_reports_use_distinct_employee_and_local_day():
    import routes.attendance as route
    source=inspect.getsource(route)
    assert 'COUNT(DISTINCT employee_id)' in source
    assert 'today_local()' in source
    assert 'SUM(CASE WHEN LOWER(status)' not in source


def test_provider_mapping_safety_remains_explicit():
    from services import sync_service
    source=inspect.getsource(sync_service.HikCentralSync.sync_data)
    assert "resolve(my_conn, tenant_id, integration_id, 'employee', external)" in source
    assert 'skipped_unmapped' in source
    assert 'mysql_emp_id = external' not in source
