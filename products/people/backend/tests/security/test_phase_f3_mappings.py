"""F3 real disposable MySQL, synthetic provider rows, no external I/O."""
import importlib
from datetime import datetime, timedelta

import mysql.connector
import pytest

from test_phase_a import state
from test_phase_f2_integrations import config_state, own_hik, create, destination
from test_phase_e import schema_connection
from services import integration_mappings as mappings
from services.integration_config import IntegrationError
from db import get_db_connection


@pytest.fixture
def mapped(config_state):
    return config_state, own_hik(config_state)


def save(s, iid, external='provider-1', employee=101, tenant=1, **extra):
    conn = get_db_connection()
    try:
        result = mappings.save_mapping(conn, tenant, 3, iid,
                    dict(external_id=external, local_entity_id=employee, **extra))
        conn.commit()
        return result
    finally:
        conn.close()


def resolve(iid, external, tenant=1):
    conn = get_db_connection()
    try:
        return mappings.resolve(conn, tenant, iid, 'employee', external)
    finally:
        conn.close()


@pytest.mark.parametrize('value', [True, False, 1.0, 1.5, None, '', '   ', 'x'*129, 'a b', 'a\tb', 'é', [], {}])
def test_normalization_rejects_invalid(value):
    with pytest.raises(IntegrationError):
        mappings.normalize_external_id(value)


@pytest.mark.parametrize('value,expected', [('00123','00123'),('123','123'),(123,'123'),(' AbC ','AbC'),('abc','abc'),('x'*128,'x'*128)])
def test_normalization_preserves_exact_identity(value, expected):
    assert mappings.normalize_external_id(value) == expected


def test_mapping_create_resolve_disable(mapped):
    s, iid = mapped
    mid = save(s, iid)
    assert resolve(iid, 'provider-1') == 101
    conn = get_db_connection()
    try:
        mappings.save_mapping(conn, 1, 3, iid, {'enabled':False}, mid)
        conn.commit()
    finally:
        conn.close()
    assert resolve(iid, 'provider-1') is None


@pytest.mark.parametrize('employee', [101,102])
def test_mapping_duplicate_rejected(mapped, employee):
    s, iid = mapped
    save(s, iid)
    with pytest.raises(mysql.connector.IntegrityError):
        save(s, iid, employee=employee)
    assert resolve(iid, 'provider-1') == 101


def test_mapping_foreign_employee_rejected(mapped):
    s, iid = mapped
    with pytest.raises(IntegrationError, match='INVALID_EMPLOYEE'):
        save(s, iid, employee=201)
    assert resolve(iid, 'provider-1') is None


def test_mapping_foreign_integration_rejected(mapped):
    s, iid = mapped
    with pytest.raises(IntegrationError) as error:
        save(s, iid, tenant=2, employee=201)
    assert error.value.status == 404
    with pytest.raises(IntegrationError) as error:
        resolve(iid, 'provider-1', tenant=2)
    assert error.value.status == 404


def test_mapping_two_tenants_same_external_id(mapped):
    s, iid = mapped
    other = create(s,4,kind='hikcentral',provider='hikcentral_postgres').json['data']['id']
    save(s, iid, external='00123')
    save(s, other, external='00123', employee=201, tenant=2)
    save(s, iid, external='123', employee=102)
    assert resolve(iid,'00123') == 101
    assert resolve(other,'00123',2) == 201
    assert resolve(iid,123) == 102
    assert resolve(iid,'unmapped') is None


@pytest.mark.parametrize('foreign', ['employee','integration'])
def test_mapping_database_composite_fk(mapped, foreign):
    s, iid = mapped
    with pytest.raises(mysql.connector.IntegrityError):
        s['sql']('''INSERT INTO tenant_integration_mappings
                    (tenant_id,integration_id,entity_type,external_id,local_entity_id)
                    VALUES (%s,%s,'employee','bad',%s)''',
                 (2 if foreign == 'integration' else 1, iid, 201))


def test_api_admin_create_list_update_disable(mapped):
    s, iid = mapped
    path = f'/api/integrations/{iid}/mappings'
    response = s['call']('POST',path,3,json={'external_id':' 00123 ','local_entity_id':101})
    assert response.status_code == 201
    row = response.json['data']
    assert row['external_id'] == '00123' and row['enabled'] is True
    assert set(row) == {'id','integration_id','entity_type','external_id','local_entity_id','enabled'}
    assert s['call']('GET',path,3).json['data'] == [row]
    response = s['call']('PATCH',f"{path}/{row['id']}",3,json={'local_entity_id':102})
    assert response.status_code == 200 and resolve(iid,'00123') == 102
    response = s['call']('PATCH',f"{path}/{row['id']}",3,json={'enabled':False})
    assert response.status_code == 200 and resolve(iid,'00123') is None


@pytest.mark.parametrize('uid', [1,2,4])
def test_api_unauthorized_and_foreign_denied(mapped, uid):
    s, iid = mapped
    mid = save(s,iid)
    path = f'/api/integrations/{iid}/mappings'
    for method, url, body in [('GET',path,None),('POST',path,{'external_id':'new','local_entity_id':201}),
                              ('PATCH',f'{path}/{mid}',{'enabled':False})]:
        assert s['call'](method,url,uid,json=body).status_code == (404 if uid == 4 else 403)
    assert resolve(iid,'provider-1') == 101


@pytest.mark.parametrize('body', [{'tenant_id':2,'external_id':'x','local_entity_id':101},
                                  {'external_id':'x','local_entity_id':201},
                                  {'external_id':'x','local_entity_id':True},
                                  {'external_id':'x','local_entity_id':101.0},
                                  {'external_id':'x','local_entity_id':101,'provider_metadata_json':{'secret':'private'}},
                                  {'external_id':'x','local_entity_id':101,'entity_type':'user'},
                                  {'external_id':'x','local_entity_id':101,'enabled':'true'},None,[]])
def test_api_rejects_invalid_and_tenant_injection(mapped, body):
    s, iid = mapped
    assert s['call']('POST',f'/api/integrations/{iid}/mappings',3,json=body).status_code == 400
    assert s['sql']('SELECT COUNT(*) n FROM tenant_integration_mappings',rows=True)[0]['n'] == 0


def test_api_conflict_and_unknown_mapping(mapped):
    s, iid = mapped
    save(s,iid)
    path = f'/api/integrations/{iid}/mappings'
    assert s['call']('POST',path,3,json={'external_id':'provider-1','local_entity_id':102}).status_code == 409
    assert s['call']('PATCH',f'{path}/999999',3,json={'enabled':False}).status_code == 404


def test_api_mapping_from_other_integration_cannot_be_mutated(mapped):
    s, iid = mapped
    other = create(s,4,kind='hikcentral',provider='hikcentral_postgres').json['data']['id']
    mid = save(s,other,employee=201,tenant=2)
    assert s['call']('PATCH',f'/api/integrations/{iid}/mappings/{mid}',3,json={'local_entity_id':101}).status_code == 404
    assert resolve(other,'provider-1',2) == 201


def provider(monkeypatch, rows):
    from test_phase_c import mock_pg
    return mock_pg(monkeypatch, rows)


def record(external, hour=9, name='PRIVATE_PROVIDER_NAME'):
    return (external,name,'Private','Provider',datetime(2026,1,1,hour),'Entry','PRIVATE_DEPARTMENT')


def sync(s):
    return s['call']('POST','/api/sync/hikcentral',3)


def test_sync_mapped_identity_and_batch_summary(mapped, monkeypatch, caplog):
    s, iid = mapped
    save(s,iid,'provider-1',102)
    calls = provider(monkeypatch,[record('provider-1'),record('unknown'),record(True),record(1.0),
                                  record('provider-1',17),record('provider-1',17),record('bad-date')[:2]+('bad',)])
    response = sync(s)
    assert response.status_code == 200
    assert response.json['summary'] == dict(processed=2,skipped_unmapped=1,skipped_invalid=3,duplicates=1,failed=0)
    assert s['sql']('SELECT tenant_id,employee_id,total_hours FROM attendance',rows=True) == [
        {'tenant_id':1,'employee_id':102,'total_hours':8.0}]
    assert calls == [True]
    assert 'PRIVATE_PROVIDER_NAME' not in caplog.text and 'PRIVATE_DEPARTMENT' not in caplog.text


@pytest.mark.parametrize('external', [101,201,301,'00101','provider-unknown'])
def test_sync_unmapped_no_direct_id_or_name_fallback(mapped, monkeypatch, external):
    s, iid = mapped
    before = s['sql']('SELECT * FROM employees ORDER BY id',rows=True)
    provider(monkeypatch,[record(external,name='Synthetic Worker')])
    response = sync(s)
    assert response.status_code == 200 and response.json['summary']['skipped_unmapped'] == 1
    assert s['sql']('SELECT * FROM attendance',rows=True) == []
    assert s['sql']('SELECT * FROM employees ORDER BY id',rows=True) == before
    assert s['sql']('SELECT * FROM tenant_integration_mappings',rows=True) == []


def test_sync_disabled_mapping_skips(mapped, monkeypatch):
    s,iid = mapped
    save(s,iid,enabled=False)
    provider(monkeypatch,[record('provider-1')])
    assert sync(s).json['summary']['skipped_unmapped'] == 1
    assert s['sql']('SELECT * FROM attendance',rows=True) == []


def test_sync_leading_zeros_and_replay_dedupe(mapped, monkeypatch):
    s,iid = mapped
    save(s,iid,'00123',101)
    save(s,iid,'123',102)
    provider(monkeypatch,[record('00123'),record(123),record('00123',17),record(123,17)])
    assert sync(s).json['summary']['processed'] == 4
    before = s['sql']('SELECT * FROM attendance ORDER BY id',rows=True)
    assert {r['employee_id'] for r in before} == {101,102}
    assert sync(s).json['summary']['duplicates'] == 4
    assert s['sql']('SELECT * FROM attendance ORDER BY id',rows=True) == before


@pytest.mark.parametrize('change', ['disabled','missing','unbound','bad-config','inactive'])
def test_sync_configuration_fails_before_provider(mapped, monkeypatch, change):
    s,iid = mapped
    provider_calls = provider(monkeypatch,[])
    if change == 'missing':
        s['sql']('DELETE FROM tenant_integrations WHERE id=%s',(iid,))
    elif change == 'inactive':
        s['sql']("UPDATE tenants SET status='SUSPENDED' WHERE id=1")
    else:
        assignments = {'disabled':'enabled=0','unbound':'secret_ref=NULL','bad-config':"config_json=JSON_OBJECT('password','PRIVATE_SECRET')"}
        s['sql'](f'UPDATE tenant_integrations SET {assignments[change]} WHERE id=%s',(iid,))
    conn = get_db_connection()
    try:
        from services.integration_execution import execute_integration
        with pytest.raises(IntegrationError):
            execute_integration(conn,1,iid,'sync_attendance')
    finally:
        conn.close()
    assert provider_calls == []


def test_execution_foreign_integration_and_source_owner(mapped, monkeypatch):
    s,iid = mapped
    other = create(s,4,kind='hikcentral',provider='hikcentral_postgres').json['data']['id']
    save(s,other,'provider-1',201,2)
    calls = provider(monkeypatch,[record('provider-1')])
    from services.integration_execution import execute_integration
    conn = get_db_connection()
    try:
        with pytest.raises(IntegrationError) as error:
            execute_integration(conn,2,iid,'sync_attendance')
        assert error.value.status == 404
        with pytest.raises(IntegrationError):
            execute_integration(conn,2,other,'sync_attendance')
    finally:
        conn.close()
    assert calls == []
    assert sync(s).json['summary']['skipped_unmapped'] == 1
    assert s['sql']('SELECT * FROM attendance',rows=True) == []


def test_execution_failure_rolls_back_batch_and_hides_payload(mapped, monkeypatch, caplog):
    s,iid = mapped
    save(s,iid)
    provider(monkeypatch,[record('provider-1'),record('provider-1',17)])
    import services.sync_service as service
    original = service.resolve
    calls = []
    def failing(*args):
        calls.append(1)
        if len(calls) > 1:
            raise RuntimeError('PRIVATE_PROVIDER_SECRET')
        return original(*args)
    monkeypatch.setattr(service,'resolve',failing)
    response = sync(s)
    assert response.status_code == 503
    assert s['sql']('SELECT * FROM attendance',rows=True) == []
    assert 'PRIVATE_PROVIDER_SECRET' not in response.get_data(as_text=True)+caplog.text


def test_scheduled_claim_uses_mapping_and_does_not_repeat_provider(mapped, monkeypatch):
    s,iid = mapped
    import scheduler
    from services.job_runner import execute
    save(s,iid)
    calls = provider(monkeypatch,[record('provider-1')])
    due = datetime(2026,1,1)
    for _ in range(2):
        assert execute('hikcentral_sync',1,due,scheduler.hikcentral_job) == 'succeeded'
    assert execute('hikcentral_sync',2,due,scheduler.hikcentral_job) == 'skipped'
    assert calls == [True]
    assert s['sql']('SELECT tenant_id,status,attempt FROM scheduled_job_runs ORDER BY tenant_id',rows=True) == [
        {'tenant_id':1,'status':'succeeded','attempt':1},{'tenant_id':2,'status':'skipped','attempt':1}]
    assert s['sql']('SELECT tenant_id,employee_id FROM attendance',rows=True) == [{'tenant_id':1,'employee_id':101}]


@pytest.mark.parametrize('verified,enabled', [(False,True),(True,False),(True,True)])
def test_whatsapp_execution_remains_blocked_with_no_fallback(mapped, monkeypatch, verified, enabled):
    s,iid = mapped
    a = create(s).json['data']['id']
    b = create(s,4).json['data']['id']
    d = destination(s,b,4).json['data']['id']
    s['sql']('UPDATE tenant_integration_destinations SET verified=%s,enabled=%s WHERE id=%s',(verified,enabled,d))
    s['sql']("UPDATE tenant_integrations SET enabled=1,status='CONFIGURED' WHERE integration_type='whatsapp'")
    from services.integration_execution import execute_integration
    from services.integration_config import active_destinations
    conn = get_db_connection()
    try:
        assert active_destinations(conn,1,a) == []
        with pytest.raises(IntegrationError,match='OUTBOUND_DISABLED'):
            execute_integration(conn,1,a,'send')
        with pytest.raises(IntegrationError) as error:
            execute_integration(conn,1,b,'send')
        assert error.value.status == 404
    finally:
        conn.close()
    # Autouse fixture forbids requests/SMTP/PG; no send is reached.


@pytest.mark.parametrize('upgrade', [False,True])
def test_migration_fresh_f2_upgrade_nonroot_history_and_rerun(schema_connection, upgrade):
    from migrations.runner import _versions, run_migrations
    conn = schema_connection
    cur = conn.cursor()
    if upgrade:
        cur.execute('CREATE TABLE schema_migrations(version VARCHAR(255) PRIMARY KEY, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
        for version,module in _versions():
            if version.startswith('008'):
                break
            module.upgrade(conn)
            cur.execute('INSERT INTO schema_migrations(version) VALUES (%s)',(version,))
            conn.commit()
        cur.execute("INSERT INTO employees(id,tenant_id,first_name,last_name,email) VALUES (901,1,'F2','History','f3-history@example.invalid')")
        cur.execute("INSERT INTO attendance(tenant_id,employee_id,date,status,remarks) VALUES (1,901,'2026-01-01','Present','F2 history')")
        conn.commit()
        cur.execute('SELECT * FROM attendance')
        history = cur.fetchall()
    run_migrations(conn)
    cur.execute('SELECT CURRENT_USER()')
    assert cur.fetchone()[0].startswith('phase_e_owner@')
    cur.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    before = cur.fetchall()
    assert '008_phase_f3_mappings' in {row[0] for row in before}
    run_migrations(conn)
    importlib.import_module('migrations.versions.008_phase_f3_mappings').upgrade(conn)
    conn.commit()
    cur.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    assert cur.fetchall() == before
    cur.execute('SELECT COUNT(*) FROM tenant_integration_mappings')
    assert cur.fetchone()[0] == 0
    if upgrade:
        cur.execute('SELECT * FROM attendance')
        assert cur.fetchall() == history
    import app
    assert app.app.test_client().get('/api/health').status_code == 200
    cur.close()
