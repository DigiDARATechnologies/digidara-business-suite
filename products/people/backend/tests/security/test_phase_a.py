"""Executed HTTP/SQL regressions against a disposable MySQL database only.

Set PHASE_A_MYSQL_TEST_PORT to an isolated container's loopback port. Its
credentials use dedicated PHASE_A_MYSQL_TEST_* variables because conftest
deliberately poisons normal DB_* values to prevent accidental external I/O.
Never point this port at an existing database server: this fixture clears the
fixed people_phase_a_test database. No configured application database is used.
"""
import datetime
import importlib
import io
import os
from concurrent.futures import ThreadPoolExecutor

import bcrypt
import jwt
import mysql.connector
import pymysql
import pytest
from PIL import Image

from config import Config
from session_security import credential_version
from services.mail_service import MailService
from services.password_policy import verify_password

_CONNECT = mysql.connector.connect
_PYCONNECT = pymysql.connect
_SCHEMA_READY = False
PASSWORD = 'PhaseA-TestPassword!'
HASH = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(rounds=4)).decode()


@pytest.fixture
def state(monkeypatch):
    global _SCHEMA_READY
    port = os.environ.get('PHASE_A_MYSQL_TEST_PORT')
    if not port:
        pytest.skip('Requires disposable MySQL: PHASE_A_MYSQL_TEST_PORT')
    db_user = os.environ.get('PHASE_A_MYSQL_TEST_USER', 'root')
    db_password = os.environ.get('PHASE_A_MYSQL_TEST_PASSWORD', 'phase-a-disposable-only')
    db_name = os.environ.get('PHASE_A_MYSQL_TEST_DATABASE', 'people_phase_a_test')
    for name, value in dict(DB_HOST='127.0.0.1', DB_PORT=int(port), DB_USER=db_user,
                            DB_PASSWORD=db_password, DB_NAME=db_name,
                            ADMIN_EMAIL='seed@example.invalid', ADMIN_PASSWORD=PASSWORD).items():
        monkeypatch.setattr(Config, name, value)
    def connect(**kwargs):
        assert kwargs.get('host') == '127.0.0.1'
        assert kwargs.get('port') == int(port)
        assert kwargs.get('database') == db_name
        return _CONNECT(**kwargs)
    monkeypatch.setattr(mysql.connector, 'connect', connect)
    def pyconnect(**kwargs):
        assert kwargs.get('host') == '127.0.0.1' and kwargs.get('database') == db_name
        assert kwargs.get('port') == int(port)
        return _PYCONNECT(**kwargs)
    monkeypatch.setattr(pymysql, 'connect', pyconnect)
    from db import get_db_connection, init_db
    from migrations.runner import run_migrations
    if not _SCHEMA_READY:
        init_db(); run_migrations(); run_migrations()
        _SCHEMA_READY = True
    def sql(query, params=(), rows=False):
        conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(query, params)
            result = cursor.fetchall() if rows else cursor.lastrowid
            conn.commit()
            return result
        finally:
            cursor.close(); conn.close()
    conn = get_db_connection(); cursor = conn.cursor()
    cursor.execute('SHOW TABLES')
    tables = [row[0] for row in cursor.fetchall()]
    cursor.execute('SET FOREIGN_KEY_CHECKS=0')
    for table in tables:
        if table != 'schema_migrations': cursor.execute(f'TRUNCATE TABLE `{table}`')
    cursor.execute('SET FOREIGN_KEY_CHECKS=1'); conn.commit(); cursor.close(); conn.close()
    sql("INSERT INTO tenants (id,name,slug) VALUES (1,'A','digidara'),(2,'B','tenant-b')")
    sql("INSERT INTO departments (tenant_id,name,is_active) VALUES (1,'Support',TRUE),(2,'Support',TRUE)")
    for uid, emp, tenant, employee_number, role in ((1,101,1,1,'EMPLOYEE'), (2,102,1,2,'HR_ADMIN'), (3,103,1,3,'COMPANY_ADMIN'), (4,201,2,1,'COMPANY_ADMIN')):
        sql("INSERT INTO employees (id,tenant_id,employee_number,first_name,last_name,email,status,basic_salary) VALUES (%s,%s,%s,'Test','Worker',%s,'Active',1000)", (emp,tenant,employee_number,f'user{uid}@example.invalid'))
        sql("INSERT INTO users (tenant_id,id,employee_id,username,email,password_hash,password_set_at,role,account_status) VALUES (%s,%s,%s,%s,%s,%s,CURRENT_TIMESTAMP,%s,'Active')", (tenant,uid,emp,f'user{uid}',f'user{uid}@example.invalid',HASH,'Employee' if uid==1 else 'Admin'))
        sql("INSERT INTO tenant_memberships (id,tenant_id,user_id,employee_id,role,status) VALUES (%s,%s,%s,%s,%s,'ACTIVE')", (uid,tenant,uid,emp,role))
        sql("INSERT INTO employee_credentials (tenant_id,employee_id,username,password) VALUES (%s,%s,%s,%s)", (tenant,emp,f'user{uid}',HASH))
    sql("INSERT INTO payroll (id,tenant_id,employee_id,month,basic_salary,net_salary) VALUES (501,1,101,'2026-09',1000,1000)")
    from app import app
    from rate_limits import limiter
    app.config['TESTING'] = True
    limiter.reset()
    sent = {}
    monkeypatch.setattr(MailService, 'send_otp_email', lambda email,code: sent.update(email=email,code=code) or True)
    monkeypatch.setattr(MailService, 'send_activation_email', lambda email,url: sent.update(email=email,url=url) or True)
    def token(uid=1):
        from session_security import issue_session
        user = sql('SELECT * FROM users WHERE id=%s',(uid,),True)[0]
        conn = get_db_connection(); cursor = conn.cursor()
        try:
            result = issue_session(cursor, user, uid)
            conn.commit()
            return result['token']
        finally: cursor.close(); conn.close()
    def call(method,path,uid=1,**kwargs):
        headers=kwargs.pop('headers',{})
        if uid is not None: headers['Authorization']='Bearer '+token(uid)
        return app.test_client().open(path,method=method,headers=headers,**kwargs)
    return dict(sql=sql,call=call,token=token,app=app,sent=sent)


def test_signup_is_closed_without_writes(state):
    before=state['sql']('SELECT COUNT(*) n FROM users',rows=True)
    assert state['call']('POST','/api/signup',None,json={'email':'outsider@example.invalid','password':PASSWORD}).status_code==403
    assert state['sql']('SELECT COUNT(*) n FROM users',rows=True)==before


@pytest.mark.parametrize('field',['salary','basic_salary','basicSalary','hra','allowances','deductions','pf_deduction','tds','department','status','joining_date','tenant_id','id','role','username','email'])
def test_self_sensitive_fields_rejected(state,field):
    response=state['call']('PUT','/api/employees/101',json={field:'10000'})
    assert response.status_code==403
    row=state['sql']('SELECT basic_salary,status FROM employees WHERE id=101',rows=True)[0]
    assert row['basic_salary']==1000 and row['status']=='Active'


def test_self_normal_and_company_admin_updates(state):
    assert state['call']('PUT','/api/employees/101',json={'phone':'1234567890'}).status_code==200
    assert state['sql']('SELECT phone FROM employees WHERE id=101',rows=True)[0]['phone']=='1234567890'
    assert state['call']('PUT','/api/employees/101',3,json={'basic_salary':1500,'department':'Support'}).status_code==200
    assert state['sql']('SELECT basic_salary FROM employees WHERE id=101',rows=True)[0]['basic_salary']==1500


def test_foreign_employee_update_hidden(state):
    assert state['call']('PUT','/api/employees/101',4,json={'phone':'stolen'}).status_code==404


@pytest.mark.parametrize('uid',[1,2])
@pytest.mark.parametrize('method,path,body',[
    ('POST','/api/admin/payroll/generate',{'month':'2026-10'}),
    ('PATCH','/api/admin/payroll/501/set-salary',{'basic_salary':9}),
    ('PUT','/api/admin/payroll/process/501',{}),
    ('POST','/api/admin/payroll/process-all',{}),
    ('POST','/api/payroll/calculate',{}),('POST','/api/payroll/lock',{'month':'2026-09'}),
    ('PUT','/api/settings/password',{'username':'user3','password':PASSWORD}),
    ('DELETE','/api/employees/101',{}),
    ('PUT','/api/credentials/3',{'role':'Employee'})])
def test_denied_role_actions(state,uid,method,path,body):
    assert state['call'](method,path,uid,json=body).status_code==403


def test_company_admin_payroll_and_foreign_record(state):
    assert state['call']('PUT','/api/admin/payroll/process/501',4,json={}).status_code==404
    assert state['call']('PUT','/api/admin/payroll/process/501',3,json={}).status_code==200
    assert state['sql']('SELECT status FROM payroll WHERE id=501',rows=True)[0]['status']=='Paid'


@pytest.mark.parametrize('method,path,body', [('GET','/api/attendance/',None),('GET','/api/activity/admin/all',None),('POST','/api/activity/',{'employee_id':102,'task_title':'forged','deadline':'2026-10-01'})])
def test_employee_tenant_wide_endpoints_denied(state,method,path,body):
    assert state['call'](method,path,json=body).status_code==403
    assert state['call'](method,path,3,json=body).status_code in (200,201)


@pytest.mark.parametrize('change',[
    "UPDATE users SET account_status='Suspended' WHERE id=1",
    "UPDATE tenant_memberships SET status='INACTIVE' WHERE id=1",
    "UPDATE employees SET status='Terminated' WHERE id=101"])
def test_old_session_denied_after_deactivation(state,change):
    headers={'Authorization':'Bearer '+state['token']()}
    client=state['app'].test_client()
    assert client.get('/api/me/profile',headers=headers).status_code==200
    state['sql'](change)
    assert client.get('/api/me/profile',headers=headers).status_code==403


def test_demotion_is_immediate_on_existing_token(state):
    headers={'Authorization':'Bearer '+state['token'](2)}
    assert state['app'].test_client().get('/api/activity/admin/all',headers=headers).status_code==200
    assert state['call']('PUT','/api/credentials/2',3,json={'role':'Employee'}).status_code==200
    assert state['app'].test_client().get('/api/activity/admin/all',headers=headers).status_code==403


def test_credentials_revoke_disables_existing_token(state):
    token=state['token']()
    assert state['call']('DELETE','/api/credentials/1',3).status_code==200
    assert state['app'].test_client().get('/api/me/profile',headers={'Authorization':'Bearer '+token}).status_code==403


def test_employee_deactivation_preserves_history(state):
    sql=state['sql']
    sql("INSERT INTO payments (tenant_id,employee_id,month) VALUES (1,101,'2026-09')")
    sql("INSERT INTO attendance (tenant_id,employee_id,date) VALUES (1,101,'2026-09-01')")
    sql("INSERT INTO leave_requests (tenant_id,employee_id,start_date,end_date) VALUES (1,101,'2026-09-01','2026-09-01')")
    sql("INSERT INTO resignation_requests (tenant_id,employee_id,reason,applied_date) VALUES (1,101,'test','2026-09-01')")
    token=state['token']()
    assert state['call']('DELETE','/api/employees/101',3).status_code==200
    for table in ('employees','attendance','payments','payroll','leave_requests','resignation_requests'):
        assert sql(f'SELECT COUNT(*) n FROM {table} WHERE '+('id=101' if table=='employees' else 'employee_id=101'),rows=True)[0]['n']==1
    assert state['app'].test_client().get('/api/me/profile',headers={'Authorization':'Bearer '+token}).status_code==403
    assert state['call']('GET','/api/employees/101',3).status_code==200
    assert 101 not in [row['id'] for row in state['call']('GET','/api/employees/',3).json['data']]
    assert sql("SELECT COUNT(*) n FROM audit_events WHERE action='employee.deactivate'",rows=True)[0]['n']==1


def image_bytes():
    stream=io.BytesIO(); Image.new('RGB',(8,8),'red').save(stream,'PNG'); return stream.getvalue()


def test_photo_upload_and_access_matrix(state):
    response=state['call']('POST','/api/employees/101/profile-picture',data={'file':(io.BytesIO(image_bytes()),'photo.png')})
    assert response.status_code==200
    name=response.json['filename']; assert name.endswith('.jpg') and 'photo' not in name
    path='/api/employees/profile-pictures/'+name
    assert state['call']('GET',path,None).status_code==401
    assert state['call']('GET',path,4).status_code==404
    assert state['call']('GET',path,3).status_code==200
    response=state['call']('GET',path)
    assert response.mimetype=='image/jpeg' and response.headers['Cache-Control']=='no-store'
    Image.open(io.BytesIO(response.data)).verify()


@pytest.mark.parametrize('filename,content,status',[
    ('script.html',b'<script>alert(1)</script>',400),('script.svg',b'<svg onload="alert(1)"/>',400),
    ('photo.png',b'<html>not an image</html>',400),('photo.jpg',b'x'*(5*1024*1024+1),413)],
    ids=['html','svg','not-image','too-large'])
def test_invalid_photo_rejected(state,filename,content,status):
    assert state['call']('POST','/api/employees/101/profile-picture',data={'file':(io.BytesIO(content),filename)}).status_code==status
    assert state['sql']('SELECT profile_picture FROM employees WHERE id=101',rows=True)[0]['profile_picture'] is None


def issue(state,email='user1@example.invalid'):
    response=state['call']('POST','/api/forgot-password',None,json={'email':email})
    assert response.status_code==200
    return dict(email=email,challenge_id=response.json['challenge_id'],token=state['sent'].get('code'),password='New-PhaseA-Password!')


def test_reset_valid_consumed_and_revokes_session(state):
    old_token=state['token'](); payload=issue(state)
    record=state['sql']('SELECT token FROM password_resets',rows=True)[0]
    assert payload['token'] not in record['token']
    assert state['call']('POST','/api/verify-reset-token',None,json=payload).status_code==200
    assert state['call']('POST','/api/reset-password-now',None,json=payload).status_code==200
    assert state['call']('POST','/api/reset-password-now',None,json=payload).status_code==400
    assert state['app'].test_client().get('/api/me/profile',headers={'Authorization':'Bearer '+old_token}).status_code==401
    assert verify_password(payload['password'], state['sql']('SELECT password_hash FROM users WHERE id=1', rows=True)[0]['password_hash'])[0]


def test_reset_attempt_budget_and_expiry(state):
    payload=issue(state)
    for _ in range(5):
        assert state['call']('POST','/api/verify-reset-token',None,json={**payload,'token':'000000'}).status_code==400
    assert state['call']('POST','/api/reset-password-now',None,json=payload).status_code==400
    payload=issue(state)
    state['sql']('UPDATE password_resets SET expires_at=DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 1 MINUTE)')
    assert state['call']('POST','/api/reset-password-now',None,json=payload).status_code==400


def test_reset_resend_and_account_binding(state):
    old=issue(state); new=issue(state)
    assert state['call']('POST','/api/reset-password-now',None,json=old).status_code==400
    assert state['call']('POST','/api/reset-password-now',None,json={**new,'email':'user2@example.invalid'}).status_code==400
    assert state['call']('POST','/api/reset-password-now',None,json=new).status_code==200


def test_reset_unknown_and_mail_failure_same_response(state,monkeypatch):
    known=state['call']('POST','/api/forgot-password',None,json={'email':'user1@example.invalid'})
    unknown=state['call']('POST','/api/forgot-password',None,json={'email':'unknown@example.invalid'})
    monkeypatch.setattr(MailService,'send_otp_email',lambda *args:False)
    failure=state['call']('POST','/api/forgot-password',None,json={'email':'user1@example.invalid'})
    assert known.status_code==unknown.status_code==failure.status_code==200
    assert known.json['message']==unknown.json['message']==failure.json['message']
    assert len(known.json['challenge_id'])==len(unknown.json['challenge_id'])==64


def test_atomic_reset_concurrent_consumption(state):
    payload=issue(state)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:state['call']('POST','/api/reset-password-now',None,json=payload).status_code,range(2)))
    assert sorted(results)==[200,400]


def test_real_app_limiter_enforces_login_and_forgot(state):
    from rate_limits import limiter
    assert limiter.initialized and limiter in state['app'].extensions['limiter']
    responses=[state['call']('POST','/api/login',None,json={}).status_code for _ in range(11)]
    assert responses[:10]==[400]*10 and responses[-1]==429
    responses=[state['call']('POST','/api/forgot-password',None,json={'email':'unknown@example.invalid'}).status_code for _ in range(6)]
    assert responses==[200]*5+[429]


def test_admin_provisioning_and_activation(state):
    from urllib.parse import urlparse,parse_qs
    response=state['call']('POST','/api/employees/',3,json={'firstName':'New','lastName':'Worker','email':'new@example.invalid','department':'Support','designation':'Staff'})
    assert response.status_code==201
    activation=parse_qs(urlparse(state['sent']['url']).query)['token'][0]
    response=state['call']('POST','/api/activate-account',None,json={'token':activation,'password':PASSWORD})
    assert response.status_code==200
    assert state['call']('POST','/api/login',None,json={'email':'new@example.invalid','password':PASSWORD}).status_code==200
    assert state['call']('POST','/api/activate-account',None,json={'token':activation,'password':PASSWORD}).status_code==400


def test_migration_003_idempotent(state):
    from db import get_db_connection
    migration=importlib.import_module('migrations.versions.003_phase_a_reset_challenges')
    conn=get_db_connection()
    try:
        migration.upgrade(conn); migration.upgrade(conn)
    finally: conn.close()
    state['sql']("INSERT INTO password_resets (user_id,token,expires_at) VALUES (1,'legacy-code',DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 15 MINUTE))")
    conn=get_db_connection()
    try: migration.upgrade(conn)
    finally: conn.close()
    assert state['sql']("SELECT used FROM password_resets WHERE token='legacy-code'",rows=True)[0]['used']==1
    columns=state['sql']("SHOW COLUMNS FROM password_resets",rows=True)
    assert {'challenge_id','attempts'} <= {row['Field'] for row in columns}


def test_password_change_invalidates_prior_token(state):
    token=state['token']()
    assert state['call']('POST','/api/change-password',json={'current_password':PASSWORD,'new_password':'Changed-PhaseA-Password!'}).status_code==200
    assert state['app'].test_client().get('/api/me/profile',headers={'Authorization':'Bearer '+token}).status_code==401


def test_offboarding_cannot_be_undone_by_old_activation_link(state):
    from urllib.parse import urlparse,parse_qs
    created=state['call']('POST','/api/employees/',3,json={'firstName':'Pending','lastName':'Worker','email':'pending@example.invalid','department':'Support','designation':'Staff'})
    employee_id=created.json['data']['id']
    activation=parse_qs(urlparse(state['sent']['url']).query)['token'][0]
    assert state['call']('DELETE',f'/api/employees/{employee_id}',3).status_code==200
    assert state['call']('POST','/api/activate-account',None,json={'token':activation,'password':PASSWORD}).status_code==400


def test_foreign_photo_upload_and_legacy_active_content_denied(state,tmp_path,monkeypatch):
    assert state['call']('POST','/api/employees/101/profile-picture',4,data={'file':(io.BytesIO(image_bytes()),'photo.png')}).status_code==404
    from routes import employees
    monkeypatch.setattr(employees,'PROFILE_UPLOAD_FOLDER',str(tmp_path))
    (tmp_path/'legacy.html').write_text('<script>alert(1)</script>')
    state['sql']("UPDATE employees SET profile_picture='legacy.html' WHERE id=101")
    assert state['call']('GET','/api/employees/profile-pictures/legacy.html').status_code==404


def test_company_admin_can_generate_and_edit_payroll(state):
    assert state['call']('POST','/api/admin/payroll/generate',3,json={'month':'2026-10'}).status_code==200
    assert state['call']('PATCH','/api/admin/payroll/501/set-salary',3,json={'basic_salary':1200,'hra':0,'allowances':0,'pf_deduction':0,'tds':0}).status_code==200
    assert state['sql']('SELECT basic_salary FROM payroll WHERE id=501',rows=True)[0]['basic_salary']==1200


def test_employee_payroll_details_use_payroll_deductions_and_enforce_access(state):
    """The employee payroll join must select payroll values, not ambiguous columns.

    Both payroll and employees contain PF/TDS/deductions/status.  Executing
    this against MySQL catches an accidental removal of the `p.` qualifiers.
    """
    state['sql'](
        "UPDATE payroll SET pf_deduction=12.5,tds=7.5,deductions=20,net_salary=980,status='Pending' WHERE id=501"
    )
    response = state['call']('GET', '/api/admin/payroll/employee/101', 3)
    assert response.status_code == 200
    record = response.json['data'][0]
    assert record['pf_deduction'] == 12.5
    assert record['tds'] == 7.5
    assert record['deductions'] == 20.0
    assert record['status'] == 'Pending'

    # An employee may read only their own payroll; another employee ID is not
    # exposed merely because the route is used by administrators too.
    assert state['call']('GET', '/api/admin/payroll/employee/102', 1).status_code == 404
