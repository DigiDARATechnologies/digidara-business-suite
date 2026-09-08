"""F2 configuration only; disposable MySQL and forbidden external I/O."""
import importlib
import json

import mysql.connector
import pytest

from test_phase_e import schema_connection
from test_phase_a import state


@pytest.fixture
def config_state(state):
    from db import get_db_connection
    from services.integration_config import bootstrap_legacy_hikcentral
    conn = get_db_connection()
    try:
        bootstrap_legacy_hikcentral(conn,'digidara')
        conn.commit()
    finally:
        conn.close()
    return state


def create(s, uid=3, kind='whatsapp', provider='whatsapp_cloud', **extra):
    return s['call']('POST','/api/integrations',uid,json={
        'integration_type':kind,'provider':provider,'display_name':'Tenant Integration',**extra})


def destination(s, parent_id, uid=3, **extra):
    return s['call']('POST',f'/api/integrations/{parent_id}/destinations',uid,
                     json={'destination_value':'+15555550123','label':'HR',**extra})


def own_hik(s):
    return s['sql']("SELECT id FROM tenant_integrations WHERE tenant_id=1 AND integration_type='hikcentral'",rows=True)[0]['id']


def test_tenant_lists_only_own_configuration(config_state):
    s = config_state
    a = create(s).json['data']['id']
    b = create(s,4).json['data']['id']
    assert {r['id'] for r in s['call']('GET','/api/integrations',3).json['data']} == {a,own_hik(s)}
    assert [r['id'] for r in s['call']('GET','/api/integrations?tenant_id=1',4).json['data']] == [b]


@pytest.mark.parametrize('method', ['GET','PATCH'])
def test_foreign_integration_not_found(config_state, method):
    s = config_state
    identifier = create(s,4).json['data']['id']
    response = s['call'](method,f'/api/integrations/{identifier}',3,json={'enabled':False})
    assert response.status_code == 404


@pytest.mark.parametrize('extra', [{'tenant_id':2}, {'secret_ref':'legacy_hikcentral_env'},
                                  {'password':'PRIVATE_F2_SECRET'}, {'token':'PRIVATE_F2_SECRET'},
                                  {'status':'READY'}, {'created_by':4}])
def test_create_rejects_control_and_secret_fields(config_state,extra):
    response = create(config_state,**extra)
    assert response.status_code == 400
    assert 'PRIVATE_F2_SECRET' not in response.get_data(as_text=True)


@pytest.mark.parametrize('config', [{'api_key':'PRIVATE_F2_SECRET'},
                                   {'templates':{'attendance_daily':{'provider_template_id':'daily','token':'PRIVATE_F2_SECRET'}}},
                                   {'templates':{'unknown':'PRIVATE_F2_SECRET'}},
                                   {'company_name':{'secret':'PRIVATE_F2_SECRET'}}])
def test_config_allowlist_rejects_nested_secrets(config_state,config):
    assert create(config_state,config=config).status_code == 400
    assert config_state['sql']("SELECT COUNT(*) n FROM tenant_integrations WHERE integration_type='whatsapp'",rows=True)[0]['n'] == 0


def test_client_tenant_and_secret_update_rejected(config_state):
    s = config_state
    identifier = create(s).json['data']['id']
    for payload in ({'tenant_id':2}, {'secret_ref':'legacy_hikcentral_env'}, {'integration_type':'hikcentral'}):
        assert s['call']('PATCH',f'/api/integrations/{identifier}',3,json=payload).status_code == 400
    assert s['sql']('SELECT tenant_id FROM tenant_integrations WHERE id=%s',(identifier,),True)[0]['tenant_id'] == 1


@pytest.mark.parametrize('uid',[1,2])
@pytest.mark.parametrize('method',['GET','POST'])
def test_rbac_denies_employee_and_hr(config_state,uid,method):
    assert config_state['call'](method,'/api/integrations',uid,json={}).status_code == 403


def test_admin_can_update_disable_and_audit(config_state):
    s = config_state
    identifier = own_hik(s)
    response = s['call']('PATCH',f'/api/integrations/{identifier}',3,json={'enabled':False})
    assert response.status_code == 200
    assert response.json['data']['status'] == 'DISABLED'
    assert response.json['data']['execution_enabled'] is False
    events = s['sql']('SELECT tenant_id,actor_id,action,old_values,new_values,metadata FROM audit_events',rows=True)
    assert events == [{'tenant_id':1,'actor_id':3,'action':'integration.updated','old_values':None,'new_values':None,'metadata':None}]


def test_audit_failure_does_not_replace_committed_update(config_state,monkeypatch):
    from routes import integrations
    s = config_state
    monkeypatch.setattr(integrations,'write_audit',lambda *a: (_ for _ in ()).throw(RuntimeError('PRIVATE_F2_SECRET')))
    identifier = own_hik(s)
    assert s['call']('PATCH',f'/api/integrations/{identifier}',3,json={'enabled':False}).status_code == 200
    assert s['sql']('SELECT enabled FROM tenant_integrations WHERE id=%s',(identifier,),True)[0]['enabled'] == 0


def test_environment_compatibility_never_echoes_secret(config_state,monkeypatch,caplog,capsys):
    from config import Config
    from db import get_db_connection
    from services.integration_config import resolve_legacy_pg_config
    marker = 'PRIVATE_F2_SECRET'
    monkeypatch.setattr(Config,'PG_PASSWORD',marker)
    conn = get_db_connection()
    try:
        tenant, settings = resolve_legacy_pg_config(conn,1)
        assert tenant == 1 and settings['password'] == marker
    finally:
        conn.close()
    s = config_state
    response = s['call']('GET','/api/integrations',3)
    assert response.status_code == 200
    assert marker not in response.get_data(as_text=True)
    assert 'secret_ref' not in response.get_data(as_text=True)
    assert marker not in str(s['sql']('SELECT * FROM tenant_integrations',rows=True))
    create(s,config={'password':marker})
    assert marker not in str(s['sql']('SELECT * FROM audit_events',rows=True))
    assert marker not in caplog.text + capsys.readouterr().out


def test_legacy_source_cannot_be_claimed_by_second_tenant(config_state):
    s = config_state
    response = create(s,4,'hikcentral','hikcentral_postgres')
    assert response.status_code == 201
    identifier = response.json['data']['id']
    assert s['call']('PATCH',f'/api/integrations/{identifier}',4,json={'enabled':True}).status_code == 409
    with pytest.raises(mysql.connector.IntegrityError):
        s['sql']("UPDATE tenant_integrations SET secret_ref='legacy_hikcentral_env' WHERE id=%s",(identifier,))


@pytest.mark.parametrize('missing',[False,True])
def test_hikcentral_disabled_or_missing_blocks_every_entry(config_state,monkeypatch,missing):
    from services.sync_service import HikCentralSync
    import scheduler
    s = config_state
    monkeypatch.setattr(HikCentralSync,'get_pg_connection',lambda *a: pytest.fail('provider entered'))
    if missing:
        s['sql']('DELETE FROM tenant_integrations')
    else:
        s['sql']("UPDATE tenant_integrations SET enabled=0,status='DISABLED'")
    assert s['call']('POST','/api/sync/hikcentral',3).status_code == 403
    assert HikCentralSync().sync_data(owner_tenant_id=1)[0] is False
    assert scheduler.sync_hikcentral() == []


def test_bootstrap_does_not_reenable_transfer_or_override(config_state,monkeypatch):
    from config import Config
    from db import get_db_connection
    from services.integration_config import bootstrap_legacy_hikcentral, legacy_hikcentral_owner
    s = config_state
    monkeypatch.setattr(Config,'LEGACY_INTEGRATION_OWNER_SLUG','tenant-b')
    conn = get_db_connection()
    try:
        bootstrap_legacy_hikcentral(conn,'tenant-b')
        conn.commit()
        assert legacy_hikcentral_owner(conn)['id'] == 1
        conn.commit()
    finally:
        conn.close()
    s['sql']("UPDATE tenant_integrations SET enabled=0,status='DISABLED'")
    conn = get_db_connection()
    try:
        bootstrap_legacy_hikcentral(conn,'digidara')
        conn.commit()
        assert legacy_hikcentral_owner(conn) is None
    finally:
        conn.close()


def test_whatsapp_config_and_owned_destination_without_delivery(config_state):
    from services.whatsapp_service import WhatsAppService, OUTBOUND_DISABLED
    s = config_state
    metadata = {'company_name':'Tenant One','templates':{'attendance_daily':{
        'provider_template_id':'one_daily','language':'en','enabled':True}}}
    created = create(s,config=metadata)
    assert created.status_code == 201
    identifier = created.json['data']['id']
    assert s['call']('PATCH',f'/api/integrations/{identifier}',3,json={'enabled':True}).status_code == 409
    added = destination(s,identifier)
    assert added.status_code == 201 and added.json['data']['verified'] is False
    enabled = s['call']('PATCH',f'/api/integrations/{identifier}',3,json={'enabled':True})
    assert enabled.status_code == 200 and enabled.json['data']['status'] == 'CONFIGURED'
    assert enabled.json['data']['execution_enabled'] is False
    assert WhatsAppService.send_template('+15555550123','one_daily',[]) == (False,OUTBOUND_DISABLED)
    assert s['call']('POST','/api/whatsapp/attendance-report/send',3).status_code == 400


def test_destination_list_and_foreign_access(config_state):
    s = config_state
    a = create(s).json['data']['id']
    b = create(s,4).json['data']['id']
    foreign = destination(s,b,4).json['data']['id']
    assert s['call']('GET',f'/api/integrations/{b}/destinations',3).status_code == 404
    assert destination(s,b).status_code == 404
    assert s['call']('PATCH',f'/api/integrations/{a}/destinations/{foreign}',3,json={'enabled':False}).status_code == 404
    assert s['call']('PATCH',f'/api/integrations/{b}/destinations/{foreign}',3,json={'enabled':False}).status_code == 404


@pytest.mark.parametrize('extra',[{'tenant_id':2},{'integration_id':999},{'verified':True},{'metadata_json':{'secret':'PRIVATE_F2_SECRET'}}])
def test_destination_rejects_ownership_verification_injection(config_state,extra):
    identifier = create(config_state).json['data']['id']
    assert destination(config_state,identifier,**extra).status_code == 400


def test_destination_composite_fk_and_duplicates(config_state):
    s = config_state
    a = create(s).json['data']['id']
    b = create(s,4).json['data']['id']
    assert destination(s,a).status_code == 201
    assert destination(s,a).status_code == 409
    # Same number may be separately recorded by another tenant, but neither is verified.
    assert destination(s,b,4).status_code == 201
    with pytest.raises(mysql.connector.IntegrityError):
        s['sql']("INSERT INTO tenant_integration_destinations(tenant_id,integration_id,destination_type,destination_value,label) VALUES (2,%s,'whatsapp_phone','+15555550124','Cross')",(a,))


def test_destination_resolution_no_global_fallback_and_disable(config_state,monkeypatch):
    from config import Config
    from db import get_db_connection
    from services.integration_config import active_destinations
    s = config_state
    identifier = create(s).json['data']['id']
    monkeypatch.setattr(Config,'WHATSAPP_ATTENDANCE_NOTIFY_TO','+15555550999')
    def resolve():
        conn = get_db_connection()
        try:
            return active_destinations(conn,1,identifier)
        finally:
            conn.close()
    assert resolve() == []
    did = destination(s,identifier).json['data']['id']
    s['call']('PATCH',f'/api/integrations/{identifier}',3,json={'enabled':True})
    assert resolve() == []  # Config APIs cannot assert verification.
    s['sql']('UPDATE tenant_integration_destinations SET verified=1 WHERE id=%s',(did,))
    assert len(resolve()) == 1  # Future trusted verification, simulated only in disposable DB.
    s['call']('PATCH',f'/api/integrations/{identifier}/destinations/{did}',3,json={'enabled':False})
    assert resolve() == []
    s['call']('PATCH',f'/api/integrations/{identifier}/destinations/{did}',3,json={'enabled':True})
    s['call']('PATCH',f'/api/integrations/{identifier}',3,json={'enabled':False})
    assert resolve() == []


def test_destination_change_resets_verification(config_state):
    s = config_state
    identifier = create(s).json['data']['id']
    did = destination(s,identifier).json['data']['id']
    s['sql']('UPDATE tenant_integration_destinations SET verified=1 WHERE id=%s',(did,))
    response = s['call']('PATCH',f'/api/integrations/{identifier}/destinations/{did}',3,json={'destination_value':'+15555550124'})
    assert response.status_code == 200 and response.json['data']['verified'] is False


def test_tenant_templates_identity_do_not_use_global_defaults(config_state,monkeypatch):
    from config import Config
    s = config_state
    monkeypatch.setattr(Config,'COMPANY_NAME','GLOBAL_MARKER')
    monkeypatch.setattr(Config,'WHATSAPP_ATTENDANCE_TEMPLATE','GLOBAL_MARKER')
    create(s,config={'company_name':'Tenant One','templates':{'attendance_daily':{
        'provider_template_id':'one_daily','enabled':True}}})
    a = s['call']('GET','/api/whatsapp/attendance-report/preview',3)
    b = s['call']('GET','/api/whatsapp/attendance-report/preview',4)
    assert a.status_code == b.status_code == 200
    assert a.json['template_name'] == 'one_daily' and a.json['data']['company_name'] == 'Tenant One'
    assert b.json['template_name'] is None and b.json['data']['company_name'] == 'B'
    assert 'GLOBAL_MARKER' not in a.get_data(as_text=True)+b.get_data(as_text=True)


@pytest.mark.parametrize('kind,provider',[('whatsapp','aisensy'),('email','smtp')])
def test_additional_metadata_providers_do_not_activate_execution(config_state,kind,provider):
    response = create(config_state,kind=kind,provider=provider)
    assert response.status_code == 201
    assert response.json['data']['execution_enabled'] is False


def test_database_exception_is_not_echoed_or_logged(config_state,monkeypatch,caplog,capsys):
    from routes import integrations
    def unavailable():
        raise RuntimeError('PRIVATE_F2_SECRET')
    monkeypatch.setattr(integrations,'get_db_connection',unavailable)
    response = config_state['call']('GET','/api/integrations',3)
    assert response.status_code == 503
    assert 'PRIVATE_F2_SECRET' not in response.get_data(as_text=True)+caplog.text+capsys.readouterr().out


def test_smtp_exception_does_not_log_credentials(monkeypatch,caplog,capsys):
    from services.mail_service import MailService
    import smtplib
    for name,value in {'MAIL_SERVER':'smtp.example.invalid','MAIL_PORT':'587',
                       'MAIL_USERNAME':'sender@example.invalid','MAIL_PASSWORD':'PRIVATE_F2_SECRET',
                       'MAIL_DEFAULT_SENDER':'sender@example.invalid'}.items():
        monkeypatch.setenv(name,value)
    def unavailable(*args):
        raise RuntimeError('PRIVATE_F2_SECRET')
    monkeypatch.setattr(smtplib,'SMTP',unavailable)
    assert MailService.send_email('recipient@example.invalid','Subject','Body') is False
    assert 'PRIVATE_F2_SECRET' not in caplog.text+capsys.readouterr().out


def test_contact_smtp_exception_does_not_log_credentials(monkeypatch,caplog,capsys):
    from app import app, mail
    def unavailable(*args):
        raise RuntimeError('PRIVATE_F2_SECRET')
    monkeypatch.setattr(mail,'send',unavailable)
    response = app.test_client().post('/api/contact',json={'email':'test@example.invalid','phone':'15555550123'})
    assert response.status_code == 200
    assert 'PRIVATE_F2_SECRET' not in response.get_data(as_text=True)+caplog.text+capsys.readouterr().out


@pytest.mark.parametrize('body',[None,[],{'enabled':'true'},{'config':{'templates':[]}}])
def test_malformed_update_fails_safely(config_state,body):
    identifier = own_hik(config_state)
    assert config_state['call']('PATCH',f'/api/integrations/{identifier}',3,json=body).status_code == 400


def test_migration_fresh_nonroot_and_rerun(schema_connection):
    from migrations.runner import run_migrations, _versions
    conn = schema_connection
    run_migrations(conn)
    cur = conn.cursor()
    cur.execute('SELECT CURRENT_USER()')
    assert cur.fetchone()[0].startswith('phase_e_owner@')
    cur.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    before = cur.fetchall()
    assert '007_phase_f2_integrations' in {row[0] for row in before}
    assert len(before) == len(_versions())
    run_migrations(conn)
    importlib.import_module('migrations.versions.007_phase_f2_integrations').upgrade(conn)
    cur.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    assert cur.fetchall() == before
    cur.execute('SELECT tenant_id,secret_ref,enabled FROM tenant_integrations')
    assert cur.fetchall() == [(1,'legacy_hikcentral_env',1)]
    import app
    assert app.app.test_client().get('/api/health').status_code == 200
    cur.close()


def test_migration_from_f1_preserves_data(schema_connection):
    from migrations.runner import run_migrations, _versions
    conn = schema_connection
    cur = conn.cursor()
    cur.execute('CREATE TABLE schema_migrations(version VARCHAR(255) PRIMARY KEY, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
    for version,module in _versions():
        if version.startswith('007'):
            break
        module.upgrade(conn)
        cur.execute('INSERT INTO schema_migrations(version) VALUES (%s)',(version,))
        conn.commit()
    cur.execute("INSERT INTO employees(tenant_id,first_name,last_name,email) VALUES (1,'F1','Marker','f1-marker@example.invalid')")
    employee = cur.lastrowid
    cur.execute("INSERT INTO scheduled_job_runs(job_key,tenant_id,scheduled_for,status,attempt) VALUES ('resignation_daily',1,'2026-01-01','succeeded',1)")
    conn.commit()
    run_migrations(conn)
    cur.execute('SELECT first_name FROM employees WHERE id=%s',(employee,))
    assert cur.fetchone()[0] == 'F1'
    cur.execute('SELECT status,attempt FROM scheduled_job_runs')
    assert cur.fetchone() == ('succeeded',1)
    import app
    assert app.app.test_client().get('/api/health').status_code == 200
    cur.close()


def test_migration_no_guessed_owner_or_whatsapp(schema_connection,monkeypatch):
    from config import Config
    from migrations.runner import run_migrations
    monkeypatch.setattr(Config,'LEGACY_INTEGRATION_OWNER_SLUG','not-present')
    run_migrations(schema_connection)
    cur = schema_connection.cursor()
    cur.execute('SELECT COUNT(*) FROM tenant_integrations')
    assert cur.fetchone()[0] == 0
    cur.execute('SELECT COUNT(*) FROM tenant_integration_destinations')
    assert cur.fetchone()[0] == 0
    cur.close()
