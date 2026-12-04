"""Phase C HTTP/SQL regressions. Only the existing disposable MySQL fixture is used."""
import datetime

import pytest

from test_phase_a import state, HASH, PASSWORD
from config import Config
from services.sync_service import HikCentralSync
from services.whatsapp_service import WhatsAppService


@pytest.fixture
def phase_c(state, monkeypatch):
    monkeypatch.setenv('HIKCENTRAL_AUTO_PROVISION', 'false')
    # Complete both tenants' role matrices without changing Phase A/B fixtures.
    for uid, emp, employee_number, role in ((5, 202, 2, 'HR_ADMIN'), (6, 203, 3, 'EMPLOYEE')):
        state['sql']("INSERT INTO employees (id,tenant_id,employee_number,first_name,last_name,email,status) VALUES (%s,2,%s,'Synthetic','Worker',%s,'Active')", (emp, employee_number, f'user{uid}@example.invalid'))
        state['sql']("INSERT INTO users (tenant_id,id,employee_id,username,email,password_hash,role,account_status) VALUES (2,%s,%s,%s,%s,%s,'Employee','Active')", (uid, emp, f'user{uid}', f'user{uid}@example.invalid', HASH))
        state['sql']("INSERT INTO tenant_memberships (id,tenant_id,user_id,employee_id,role,status) VALUES (%s,2,%s,%s,%s,'ACTIVE')", (uid, uid, emp, role))
    alerts = []
    monkeypatch.setattr(WhatsAppService, 'send_leave_application_alert', lambda data: alerts.append(data) or (True, 'mocked'))
    from db import get_db_connection
    from services.integration_config import bootstrap_legacy_hikcentral
    conn = get_db_connection()
    try:
        bootstrap_legacy_hikcentral(conn,'digidara')
        conn.commit()
    finally:
        conn.close()
    state['alerts'] = alerts
    return state


@pytest.mark.parametrize('field,value', [('email','controlled@example.invalid'), ('username','controlled'), ('role','Employee'), ('status','Suspended'), ('account_status','Active'), ('membership_role','EMPLOYEE')])
def test_hr_cannot_mutate_admin_identity_atomically(phase_c, field, value):
    s = phase_c
    before = s['sql']('SELECT email,username,password_hash FROM users WHERE id=3', rows=True)
    response = s['call']('PUT', '/api/employees/103', 2, json={field:value, 'phone':'1234567890'})
    assert response.status_code == 403
    assert s['sql']('SELECT email,username,password_hash FROM users WHERE id=3', rows=True) == before
    assert s['sql']('SELECT phone FROM employees WHERE id=103', rows=True)[0]['phone'] is None


def test_denied_hr_takeover_keeps_original_recovery_destination(phase_c):
    s = phase_c
    assert s['call']('PUT','/api/employees/103',2,json={'email':'controlled@example.invalid'}).status_code == 403
    fake = s['call']('POST','/api/forgot-password',None,json={'email':'controlled@example.invalid'})
    assert not s['sent']
    real = s['call']('POST','/api/forgot-password',None,json={'email':'user3@example.invalid'})
    assert s['sent']['email'] == 'user3@example.invalid'
    assert s['call']('POST','/api/reset-password-now',None,json={'email':'controlled@example.invalid','challenge_id':fake.json['challenge_id'],'token':'000000','password':PASSWORD}).status_code == 400
    # The true account owner can still consume the actual delivered challenge.
    assert s['call']('POST','/api/reset-password-now',None,json={'email':'user3@example.invalid','challenge_id':real.json['challenge_id'],'token':s['sent']['code'],'password':'PhaseC-NewPassword!'}).status_code == 200


@pytest.mark.parametrize('path', ['/api/employees/101', '/api/credentials/1'])
def test_admin_identity_change_revokes_old_sessions(phase_c, path):
    s = phase_c
    old = s['token'](1)
    assert s['call']('PUT',path,3,json={'email':'approved@example.invalid','username':'approved'}).status_code == 200
    assert s['app'].test_client().get('/api/session',headers={'Authorization':'Bearer '+old}).status_code == 401
    assert s['call']('POST','/api/login',None,json={'email':'approved@example.invalid','password':PASSWORD}).status_code == 200
    assert s['call']('POST','/api/forgot-password',None,json={'email':'approved@example.invalid'}).status_code == 200
    assert s['sent']['email'] == 'approved@example.invalid'


def test_hr_profile_and_employee_self_service_remain_available(phase_c):
    s = phase_c
    assert s['call']('PUT','/api/employees/101',2,json={'department':'Support','phone':'1234567890'}).status_code == 200
    assert s['call']('PUT','/api/employees/101',1,json={'phone':'0987654321'}).status_code == 200
    assert s['call']('PUT','/api/employees/101',2,json={'email':'hr-controlled@example.invalid'}).status_code == 403
    assert s['call']('PUT','/api/employees/203',3,json={'email':'foreign@example.invalid'}).status_code == 404


def leave_body(employee_id=101, **extra):
    return dict(employee_id=employee_id, leave_type='Casual', start_date='2026-10-05', end_date='2026-10-05', total_days=1, reason='Synthetic request', contact_number='0000000000', **extra)


@pytest.mark.parametrize('uid', [2,3])
@pytest.mark.parametrize('target', [201,202,203,999999,'invalid',101.0,1.5,True])
def test_leave_rejects_foreign_or_invalid_reference_without_side_effects(phase_c, uid, target):
    s = phase_c
    assert s['call']('POST','/api/leave/apply',uid,json=leave_body(target)).status_code == 404
    assert s['sql']('SELECT COUNT(*) n FROM leave_requests',rows=True)[0]['n'] == 0
    assert s['alerts'] == []



@pytest.mark.parametrize('uid', [1,2,3])
def test_same_tenant_leave_ignores_client_tenant(phase_c, uid):
    s = phase_c
    body = leave_body(101, tenant_id=2, whatsapp_to='untrusted-recipient')
    if uid == 1: body.pop('employee_id')
    assert s['call']('POST','/api/leave/apply',uid,json=body).status_code == 200
    assert s['sql']('SELECT tenant_id,employee_id FROM leave_requests',rows=True) == [{'tenant_id':1,'employee_id':101}]
    assert len(s['alerts']) == 1
    assert not s['alerts'][0].get('whatsapp_to')


def test_employee_cannot_submit_leave_for_another_employee(phase_c):
    assert phase_c['call']('POST','/api/leave/apply',1,json=leave_body(102)).status_code == 404
    assert not phase_c['alerts']


class FakePG:
    def __init__(self, records): self.records = records
    def cursor(self, **kwargs): return self
    def execute(self, *args): pass
    def fetchall(self): return self.records
    def close(self): pass


def mock_pg(monkeypatch, records):
    calls = []
    monkeypatch.setattr(HikCentralSync, 'get_pg_connection', lambda self: calls.append(True) or FakePG(records))
    return calls


@pytest.mark.parametrize('uid,expected', [(3,200),(4,403),(5,403),(6,403)])
def test_sync_owner_gate_precedes_external_io(phase_c, monkeypatch, uid, expected):
    monkeypatch.setattr(Config, 'LEGACY_INTEGRATION_OWNER_SLUG', 'digidara', raising=False)
    calls = mock_pg(monkeypatch, [])
    assert phase_c['call']('POST','/api/sync/hikcentral',uid,json={'tenant_id':1}).status_code == expected
    assert len(calls) == (1 if expected == 200 else 0)


@pytest.mark.parametrize('external_id,expected', [(101,1),(301,0),(201,0),(202,0),('101.0',0),(101.0,0),(True,0)])
def test_sync_checks_employee_ownership_before_attendance(phase_c, monkeypatch, external_id, expected, caplog):
    # F3 requires an operator-proven mapping; unknown IDs no longer create employees.
    phase_c['sql']("""INSERT INTO tenant_integration_mappings
                      (tenant_id,integration_id,entity_type,external_id,local_entity_id)
                      SELECT 1,id,'employee','101',101 FROM tenant_integrations WHERE tenant_id=1""")
    monkeypatch.setattr(Config, 'LEGACY_INTEGRATION_OWNER_SLUG', 'digidara', raising=False)
    mock_pg(monkeypatch, [(external_id,'Synthetic Worker','Synthetic','Worker',datetime.datetime(2026,9,5,9), 'Entry','Synthetic')])
    response = phase_c['call']('POST','/api/sync/hikcentral',3)
    assert response.status_code == 200
    assert response.json['count'] == expected
    rows = phase_c['sql']('SELECT a.tenant_id,e.tenant_id employee_tenant FROM attendance a JOIN employees e ON e.id=a.employee_id',rows=True)
    assert len(rows) == expected
    assert all(r == {'tenant_id':1,'employee_tenant':1} for r in rows)
    if not expected:
        assert 'record_rejected' in caplog.text
        assert 'Synthetic Worker' not in caplog.text


def test_scheduler_uses_explicit_configured_owner(phase_c, monkeypatch):
    import scheduler
    monkeypatch.setattr(Config, 'LEGACY_INTEGRATION_OWNER_SLUG', 'tenant-b', raising=False)
    calls = []
    monkeypatch.setattr(HikCentralSync, 'sync_data', lambda self, owner_tenant_id, **kwargs: calls.append(owner_tenant_id) or (True,0))
    phase_c['sql']("UPDATE tenant_integrations SET tenant_id=2 WHERE integration_type='hikcentral'")
    scheduler.sync_hikcentral()
    assert calls == [2]
