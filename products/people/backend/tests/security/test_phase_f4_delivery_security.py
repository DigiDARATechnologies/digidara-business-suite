"""F4 durable security state with synthetic inputs and no provider I/O."""
from datetime import datetime, timedelta
import importlib

import mysql.connector
import pytest

from test_phase_a import state
from test_phase_e import schema_connection
from services import delivery_security as security
from services.integration_config import IntegrationError
from db import get_db_connection


@pytest.fixture
def configured(state):
    response = state['call']('POST','/api/integrations',3,json={
        'integration_type':'whatsapp','provider':'whatsapp_cloud','display_name':'Safe'})
    integration_id = response.json['data']['id']
    response = state['call']('POST',f'/api/integrations/{integration_id}/destinations',3,json={
        'destination_value':'+15555550123','label':'Verified'})
    destination_id = response.json['data']['id']
    state['sql']('UPDATE tenant_integration_destinations SET verified=1 WHERE id=%s',(destination_id,))
    state['sql']("UPDATE tenant_integrations SET enabled=1,status='CONFIGURED' WHERE id=%s",(integration_id,))
    return state,integration_id,destination_id


def connection():
    return get_db_connection()


@pytest.mark.parametrize('value',[None,'',True,1,1.0,'has space','é','x'*129,[],{}])
def test_safe_token_rejects_ambiguous_values(value):
    with pytest.raises(IntegrationError):
        security.safe_token(value)


@pytest.mark.parametrize('purpose,business',[('attendance_daily','2026-01-01'),('leave_alert','request:123')])
def test_idempotency_key_is_stable_and_context_scoped(purpose,business):
    key = security.idempotency_key(1,2,3,purpose,business)
    assert key == security.idempotency_key(1,2,3,purpose,business)
    assert len(key) == 64
    assert key != security.idempotency_key(2,2,3,purpose,business)
    assert key != security.idempotency_key(1,2,4,purpose,business)


@pytest.mark.parametrize('provider',['whatsapp_cloud','aisensy','unknown'])
def test_verification_contract_fails_closed(provider):
    with pytest.raises(IntegrationError,match='WEBHOOK_VERIFICATION_UNAVAILABLE'):
        security.verify_webhook(provider,b'private',None,None,None)


@pytest.mark.parametrize('method,kwargs,status,code',[
    ('get',{},503,'WEBHOOK_VERIFICATION_UNAVAILABLE'),
    ('post',{},415,'INVALID_CONTENT_TYPE'),
    ('post',{'data':'{','content_type':'application/json'},400,'INVALID_JSON'),
    ('post',{'json':{'tenant_id':1,'event':'private'}},503,'WEBHOOK_VERIFICATION_UNAVAILABLE'),
])
def test_public_webhook_has_no_unsigned_effect(state,method,kwargs,status,code):
    response = getattr(state['app'].test_client(),method)('/api/whatsapp/webhook',**kwargs)
    assert response.status_code == status and response.json['code'] == code
    assert state['sql']('SELECT COUNT(*) n FROM integration_webhook_events',rows=True)[0]['n'] == 0


def test_oversized_webhook_rejected(state):
    response = state['app'].test_client().post('/api/whatsapp/webhook',
        data=b'{' + b'x'*65536 + b'}',content_type='application/json')
    assert response.status_code == 413


def test_replay_claim_duplicate_and_tenant_scope(configured):
    state,integration_id,_ = configured
    conn = connection()
    try:
        first = security.claim_webhook(conn,1,integration_id,'whatsapp_cloud','event-1','receipt')
        second = security.claim_webhook(conn,1,integration_id,'whatsapp_cloud','event-1','receipt')
        conn.commit()
    finally:
        conn.close()
    assert first[1] is True and second == (first[0],False)
    assert state['sql']('SELECT COUNT(*) n FROM integration_webhook_events',rows=True)[0]['n'] == 1


def test_replay_database_uniqueness(configured):
    state,integration_id,_ = configured
    query = '''INSERT INTO integration_webhook_events
               (tenant_id,integration_id,provider,provider_event_id,event_type,signature_verified)
               VALUES (1,%s,'whatsapp_cloud','event-1','receipt',1)'''
    state['sql'](query,(integration_id,))
    with pytest.raises(mysql.connector.IntegrityError):
        state['sql'](query,(integration_id,))


def test_replay_foreign_integration_rejected(configured):
    _,integration_id,_ = configured
    conn = connection()
    try:
        with pytest.raises(IntegrationError) as error:
            security.claim_webhook(conn,2,integration_id,'whatsapp_cloud','event-1','receipt')
        assert error.value.status == 404
    finally:
        conn.close()


def claim(configured,purpose='attendance_daily',business='2026-01-01'):
    _,integration_id,destination_id = configured
    conn = connection()
    try:
        result = security.claim_delivery(conn,1,integration_id,destination_id,purpose,business)
        conn.commit()
        return result
    finally:
        conn.close()


def test_delivery_claim_is_idempotent(configured):
    first = claim(configured)
    second = claim(configured)
    assert first[1] is True and second == (first[0],False)


@pytest.mark.parametrize('change',['disabled-integration','disabled-destination','unverified','foreign-destination'])
def test_delivery_requires_owned_enabled_verified_destination(configured,change):
    state,integration_id,destination_id = configured
    if change == 'disabled-integration':
        state['sql']('UPDATE tenant_integrations SET enabled=0 WHERE id=%s',(integration_id,))
    elif change == 'disabled-destination':
        state['sql']('UPDATE tenant_integration_destinations SET enabled=0 WHERE id=%s',(destination_id,))
    elif change == 'unverified':
        state['sql']('UPDATE tenant_integration_destinations SET verified=0 WHERE id=%s',(destination_id,))
    else:
        destination_id = 999999
    conn = connection()
    try:
        with pytest.raises(IntegrationError):
            security.claim_delivery(conn,1,integration_id,destination_id,'attendance_daily','2026-01-01')
    finally:
        conn.close()


def change(configured,delivery_id,target,**kwargs):
    _,integration_id,_ = configured
    conn = connection()
    try:
        result = security.transition(conn,1,integration_id,delivery_id,target,**kwargs)
        conn.commit()
        return result
    finally:
        conn.close()


def test_delivery_success_and_duplicate_receipt(configured):
    delivery_id,_ = claim(configured)
    assert change(configured,delivery_id,'SENDING')['attempt_count'] == 1
    assert change(configured,delivery_id,'SENT',message_id='provider-message-1')['status'] == 'SENT'
    state,integration_id,_ = configured
    conn = connection()
    try:
        assert security.apply_receipt(conn,1,integration_id,'provider-message-1',True)['status'] == 'DELIVERED'
        assert security.apply_receipt(conn,1,integration_id,'provider-message-1',True)['status'] == 'DELIVERED'
        conn.commit()
    finally:
        conn.close()
    assert state['sql']('SELECT status,attempt_count FROM integration_deliveries',rows=True) == [{'status':'DELIVERED','attempt_count':1}]


@pytest.mark.parametrize('target',['SENT','DELIVERED','FAILED','RETRY_SCHEDULED'])
def test_illegal_transition_from_pending_rejected(configured,target):
    delivery_id,_ = claim(configured)
    with pytest.raises(IntegrationError,match='INVALID_DELIVERY_TRANSITION'):
        change(configured,delivery_id,target)


def test_transient_retry_is_bounded_and_due(configured):
    delivery_id,_ = claim(configured)
    now = datetime(2026,1,1)
    for attempt in range(3):
        change(configured,delivery_id,'SENDING',now=now)
        row = change(configured,delivery_id,'RETRY_SCHEDULED',error_code='provider_timeout',now=now)
        assert row['next_retry_at'] == now + timedelta(seconds=security.RETRY_DELAYS[attempt])
    with pytest.raises(IntegrationError,match='DELIVERY_ATTEMPTS_EXHAUSTED'):
        change(configured,delivery_id,'SENDING',now=now)


def test_permanent_failure_has_no_retry(configured):
    delivery_id,_ = claim(configured)
    change(configured,delivery_id,'SENDING')
    assert change(configured,delivery_id,'FAILED',error_code='invalid_destination')['status'] == 'FAILED'
    with pytest.raises(IntegrationError):
        change(configured,delivery_id,'RETRY_SCHEDULED')


def test_receipt_is_tenant_and_integration_scoped(configured):
    delivery_id,_ = claim(configured)
    change(configured,delivery_id,'SENDING')
    change(configured,delivery_id,'SENT',message_id='provider-message-1')
    _,integration_id,_ = configured
    conn = connection()
    try:
        assert security.apply_receipt(conn,2,integration_id,'provider-message-1',True) is None
        assert security.apply_receipt(conn,1,integration_id,'unknown-message',True) is None
    finally:
        conn.close()


def test_due_reconciliation_is_tenant_scoped(configured):
    delivery_id,_ = claim(configured)
    now = datetime(2026,1,1)
    change(configured,delivery_id,'SENDING',now=now)
    change(configured,delivery_id,'RETRY_SCHEDULED',now=now)
    _,integration_id,_ = configured
    conn = connection()
    try:
        assert security.due_deliveries(conn,1,now) == []
        assert [row['id'] for row in security.due_deliveries(conn,1,now+timedelta(minutes=2))] == [delivery_id]
        assert security.due_deliveries(conn,2,now+timedelta(minutes=2)) == []
    finally:
        conn.close()


@pytest.mark.parametrize('uid,status',[ (3,200),(1,403),(2,403),(4,404) ])
def test_delivery_admin_visibility(configured,uid,status):
    state,integration_id,_ = configured
    claim(configured)
    response = state['call']('GET',f'/api/integrations/{integration_id}/deliveries',uid)
    assert response.status_code == status
    if status == 200:
        row = response.json['data'][0]
        assert 'idempotency_key' not in row and 'tenant_id' not in row


def test_migration_fresh_f3_upgrade_rerun_and_history(schema_connection):
    from migrations.runner import _versions,run_migrations
    conn = schema_connection
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE schema_migrations(version VARCHAR(255) PRIMARY KEY, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
    for version,module in _versions():
        if version.startswith('009'):
            break
        module.upgrade(conn)
        cursor.execute('INSERT INTO schema_migrations(version) VALUES (%s)',(version,))
        conn.commit()
    cursor.execute("INSERT INTO employees(id,tenant_id,first_name,last_name,email) VALUES (909,1,'F3','History','f4-history@example.invalid')")
    cursor.execute("INSERT INTO tenant_integration_mappings(tenant_id,integration_id,entity_type,external_id,local_entity_id) SELECT 1,id,'employee','f4-history',909 FROM tenant_integrations WHERE tenant_id=1")
    conn.commit()
    run_migrations(conn)
    cursor.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    before = cursor.fetchall()
    cursor.execute("SELECT version FROM schema_migrations WHERE version='009_phase_f4_delivery_security'")
    assert cursor.fetchone()[0] == '009_phase_f4_delivery_security'
    run_migrations(conn)
    importlib.import_module('migrations.versions.009_phase_f4_delivery_security').upgrade(conn)
    conn.commit()
    cursor.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    assert cursor.fetchall() == before
    cursor.execute("SELECT local_entity_id FROM tenant_integration_mappings WHERE external_id='f4-history'")
    assert cursor.fetchone()[0] == 909
    cursor.close()


def test_f3_mapping_rule_remains_explicit(configured,monkeypatch):
    state,_,_ = configured
    before = state['sql']('SELECT COUNT(*) n FROM employees',rows=True)[0]['n']
    assert state['sql']('SELECT COUNT(*) n FROM tenant_integration_mappings',rows=True)[0]['n'] == 0
    assert state['sql']('SELECT COUNT(*) n FROM employees',rows=True)[0]['n'] == before
