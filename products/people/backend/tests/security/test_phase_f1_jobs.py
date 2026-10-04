"""F1: real disposable MySQL claims, transactions and recovery; no provider I/O."""
import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Event

import mysql.connector
import pytest

from services import job_runner as runner
from services.sync_service import HikCentralSync

CONNECT = mysql.connector.connect
DUE = datetime(2026, 1, 1)


@pytest.fixture(scope='module')
def database():
    port = os.environ.get('PHASE_A_MYSQL_TEST_PORT')
    if not port:
        pytest.skip('Requires disposable MySQL')
    schema = 'people_phase_f1_' + uuid.uuid4().hex
    admin = CONNECT(host='127.0.0.1', port=int(port),
                    user=os.environ.get('PHASE_A_MYSQL_TEST_USER', 'root'),
                    password=os.environ.get('PHASE_A_MYSQL_TEST_PASSWORD', 'phase-a-disposable-only'))
    cur = admin.cursor()
    cur.execute(f'CREATE DATABASE {schema}')
    cur.execute("CREATE USER IF NOT EXISTS 'phase_f1_owner'@'%' IDENTIFIED BY 'f1-synthetic-only'")
    cur.execute(f"GRANT ALL ON {schema}.* TO 'phase_f1_owner'@'%'")
    def connect():
        return CONNECT(host='127.0.0.1', port=int(port), user='phase_f1_owner',
                       password='f1-synthetic-only', database=schema)
    conn = connect()
    from migrations.runner import run_migrations
    try:
        run_migrations(conn)
        conn.close()
        yield connect
    finally:
        cur.execute(f'DROP DATABASE {schema}')
        cur.close()
        admin.close()


@pytest.fixture
def jobs(database, monkeypatch):
    import scheduler
    from services import resignation_service
    def sql(query, args=(), rows=False):
        conn = database()
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(query,args)
            result = cur.fetchall() if rows else cur.lastrowid
            conn.commit()
            return result
        finally:
            cur.close()
            conn.close()
    sql('DELETE FROM scheduled_job_attempts')
    sql('DELETE FROM scheduled_job_runs')
    sql('DELETE FROM resignation_requests')
    sql('DELETE FROM attendance')
    sql("INSERT IGNORE INTO tenants(id,name,slug) VALUES (2,'Other','other')")
    sql("UPDATE tenants SET status='ACTIVE'")
    sql("INSERT IGNORE INTO employees(id,tenant_id,first_name,last_name,email,status) VALUES (901,1,'F1','A','f1a@example.invalid','Active'),(902,2,'F1','B','f1b@example.invalid','Active')")
    sql("UPDATE employees SET status='Active' WHERE id IN (901,902)")
    monkeypatch.setattr(runner, 'get_db_connection', database)
    monkeypatch.setattr(scheduler, 'get_db_connection', database)
    monkeypatch.setattr(resignation_service, 'get_db_connection', database)
    from config import Config
    monkeypatch.setattr(Config, 'LEGACY_INTEGRATION_OWNER_SLUG', 'digidara')
    return sql


def good(conn, tenant, due):
    return 'succeeded'


def bad(conn, tenant, due):
    raise RuntimeError('synthetic-secret-must-not-be-logged')


def run(handler=good, tenant=1, due=DUE, key='test_job'):
    return runner.execute(key,tenant,due,handler)


def test_first_claim_and_success_never_repeats(jobs):
    calls = []
    def handler(*args):
        calls.append(1)
        return 'succeeded'
    assert run(handler) == 'succeeded'
    assert run(handler) == 'succeeded'
    assert calls == [1]
    assert jobs('SELECT attempt,status FROM scheduled_job_runs',rows=True) == [{'attempt':1,'status':'succeeded'}]


def test_duplicate_concurrent_claim(jobs):
    entered, release = Event(), Event()
    def handler(*args):
        entered.set()
        assert release.wait(10)
        return 'succeeded'
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(run,handler)
        try:
            assert entered.wait(10)
            assert run() == 'busy'
        finally:
            release.set()
        assert first.result(timeout=10) == 'succeeded'
    assert jobs('SELECT COUNT(*) n FROM scheduled_job_attempts',rows=True)[0]['n'] == 1


def test_distinct_tenants_can_execute_concurrently(jobs):
    entered, release = Event(), Event()
    def handler(*args):
        entered.set()
        assert release.wait(10)
        return 'succeeded'
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(run,handler)
        try:
            assert entered.wait(10)
            assert run(tenant=2) == 'succeeded'
        finally:
            release.set()
        assert first.result(timeout=10) == 'succeeded'


def test_distinct_occurrences_have_separate_identity(jobs):
    assert run() == 'succeeded'
    assert run(due=DUE+timedelta(minutes=30)) == 'succeeded'
    assert jobs('SELECT COUNT(*) n FROM scheduled_job_runs',rows=True)[0]['n'] == 2


def test_failed_retry_preserves_identity_and_history(jobs, caplog):
    assert run(bad) == 'retryable'
    assert run() == 'retryable'  # backoff enforced
    jobs('UPDATE scheduled_job_runs SET next_attempt_at=NULL')
    assert run() == 'succeeded'
    assert run(bad) == 'succeeded'
    assert jobs('SELECT attempt,status FROM scheduled_job_attempts ORDER BY attempt',rows=True) == [
        {'attempt':1,'status':'failed'}, {'attempt':2,'status':'succeeded'}]
    assert 'synthetic-secret' not in caplog.text
    assert 'synthetic-secret' not in str(jobs('SELECT * FROM scheduled_job_runs',rows=True))


def test_retry_limit(jobs):
    for expected in ('retryable','retryable','failed'):
        jobs('UPDATE scheduled_job_runs SET next_attempt_at=NULL')
        assert run(bad) == expected
    assert run() == 'failed'
    assert jobs('SELECT attempt FROM scheduled_job_runs',rows=True)[0]['attempt'] == 3


@pytest.mark.parametrize('committed', [False,True])
def test_completion_failure_or_lost_ack_is_recoverable(jobs, database, committed):
    class Connection:
        def __init__(self):
            self.conn = database()
            self.commits = 0
        def __getattr__(self, name):
            return getattr(self.conn,name)
        def commit(self):
            self.commits += 1
            if self.commits == 3:
                if committed:
                    self.conn.commit()
                raise RuntimeError('synthetic commit failure')
            self.conn.commit()
    calls = []
    def handler(conn,tenant,due):
        calls.append(1)
        cur = conn.cursor()
        cur.execute("UPDATE employees SET status='Resigned' WHERE id=901 AND tenant_id=1")
        cur.close()
        return 'succeeded'
    with pytest.raises(RuntimeError):
        runner.execute('test_job',1,DUE,handler,connect=Connection)
    assert jobs('SELECT status FROM employees WHERE id=901',rows=True)[0]['status'] == ('Resigned' if committed else 'Active')
    runner.recover_due({'test_job':handler})
    assert run(handler) == 'succeeded'
    assert len(calls) == (1 if committed else 2)


def test_explicit_global_occurrence_is_unique(jobs, monkeypatch):
    monkeypatch.setattr(runner,'GLOBAL_JOBS',frozenset({'test_global'}))
    assert run(tenant=None,key='test_global') == 'succeeded'
    assert run(bad,tenant=None,key='test_global') == 'succeeded'
    assert jobs('SELECT tenant_scope,attempt FROM scheduled_job_runs',rows=True) == [{'tenant_scope':0,'attempt':1}]


def test_future_occurrence_waits(jobs):
    assert run(bad,due=datetime.now(timezone.utc)+timedelta(days=1)) == 'pending'
    assert jobs('SELECT attempt FROM scheduled_job_runs',rows=True)[0]['attempt'] == 0


@pytest.mark.parametrize('tenant', [None,0,-1,'1',True])
def test_requires_explicit_valid_tenant(tenant):
    with pytest.raises(ValueError):
        run(tenant=tenant)


def test_recover_retryable(jobs):
    assert run(bad) == 'retryable'
    jobs('UPDATE scheduled_job_runs SET next_attempt_at=NULL')
    runner.recover_due({'test_job':good})
    assert jobs('SELECT status,attempt FROM scheduled_job_runs',rows=True) == [{'status':'succeeded','attempt':2}]


def test_process_death_rolls_back_and_recovers(jobs, database):
    # The child is a real independent worker and connects only to this disposable schema.
    conn = database()
    schema, port = conn.database, conn.server_port
    conn.close()
    code = """
import sys, time, mysql.connector
from services.job_runner import execute
from datetime import datetime
def connect():
    return mysql.connector.connect(host='127.0.0.1',port=int(sys.argv[2]),
        user='phase_f1_owner',password='f1-synthetic-only',database=sys.argv[1])
def work(conn,tenant,due):
    c=conn.cursor()
    c.execute("UPDATE employees SET status='Resigned' WHERE id=901 AND tenant_id=1")
    c.close()
    print('claimed',flush=True)
    time.sleep(30)
    return 'succeeded'
execute('test_job',1,datetime(2026,1,1),work,connect=connect)
"""
    env = dict(os.environ, PYTHONPATH=os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    child = subprocess.Popen([sys.executable,'-c',code,schema,str(port)],stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE,text=True,env=env)
    try:
        # Timeout bounds startup, and the child remains alive while the competing claim runs.
        with ThreadPoolExecutor(1) as pool:
            assert pool.submit(child.stdout.readline).result(timeout=15).strip() == 'claimed'
        assert run() == 'busy'
    finally:
        child.kill()
        child.communicate(timeout=10)
    assert jobs('SELECT status FROM employees WHERE id=901',rows=True)[0]['status'] == 'Active'
    runner.recover_due({'test_job':good})
    assert jobs('SELECT status,attempt FROM scheduled_job_runs',rows=True) == [{'status':'succeeded','attempt':2}]
    assert jobs('SELECT error_summary FROM scheduled_job_attempts WHERE attempt=1',rows=True)[0]['error_summary'] == 'worker_interrupted'


def due_request(sql, tenant=1, employee=901, status='Notice Period', date='2020-01-01'):
    return sql('''INSERT INTO resignation_requests(tenant_id,employee_id,reason,applied_date,status,notice_period_end_date)
                  VALUES (%s,%s,'synthetic','2020-01-01',%s,%s)''', (tenant,employee,status,date))


def test_due_resignation_and_duplicate_preserve_history(jobs):
    import scheduler
    rid = due_request(jobs)
    assert run(scheduler.resignation_job,key='resignation_daily') == 'succeeded'
    assert run(scheduler.resignation_job,key='resignation_daily') == 'succeeded'
    assert jobs('SELECT status,reason FROM resignation_requests WHERE id=%s',(rid,),True) == [{'status':'Resigned','reason':'synthetic'}]
    assert jobs('SELECT status FROM employees WHERE id=901',rows=True)[0]['status'] == 'Resigned'
    from services.resignation_service import auto_process_resignations
    assert auto_process_resignations(1) == (True,0)


def test_direct_resignation_competitors_process_once(jobs):
    from services.resignation_service import auto_process_resignations
    due_request(jobs)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(auto_process_resignations,[1,1]))
    assert sorted(results) == [(True,0),(True,1)]


@pytest.mark.parametrize('status,date', [('Resigned','2020-01-01'),('Pending','2020-01-01'),('Notice Period','2099-01-01')])
def test_processed_or_not_due_noop(jobs,status,date):
    from services.resignation_service import auto_process_resignations
    due_request(jobs,status=status,date=date)
    assert auto_process_resignations(1) == (True,0)
    assert jobs('SELECT status FROM employees WHERE id=901',rows=True)[0]['status'] == 'Active'


def test_resignation_tenant_isolation_and_foreign_employee(jobs):
    from services.resignation_service import auto_process_resignations
    due_request(jobs,tenant=2,employee=902)
    due_request(jobs,tenant=1,employee=902)  # malformed legacy cross-tenant link
    assert auto_process_resignations(1) == (True,0)
    assert jobs('SELECT status FROM employees WHERE id=902',rows=True)[0]['status'] == 'Active'


def test_resignation_failure_rolls_back_employee_and_request(jobs):
    from services.resignation_service import process_due_resignations
    rid = due_request(jobs)
    def handler(conn, tenant, due):
        assert process_due_resignations(conn,tenant,DUE.date()) == 1
        raise RuntimeError('after writes')
    assert run(handler) == 'retryable'
    assert jobs('SELECT status FROM employees WHERE id=901',rows=True)[0]['status'] == 'Active'
    assert jobs('SELECT status FROM resignation_requests WHERE id=%s',(rid,),True)[0]['status'] == 'Notice Period'


def test_hikcentral_owner_and_duplicate(jobs, monkeypatch):
    import scheduler
    calls = []
    monkeypatch.setattr(scheduler,'execute_integration',lambda connection,owner_tenant_id,*args,**kwargs:
                        calls.append((owner_tenant_id,connection is not None)) or {})
    assert run(scheduler.hikcentral_job,key='hikcentral_sync') == 'succeeded'
    assert run(scheduler.hikcentral_job,key='hikcentral_sync') == 'succeeded'
    assert calls == [(1,True)]


def test_hikcentral_nonowner_never_enters_provider(jobs, monkeypatch):
    import scheduler
    monkeypatch.setattr(scheduler,'execute_integration',lambda *a,**kw: pytest.fail('provider entered'))
    assert run(scheduler.hikcentral_job,tenant=2,key='hikcentral_sync') == 'skipped'


def test_hikcentral_failure_recorded(jobs, monkeypatch):
    import scheduler
    def fail(*args, **kwargs):
        raise RuntimeError('synthetic provider failure')
    monkeypatch.setattr(scheduler,'execute_integration',fail)
    assert run(scheduler.hikcentral_job,key='hikcentral_sync') == 'retryable'


def test_hikcentral_dedupe_across_occurrences(jobs, monkeypatch):
    jobs("""INSERT INTO tenant_integration_mappings
         (tenant_id,integration_id,entity_type,external_id,local_entity_id)
         SELECT 1,id,'employee','901',901 FROM tenant_integrations WHERE tenant_id=1
         ON DUPLICATE KEY UPDATE local_entity_id=901""")
    import scheduler
    from test_phase_c import FakePG
    rows = [(901,'Synthetic','Synthetic','Worker',datetime(2026,1,1,9),'Entry','Test'),
            (901,'Synthetic','Synthetic','Worker',datetime(2026,1,1,17),'Exit','Test')]
    monkeypatch.setattr(HikCentralSync,'get_pg_connection',lambda self: FakePG(rows))
    assert run(scheduler.hikcentral_job,key='hikcentral_sync') == 'succeeded'
    before = jobs('SELECT * FROM attendance',rows=True)
    assert len(before) == 1
    assert run(scheduler.hikcentral_job,due=DUE+timedelta(minutes=30),key='hikcentral_sync') == 'succeeded'
    assert jobs('SELECT * FROM attendance',rows=True) == before


def test_hikcentral_writes_rollback_with_failed_completion(jobs, monkeypatch):
    jobs("""INSERT INTO tenant_integration_mappings
         (tenant_id,integration_id,entity_type,external_id,local_entity_id)
         SELECT 1,id,'employee','901',901 FROM tenant_integrations WHERE tenant_id=1
         ON DUPLICATE KEY UPDATE local_entity_id=901""")
    import scheduler
    from test_phase_c import FakePG
    monkeypatch.setattr(HikCentralSync,'get_pg_connection',lambda self:
                        FakePG([(901,'Synthetic','Synthetic','Worker',datetime(2026,1,1,9),'Entry','Test')]))
    def handler(conn, tenant, due):
        assert scheduler.hikcentral_job(conn,tenant,due) == 'succeeded'
        raise RuntimeError('after sync')
    assert run(handler,key='hikcentral_sync') == 'retryable'
    assert jobs('SELECT * FROM attendance',rows=True) == []


def test_busy_distinct_occurrence_stays_pending(jobs):
    entered, release = Event(), Event()
    def handler(*args):
        entered.set()
        assert release.wait(10)
        return 'succeeded'
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(run,handler)
        try:
            assert entered.wait(10)
            assert run(due=DUE+timedelta(minutes=30)) == 'busy'
        finally:
            release.set()
        assert first.result(timeout=10) == 'succeeded'
    runner.recover_due({'test_job':good})
    assert [r['status'] for r in jobs('SELECT status FROM scheduled_job_runs',rows=True)] == ['succeeded','succeeded']


def test_interrupted_last_attempt_is_terminal(jobs):
    assert run(bad) == 'retryable'
    jobs("UPDATE scheduled_job_runs SET attempt=3,status='running',next_attempt_at=NULL")
    jobs("UPDATE scheduled_job_attempts SET attempt=3,status='running'")
    runner.recover_due({'test_job':good})
    assert run() == 'failed'
    assert jobs('SELECT error_summary FROM scheduled_job_runs',rows=True)[0]['error_summary'] == 'attempt_limit'


def test_inactive_tenant_is_skipped(jobs):
    import scheduler
    due_request(jobs)
    jobs("UPDATE tenants SET status='INACTIVE' WHERE id=1")
    assert scheduler.active_tenants() == [2]
    assert run(scheduler.resignation_job,key='resignation_daily') == 'skipped'
    assert jobs('SELECT status FROM employees WHERE id=901',rows=True)[0]['status'] == 'Active'


def test_whatsapp_wrapper_skips_without_private_reads_or_network(jobs, monkeypatch):
    import scheduler
    from services import attendance_report_service
    monkeypatch.setattr(attendance_report_service,'build_daily_attendance_report',lambda *a: pytest.fail('private data read'))
    # Global no_external_io fixture fails all outbound requests, SMTP and PostgreSQL.
    assert scheduler.auto_send_attendance_report() == ['skipped','skipped']
    rows = jobs('SELECT status,error_summary FROM scheduled_job_runs',rows=True)
    assert len(rows) == 2
    assert all(row == {'status':'skipped','error_summary':'outbound_ownership_unproven'} for row in rows)


def test_registration_once_per_instance():
    from apscheduler.schedulers.background import BackgroundScheduler
    import scheduler
    for instance in (BackgroundScheduler(), BackgroundScheduler()):
        scheduler.register_jobs(instance)
        scheduler.register_jobs(instance)
        assert [job.id for job in instance.get_jobs()] == ['people_durable_jobs']


def test_legacy_wrappers_use_central_registration(jobs, monkeypatch):
    import app
    import scheduler
    calls = []
    monkeypatch.setattr(scheduler,'dispatch',lambda key: calls.append(key))
    app.auto_sync()
    app.auto_send_attendance_report()
    app.auto_process_all_resignations()
    assert calls == ['hikcentral_sync','whatsapp_daily','resignation_daily']


def test_wake_failure_is_contained(monkeypatch, caplog):
    import scheduler
    def fail(*a):
        raise RuntimeError('synthetic-secret')
    monkeypatch.setattr(scheduler,'recover_due',fail)
    monkeypatch.setattr(scheduler,'dispatch',fail)
    scheduler.wake()
    assert 'synthetic-secret' not in caplog.text
    assert 'unavailable' in caplog.text


def test_startup_failure_is_explicit(monkeypatch, caplog):
    import scheduler
    monkeypatch.setattr(scheduler,'BlockingScheduler',lambda **kw: (_ for _ in ()).throw(RuntimeError('secret')))
    with pytest.raises(SystemExit) as error:
        scheduler.main()
    assert error.value.code == 1
    assert 'secret' not in caplog.text


def test_occurrence_alignment_across_wakeups():
    import scheduler
    now = datetime(2026,1,1,12,1,tzinfo=timezone.utc)
    for key in scheduler.HANDLERS:
        assert scheduler.scheduled_occurrence(key,now) == scheduler.scheduled_occurrence(key,now+timedelta(seconds=30))


def test_fresh_migration_rerun_and_nonroot_owner(database):
    from migrations.runner import run_migrations
    conn = database()
    cur = conn.cursor()
    cur.execute('SELECT CURRENT_USER()')
    assert cur.fetchone()[0].startswith('phase_f1_owner@')
    cur.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    before = cur.fetchall()
    assert '006_phase_f1_job_runs' in [version for version, _ in before]
    run_migrations(conn)
    cur.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version')
    assert cur.fetchall() == before
    import app
    assert app.app.test_client().get('/api/health').status_code == 200
    cur.close()
    conn.close()


def test_phase_e_upgrade_preserves_existing_data(database):
    # Recreate only the new F1 tables on the otherwise complete Phase E schema.
    from migrations.runner import run_migrations
    conn = database()
    cur = conn.cursor()
    cur.execute('DROP TABLE scheduled_job_attempts')
    cur.execute('DROP TABLE scheduled_job_runs')
    cur.execute("DELETE FROM schema_migrations WHERE version='006_phase_f1_job_runs'")
    cur.execute("INSERT INTO employees(tenant_id,employee_number,first_name,last_name,email) VALUES (1,99,'Upgrade','Marker','upgrade-f1@example.invalid')")
    employee = cur.lastrowid
    conn.commit()
    run_migrations(conn)
    cur.execute('SELECT first_name FROM employees WHERE id=%s',(employee,))
    assert cur.fetchone()[0] == 'Upgrade'
    run_migrations(conn)
    import app
    assert app.app.test_client().get('/api/health').status_code == 200
    cur.close()
    conn.close()
