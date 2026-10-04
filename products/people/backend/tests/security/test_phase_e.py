"""Phase E regressions: disposable MySQL and mocked delivery only."""
import importlib
import os
import uuid

import mysql.connector
import pytest

_CONNECT = mysql.connector.connect


@pytest.fixture
def schema_connection():
    port = os.environ.get('PHASE_A_MYSQL_TEST_PORT')
    if not port:
        pytest.skip('Requires disposable MySQL')
    schema = 'people_phase_e_' + uuid.uuid4().hex
    admin = _CONNECT(host='127.0.0.1', port=int(port),
                     user=os.environ.get('PHASE_A_MYSQL_TEST_USER', 'root'),
                     password=os.environ.get('PHASE_A_MYSQL_TEST_PASSWORD', 'phase-a-disposable-only'))
    cursor = admin.cursor()
    cursor.execute(f'CREATE DATABASE {schema}')
    cursor.execute("CREATE USER IF NOT EXISTS 'phase_e_owner'@'%' IDENTIFIED BY 'phase-e-synthetic-only'")
    cursor.execute(f"GRANT ALL ON {schema}.* TO 'phase_e_owner'@'%'")
    conn = _CONNECT(host='127.0.0.1', port=int(port), user='phase_e_owner', password='phase-e-synthetic-only', database=schema)
    try:
        yield conn
    finally:
        conn.close()
        cursor.execute(f'DROP DATABASE {schema}')
        cursor.close()
        admin.close()


def test_schema_fresh_and_rerun(schema_connection):
    from migrations.runner import run_migrations, _versions
    conn = schema_connection
    run_migrations(conn)
    cursor = conn.cursor()
    cursor.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    before = cursor.fetchall()
    assert [r[0] for r in before] == [v for v, _ in _versions()]
    assert '005_phase_e_schema_identity' in [version for version, _ in before]
    run_migrations(conn)
    cursor.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    assert cursor.fetchall() == before
    for table, column in [('users','employee_id'), ('company_profile','support_email'), ('payroll','allowance_reason'), ('employee_checkins','work_mode')]:
        cursor.execute('SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s', (table, column))
        assert cursor.fetchone()
    cursor.execute("SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=DATABASE()")
    assert cursor.fetchone()[0] == 3
    cursor.close()


def test_schema_pre_e_upgrade_preserves_data(schema_connection):
    from migrations.runner import run_migrations, _versions
    conn = schema_connection
    versions = _versions()
    for name, module in versions:
        if name.startswith('005'):
            break
        module.upgrade(conn)
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE schema_migrations (version VARCHAR(255) PRIMARY KEY, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
    for name, _ in versions:
        if name[:3] in ('001','002','003','004'):
            cursor.execute('INSERT INTO schema_migrations(version) VALUES (%s)', (name,))
    cursor.execute("INSERT INTO employees (tenant_id,first_name,last_name,email) SELECT id,'Upgrade','Marker','upgrade@example.invalid' FROM tenants LIMIT 1")
    employee = cursor.lastrowid
    cursor.execute("INSERT INTO users (employee_id,username,email,password_hash) VALUES (%s,'upgrade','upgrade@example.invalid','existing-hash')", (employee,))
    user = cursor.lastrowid
    cursor.execute("INSERT INTO tenant_memberships (tenant_id,user_id,employee_id,role) SELECT tenant_id,%s,id,'EMPLOYEE' FROM employees WHERE id=%s", (user,employee))
    cursor.execute('ALTER TABLE company_profile DROP COLUMN support_email')
    cursor.execute('ALTER TABLE payroll DROP COLUMN allowance_reason')
    cursor.execute('ALTER TABLE employee_checkins DROP COLUMN work_mode')
    conn.commit()
    run_migrations(conn)
    cursor.execute('SELECT first_name,email FROM employees WHERE id=%s', (employee,))
    assert cursor.fetchone() == ('Upgrade','upgrade@example.invalid')
    cursor.execute('SELECT password_hash FROM users WHERE id=%s', (user,))
    assert cursor.fetchone()[0] == 'existing-hash'
    cursor.execute('SELECT COUNT(*) FROM schema_migrations')
    assert cursor.fetchone()[0] == len(_versions())
    run_migrations(conn)
    cursor.close()


def test_schema_routes_have_no_runtime_ddl():
    from pathlib import Path
    import re
    root = Path(__file__).resolve().parents[2]
    for path in list((root/'routes').glob('*.py')) + list((root/'services').glob('*.py')):
        assert not re.search(r'(?i)\b(?:CREATE TABLE|ALTER TABLE|CREATE INDEX|ADD COLUMN)\b', path.read_text(encoding='utf-8')), path.name


from test_phase_a import state, PASSWORD


@pytest.mark.parametrize('value,expected', [('1234567',False), ('12345678',True), ('x'*72,True), ('x'*73,False), ('é'*36,True), ('é'*37,False), (None,False), (12345678,False)])
def test_identity_password_policy(value, expected):
    from services.password_policy import valid_password
    assert valid_password(value) is expected


@pytest.mark.parametrize('password', ['short', 'é'*37])
@pytest.mark.parametrize('path,method,uid,extra,key', [
    ('/api/settings/password','PUT',3,{'username':'user3'},'password'),
    ('/api/credentials/1','PUT',3,{},'password'),
    ('/api/change-password','POST',1,{'current_password':PASSWORD},'new_password'),
    ('/api/employees/update-password','POST',1,{'current_password':PASSWORD},'new_password'),
    ('/api/assign-credentials','POST',3,{'name':'New User','email':'new@example.invalid','username':'new'},'password'),
    ('/api/activate-account','POST',None,{'token':'invalid'},'password'),
    ('/api/reset-password-now','POST',None,{'email':'user1@example.invalid','challenge_id':'x'*64,'token':'123456'},'password'),
])
def test_identity_all_password_writers_reject(state, password, path, method, uid, extra, key):
    before = state['sql']('SELECT id,password_hash FROM users ORDER BY id', rows=True)
    r = state['call'](method,path,uid,json={**extra,key:password})
    assert r.status_code == 400, (path,r.status_code,r.json)
    assert state['sql']('SELECT id,password_hash FROM users ORDER BY id',rows=True) == before


def test_identity_legacy_cannot_authenticate_or_authorize(state):
    from services.password_policy import hash_password
    state['sql']("UPDATE employee_credentials SET password=%s, role='Admin', account_status='Suspended' WHERE employee_id=101", (hash_password('Legacy-Password!'),))
    assert state['call']('POST','/api/login',None,json={'email':'user1','password':'Legacy-Password!'}).status_code == 401
    r = state['call']('POST','/api/login',None,json={'email':'user1','password':PASSWORD})
    assert r.status_code == 200 and r.json['role'] == 'Employee'
    assert state['call']('GET','/api/employees/101',1).json['data']['role'] == 'Employee'
    state['sql']("UPDATE employees SET designation='Software Engineer' WHERE id=101")
    assert state['call']('GET','/api/employees/101',1).json['data']['role'] == 'Software Engineer'


def test_identity_settings_password_sync_and_revocation(state):
    token = state['token'](3)
    r = state['call']('PUT','/api/settings/password',3,json={'username':'user3','password':'Changed-Password!'})
    assert r.status_code == 200
    row = state['sql']('SELECT u.password_hash,ec.password FROM users u JOIN employee_credentials ec ON ec.employee_id=u.employee_id WHERE u.id=3',rows=True)[0]
    assert row['password_hash'] == row['password']
    assert state['app'].test_client().get('/api/session',headers={'Authorization':'Bearer '+token}).status_code == 401
    assert state['sql']('SELECT COUNT(*) n FROM refresh_tokens WHERE user_id=3 AND revoked_at IS NULL',rows=True)[0]['n'] == 0


def test_identity_email_and_legacy_sync(state):
    assert state['call']('PUT','/api/credentials/1',3,json={'email':'updated@example.invalid','username':'updated'}).status_code == 200
    row = state['sql']('SELECT u.email,e.email AS contact,u.username,ec.username AS legacy FROM users u JOIN employees e ON e.id=u.employee_id JOIN employee_credentials ec ON ec.employee_id=e.id WHERE u.id=1',rows=True)[0]
    assert row['email'] == row['contact'] == 'updated@example.invalid'
    assert row['username'] == row['legacy'] == 'updated'
    assert state['call']('PUT','/api/employees/101',3,json={'email':'profile@example.invalid','username':'profile'}).status_code == 200
    row = state['sql']('SELECT u.email,e.email AS contact,u.username,ec.username AS legacy FROM users u JOIN employees e ON e.id=u.employee_id JOIN employee_credentials ec ON ec.employee_id=e.id WHERE u.id=1',rows=True)[0]
    assert row['email'] == row['contact'] == 'profile@example.invalid'
    assert row['username'] == row['legacy'] == 'profile'


class FaultCursor:
    def __init__(self, cursor, fail):
        self.cursor, self.fail = cursor, fail
    def __getattr__(self, name): return getattr(self.cursor, name)
    def execute(self, query, params=()):
        if self.fail(query): raise RuntimeError('synthetic database failure')
        return self.cursor.execute(query, params)


class FaultConnection:
    def __init__(self, conn, fail): self.conn, self.fail = conn, fail
    def __getattr__(self, name): return getattr(self.conn, name)
    def cursor(self, *args, **kwargs): return FaultCursor(self.conn.cursor(*args, **kwargs), self.fail)


NEW_EMPLOYEE = {'firstName':'New','lastName':'Employee','email':'new@example.invalid'}


def graph_counts(state):
    return [state['sql'](f'SELECT COUNT(*) n FROM {table}',rows=True)[0]['n'] for table in
            ('employees','users','tenant_memberships','employee_credentials','account_activation_tokens')]


@pytest.mark.parametrize('table', ['users','tenant_memberships','employee_credentials','account_activation_tokens'])
def test_provisioning_required_failure_rolls_back(state, monkeypatch, table):
    from routes import employees
    original = employees.get_db_connection
    monkeypatch.setattr(employees,'get_db_connection',lambda: FaultConnection(original(),lambda q: ('INSERT INTO '+table+' ') in ' '.join(q.split())))
    before = graph_counts(state)
    r = state['call']('POST','/api/employees',3,json=NEW_EMPLOYEE)
    assert r.status_code == 500
    assert graph_counts(state) == before


def test_provisioning_existing_user_has_no_employee_orphan(state):
    state['sql']("INSERT INTO users (tenant_id,username,email,password_hash) VALUES (1,'existing','new@example.invalid','existing-hash')")
    before = graph_counts(state)
    r = state['call']('POST','/api/employees',3,json=NEW_EMPLOYEE)
    assert r.status_code == 409
    assert graph_counts(state) == before


@pytest.mark.parametrize('mail', ['success','false','exception'])
def test_provisioning_delivery_after_commit_and_recoverable(state, monkeypatch, mail):
    from services.mail_service import MailService
    def deliver(email, url):
        # An independent DB connection must already see the complete graph.
        assert state['sql']("SELECT COUNT(*) n FROM users u JOIN employees e ON e.id=u.employee_id JOIN tenant_memberships tm ON tm.user_id=u.id JOIN employee_credentials ec ON ec.employee_id=e.id JOIN account_activation_tokens a ON a.user_id=u.id WHERE u.email='new@example.invalid'",rows=True)[0]['n'] == 1
        if mail == 'exception': raise RuntimeError('synthetic mail failure')
        return mail == 'success'
    monkeypatch.setattr(MailService,'send_activation_email',deliver)
    r = state['call']('POST','/api/employees',3,json=NEW_EMPLOYEE)
    assert r.status_code == 201 and r.json['success'] is True
    assert r.json['activation_email_sent'] is (mail == 'success')
    uid = r.json['user_id']
    row = state['sql']('SELECT delivery_status FROM account_activation_tokens WHERE user_id=%s',(uid,),rows=True)[0]
    assert row['delivery_status'] == ('SENT' if mail=='success' else 'FAILED')
    monkeypatch.setattr(MailService,'send_activation_email',lambda *args: True)
    retry = state['call']('POST',f'/api/credentials/{uid}/resend-activation',3)
    assert retry.status_code == 200 and retry.json['activation_email_sent'] is True
    assert state['sql']('SELECT COUNT(*) n FROM account_activation_tokens WHERE user_id=%s AND used_at IS NULL',(uid,),rows=True)[0]['n'] == 1


@pytest.mark.parametrize('stage', ['connection','cursor','execute','commit','rollback','cursor_close','connection_close'])
def test_transaction_audit_failures_are_contained(monkeypatch, caplog, stage):
    from services import audit_service as audit
    class Cursor:
        def execute(self,*args):
            if stage in ('execute','rollback'): raise RuntimeError('PRIVATE_AUDIT_MARKER')
        def close(self):
            if stage == 'cursor_close': raise RuntimeError('PRIVATE_AUDIT_MARKER')
    class Connection:
        def cursor(self):
            if stage == 'cursor': raise RuntimeError('PRIVATE_AUDIT_MARKER')
            return Cursor()
        def commit(self):
            if stage == 'commit': raise RuntimeError('PRIVATE_AUDIT_MARKER')
        def rollback(self):
            if stage == 'rollback': raise RuntimeError('PRIVATE_AUDIT_MARKER')
        def close(self):
            if stage == 'connection_close': raise RuntimeError('PRIVATE_AUDIT_MARKER')
    def connect():
        if stage == 'connection': raise RuntimeError('PRIVATE_AUDIT_MARKER')
        return Connection()
    monkeypatch.setattr(audit,'get_db_connection',connect)
    assert audit.write_audit('test','test') is (stage in ('cursor_close','connection_close'))
    assert 'PRIVATE_AUDIT_MARKER' not in caplog.text


def test_transaction_explicit_audit_participates_without_commit():
    from services.audit_service import write_audit
    class Cursor:
        def execute(self,*args): raise RuntimeError('atomic failure')
        def close(self): pass
    class Connection:
        def cursor(self): return Cursor()
        def commit(self): raise AssertionError('Caller owns commit')
        def rollback(self): raise AssertionError('Caller owns rollback')
        def close(self): raise AssertionError('Caller owns connection')
    with pytest.raises(RuntimeError,match='atomic failure'):
        write_audit('test','test',connection=Connection())


def upload(state):
    import io
    return state['call']('POST','/api/documents/upload',1,data={'employee_id':'101','document_name':'Test document','file':(io.BytesIO(b'%PDF synthetic document'),'test.pdf')})


@pytest.fixture
def document_root(monkeypatch,tmp_path):
    from routes import documents
    monkeypatch.setattr(documents,'PRIVATE_ROOT',str(tmp_path))
    monkeypatch.setenv('PRIVATE_DOCUMENT_ROOT',str(tmp_path))
    return tmp_path


@pytest.mark.parametrize('stage',['connection','cursor'])
def test_transaction_document_upload_survives_audit_failure(state,monkeypatch,document_root,stage):
    from services import audit_service as audit
    def fail(): raise RuntimeError('synthetic audit failure')
    class Connection:
        cursor = staticmethod(fail)
        def close(self): pass
        def rollback(self): pass
    monkeypatch.setattr(audit,'get_db_connection',fail if stage=='connection' else lambda: Connection())
    r = upload(state)
    assert r.status_code == 201
    row = state['sql']('SELECT file_path FROM employee_documents WHERE employee_id=101',rows=True)[0]
    assert (document_root/row['file_path']).is_file()


def test_transaction_document_precommit_failure_removes_new_file(state,monkeypatch,document_root):
    from routes import documents
    original = documents.get_db_connection
    monkeypatch.setattr(documents,'get_db_connection',lambda: FaultConnection(original(),lambda q: 'INSERT INTO employee_documents' in q))
    assert upload(state).status_code == 500
    assert list(document_root.iterdir()) == []
    assert state['sql']('SELECT COUNT(*) n FROM employee_documents',rows=True)[0]['n'] == 0


def test_transaction_document_delete_filesystem_failure_is_recoverable(state,monkeypatch,document_root):
    from services import document_cleanup
    assert upload(state).status_code == 201
    doc = state['sql']('SELECT id,file_path FROM employee_documents',rows=True)[0]
    original = document_cleanup.os.remove
    def fail(path): raise OSError('synthetic file failure')
    monkeypatch.setattr(document_cleanup.os,'remove',fail)
    r = state['call']('DELETE',f"/api/documents/document/{doc['id']}",1)
    assert r.status_code == 200 and r.json['success'] and r.json['cleanup_pending']
    assert (document_root/doc['file_path']).exists()
    assert state['sql']('SELECT COUNT(*) n FROM employee_documents',rows=True)[0]['n'] == 0
    assert state['sql']('SELECT COUNT(*) n FROM document_file_cleanup',rows=True)[0]['n'] == 1
    monkeypatch.setattr(document_cleanup.os,'remove',original)
    assert document_cleanup.retry_cleanup()
    assert not (document_root/doc['file_path']).exists()
    assert state['sql']('SELECT COUNT(*) n FROM document_file_cleanup',rows=True)[0]['n'] == 0


def test_transaction_document_delete_db_failure_preserves_file(state,monkeypatch,document_root):
    from routes import documents
    assert upload(state).status_code == 201
    doc = state['sql']('SELECT id,file_path FROM employee_documents',rows=True)[0]
    original = documents.get_db_connection
    monkeypatch.setattr(documents,'get_db_connection',lambda: FaultConnection(original(),lambda q: 'DELETE FROM employee_documents' in q))
    assert state['call']('DELETE',f"/api/documents/document/{doc['id']}",1).status_code == 500
    assert (document_root/doc['file_path']).exists()
    assert state['sql']('SELECT COUNT(*) n FROM employee_documents',rows=True)[0]['n'] == 1


def test_transaction_document_replacement_cleans_old_file(state,document_root):
    assert upload(state).status_code == 201
    old = state['sql']('SELECT file_path FROM employee_documents',rows=True)[0]['file_path']
    assert upload(state).status_code == 201
    new = state['sql']('SELECT file_path FROM employee_documents',rows=True)[0]['file_path']
    assert old != new and (document_root/new).exists() and not (document_root/old).exists()


def test_transaction_employee_update_audit_connection_failure_returns_success(state,monkeypatch):
    from services import audit_service
    def fail(): raise RuntimeError('audit unavailable')
    monkeypatch.setattr(audit_service,'get_db_connection',fail)
    r = state['call']('PUT','/api/employees/101',3,json={'firstName':'Committed'})
    assert r.status_code == 200
    assert state['sql']('SELECT first_name FROM employees WHERE id=101',rows=True)[0]['first_name'] == 'Committed'


def test_transaction_login_profile_failure_does_not_commit_session(state,monkeypatch):
    from routes import auth
    original = auth.get_db_connection
    monkeypatch.setattr(auth,'get_db_connection',lambda: FaultConnection(original(),lambda q: 'SELECT first_name, last_name, profile_picture' in q))
    r = state['call']('POST','/api/login',None,json={'email':'user1','password':PASSWORD})
    assert r.status_code == 500
    assert state['sql']('SELECT COUNT(*) n FROM refresh_tokens',rows=True)[0]['n'] == 0



def test_schema_bootstrap_is_optional_idempotent_and_does_not_relink(schema_connection,monkeypatch):
    from config import Config
    from db import init_db
    conn = schema_connection
    for key,value in {'DB_HOST':'127.0.0.1','DB_PORT':int(os.environ['PHASE_A_MYSQL_TEST_PORT']), 'DB_USER':'phase_e_owner','DB_PASSWORD':'phase-e-synthetic-only','DB_NAME':conn.database,'ADMIN_EMAIL':'admin@example.invalid','ADMIN_PASSWORD':'Initial-Password!'}.items():
        monkeypatch.setattr(Config,key,value)
    monkeypatch.setattr(mysql.connector,'connect',_CONNECT)
    init_db()
    import app
    r = app.app.test_client().post('/api/login',json={'email':'admin@example.invalid','password':'Initial-Password!'})
    assert r.status_code == 200 and r.json['role'] == 'Administrator'
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET role='Employee'")
    conn.commit()
    init_db()
    cursor.execute('SELECT COUNT(*),MIN(role) FROM users')
    assert cursor.fetchone() == (1,'Employee')
    cursor.execute('SELECT COUNT(*) FROM tenant_memberships')
    assert cursor.fetchone()[0] == 1
    cursor.close()


def test_schema_conflicting_identity_fails_without_merging(schema_connection):
    from migrations.runner import _versions
    conn = schema_connection
    for name,module in _versions():
        if name.startswith('005'): break
        module.upgrade(conn)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO employees (tenant_id,first_name,last_name,email) SELECT id,'Conflict','Marker','first@example.invalid' FROM tenants LIMIT 1")
    employee = cursor.lastrowid
    for username in ('first','second'):
        cursor.execute('INSERT INTO users (employee_id,username,email,password_hash) VALUES (%s,%s,%s,%s)', (employee,username,username+'@example.invalid','unchanged'))
    conn.commit()
    with pytest.raises(RuntimeError,match='operator review'):
        importlib.import_module('migrations.versions.005_phase_e_schema_identity').upgrade(conn)
    cursor.execute('SELECT COUNT(*) FROM users')
    assert cursor.fetchone()[0] == 2
    cursor.execute('SELECT email FROM employees WHERE id=%s',(employee,))
    assert cursor.fetchone()[0] == 'first@example.invalid'
    cursor.close()


def test_schema_runtime_uses_dml_only_account(state,monkeypatch):
    from config import Config
    database = os.environ.get('PHASE_A_MYSQL_TEST_DATABASE', 'people_phase_a_test')
    state['sql']("CREATE USER IF NOT EXISTS 'phase_e_runtime'@'%' IDENTIFIED BY 'phase-e-runtime-only'")
    state['sql'](f"GRANT SELECT,INSERT,UPDATE,DELETE ON `{database}`.* TO 'phase_e_runtime'@'%'")
    monkeypatch.setattr(Config,'DB_USER','phase_e_runtime')
    monkeypatch.setattr(Config,'DB_PASSWORD','phase-e-runtime-only')
    for path in ['/api/settings/notifications','/api/company/','/api/checkin/today/103','/api/admin/payroll']:
        r = state['call']('GET',path,3)
        assert r.status_code == 200, (path,r.status_code,r.json)



def test_transaction_lost_commit_acknowledgement_never_deletes_committed_file(state,monkeypatch,document_root):
    from routes import documents
    original = documents.get_db_connection
    class LostAck:
        def __init__(self,conn): self.conn = conn
        def __getattr__(self,name): return getattr(self.conn,name)
        def commit(self):
            self.conn.commit()
            raise RuntimeError('synthetic lost acknowledgement')
    monkeypatch.setattr(documents,'get_db_connection',lambda: LostAck(original()))
    assert upload(state).status_code == 500
    row = state['sql']('SELECT file_path FROM employee_documents',rows=True)[0]
    assert (document_root/row['file_path']).exists()
