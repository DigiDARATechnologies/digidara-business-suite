"""G1 payroll and leave integrity on disposable MySQL."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
import importlib

import mysql.connector
import pytest

from test_phase_a import state
from test_phase_e import schema_connection
from services import payroll_integrity as payroll
from services.leave_integrity import LeaveError,duration
from db import get_db_connection


@pytest.mark.parametrize('value,expected',[(0,'0.00'),('1.005','1.01'),('1.004','1.00'),(Decimal('10.10'),'10.10')])
def test_money_exact_rounding(value,expected):
    assert str(payroll.money(value))==expected


@pytest.mark.parametrize('value',[True,False,None,'','NaN','Infinity','-1',-0.01,[],{}])
def test_money_rejects_invalid(value):
    with pytest.raises(payroll.PayrollError): payroll.money(value)


@pytest.mark.parametrize('value', ['2026-01','1999-12'])
def test_period_valid(value): assert payroll.month(value)==value


@pytest.mark.parametrize('value',[None,True,'2026-1','2026-13','01-2026','2026-00','2026-01x'])
def test_period_invalid(value):
    with pytest.raises(payroll.PayrollError): payroll.month(value)


@pytest.mark.parametrize('value,expected',[(0.5,'0.5'),('0.50','0.50'),(1,'1'),(2,'2'),(1.5,'1.5')])
def test_leave_duration_exact(value,expected): assert str(duration(value))==expected


@pytest.mark.parametrize('value',[True,False,0,-1,0.25,0.75,'NaN','Infinity',None,''])
def test_leave_duration_invalid(value):
    with pytest.raises(LeaveError): duration(value)


def payroll_row(state,employee=101,month='2026-10'):
    state['sql']("""INSERT INTO payroll(tenant_id,employee_id,month,basic_salary,hra,allowances,pf_deduction,tds,deductions,net_salary,status)
                  VALUES (1,%s,%s,1000.005,100,50,20,10,30,1120.01,'Pending')""",(employee,month))
    return state['sql']('SELECT id FROM payroll WHERE tenant_id=1 AND employee_id=%s AND month=%s',(employee,month),True)[0]['id']


def test_generate_is_idempotent_and_decimal(state):
    response=state['call']('POST','/api/admin/payroll/generate',3,json={'month':'2026-10'})
    assert response.status_code==200
    again=state['call']('POST','/api/admin/payroll/generate',3,json={'month':'2026-10'})
    assert again.json['count']==0
    rows=state['sql']("SELECT month,status FROM payroll WHERE tenant_id=1 AND month='2026-10'",rows=True)
    assert rows and all(row['status']=='Pending' for row in rows)


def test_duplicate_period_database_constraint(state):
    payroll_row(state)
    with pytest.raises(mysql.connector.IntegrityError): payroll_row(state)


def test_draft_update_exact_and_negative_rejected(state):
    identifier=payroll_row(state)
    response=state['call']('PATCH',f'/api/admin/payroll/{identifier}/set-salary',3,json={
        'basic_salary':'1000.005','hra':'100.004','allowances':0,'pf_deduction':'20.005','tds':0})
    assert response.status_code==200 and response.json['data']['net_salary']==1080.0
    assert state['call']('PATCH',f'/api/admin/payroll/{identifier}/set-salary',3,json={'basic_salary':-1}).status_code==400


def test_finalize_idempotent_and_immutable(state):
    identifier=payroll_row(state)
    path=f'/api/admin/payroll/{identifier}/finalize'
    assert state['call']('POST',path,3).json['data']['status']=='Finalized'
    assert state['call']('POST',path,3).json['data']['status']=='Finalized'
    assert state['call']('PATCH',f'/api/admin/payroll/{identifier}/set-salary',3,json={'basic_salary':99}).status_code==409


def test_adjustment_history_and_paid_policy(state):
    identifier=payroll_row(state)
    state['call']('POST',f'/api/admin/payroll/{identifier}/finalize',3)
    path=f'/api/admin/payroll/{identifier}/adjustments'
    assert state['call']('POST',path,3,json={'adjustment_type':'CREDIT','amount':'10.005','reason':'Correction'}).status_code==201
    assert state['call']('POST',path,3,json={'adjustment_type':'DEBIT','amount':'5','reason':'Correction'}).status_code==201
    rows=state['call']('GET',path,3).json['data']
    assert [row['amount'] for row in rows]==[10.01,5.0]
    state['call']('PUT',f'/api/admin/payroll/process/{identifier}',3)
    assert state['call']('POST',path,3,json={'adjustment_type':'CREDIT','amount':1,'reason':'Late'}).status_code==409


def test_paid_salary_correction_updates_payroll_and_payment_ledger(state):
    identifier=payroll_row(state)
    state['call']('PUT',f'/api/admin/payroll/process/{identifier}',3)

    response=state['call']('PATCH',f'/api/admin/payroll/{identifier}/set-salary',3,json={
        'basic_salary':14000,
        'hra':0,
        'allowances':2000,
        'pf_deduction':0,
        'tds':0,
        'allowance_type':'Performance Bonus',
        'allowance_reason':'September Month',
    })

    assert response.status_code==200
    assert response.json['data']['net_salary']==16000.0
    payroll=state['sql']('SELECT basic_salary,allowances,net_salary,status FROM payroll WHERE id=%s',(identifier,),True)[0]
    payment=state['sql']('SELECT basic_salary,bonus,deductions,net_salary FROM payments WHERE payroll_id=%s',(identifier,),True)[0]
    assert payroll=={'basic_salary':14000,'allowances':2000,'net_salary':16000,'status':'Paid'}
    assert payment=={'basic_salary':14000,'bonus':2000,'deductions':0,'net_salary':16000}


@pytest.mark.parametrize('body',[{}, {'adjustment_type':'CREDIT','amount':0,'reason':'x'},
 {'adjustment_type':'CREDIT','amount':1,'reason':''},{'adjustment_type':'OTHER','amount':1,'reason':'x'}])
def test_adjustment_validation(state,body):
    identifier=payroll_row(state); state['call']('POST',f'/api/admin/payroll/{identifier}/finalize',3)
    assert state['call']('POST',f'/api/admin/payroll/{identifier}/adjustments',3,json=body).status_code in (400,409)


def test_settlement_idempotent_and_amount_authoritative(state):
    identifier=payroll_row(state)
    state['call']('POST',f'/api/admin/payroll/{identifier}/finalize',3)
    state['call']('POST',f'/api/admin/payroll/{identifier}/adjustments',3,json={'adjustment_type':'CREDIT','amount':'10','reason':'Correction'})
    first=state['call']('POST','/api/payments/',3,json={'payroll_id':identifier,'net_salary':1})
    second=state['call']('POST','/api/payments/',3,json={'payroll_id':identifier})
    assert first.json['created'] is True and second.json['created'] is False
    row=state['sql']('SELECT payroll_id,net_salary,legacy_unlinked,status FROM payments',rows=True)[0]
    assert row=={'payroll_id':identifier,'net_salary':Decimal('1130.01'),'legacy_unlinked':0,'status':'Paid'}


def test_concurrent_settlement_creates_one_payment(state):
    identifier=payroll_row(state)
    def worker():
        conn=get_db_connection()
        try:
            result=payroll.settle(conn,1,identifier,3,datetime.now())
            conn.commit(); return result[1]
        finally: conn.close()
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda _:worker(),range(2)))
    assert sorted(results)==[False,True]
    assert state['sql']('SELECT COUNT(*) n FROM payments WHERE payroll_id=%s',(identifier,),True)[0]['n']==1


def test_foreign_payroll_settlement_adjustment_and_read_hidden(state):
    identifier=payroll_row(state)
    assert state['call']('POST','/api/payments/',4,json={'payroll_id':identifier}).status_code==404
    assert state['call']('POST',f'/api/admin/payroll/{identifier}/adjustments',4,json={'adjustment_type':'CREDIT','amount':1,'reason':'x'}).status_code==404
    assert state['call']('GET',f'/api/admin/payroll/{identifier}/adjustments',4).status_code==404


@pytest.mark.parametrize('uid',[1,2])
def test_payroll_administration_rbac(state,uid):
    identifier=payroll_row(state)
    assert state['call']('POST',f'/api/admin/payroll/{identifier}/finalize',uid).status_code==403
    assert state['call']('POST','/api/payments/',uid,json={'payroll_id':identifier}).status_code==403


def leave_body(total=0.5,start='2026-10-06',end='2026-10-06',**extra):
    return {'leave_type':'Casual','start_date':start,'end_date':end,'total_days':total,
            'reason':'Synthetic','contact_number':'0000000000',**extra}


def test_half_day_persists_and_serializes_exactly(state):
    response=state['call']('POST','/api/leave/apply',1,json=leave_body())
    assert response.status_code==200
    assert state['sql']('SELECT total_days FROM leave_requests',rows=True)[0]['total_days']==Decimal('0.50')
    history=state['call']('GET','/api/leave/history/101',1).json['data']
    assert float(history[0]['total_days'])==0.5


@pytest.mark.parametrize('total,start,end,status',[(1,'2026-10-06','2026-10-06',200),(2,'2026-10-06','2026-10-07',200),
 (0.5,'2026-10-06','2026-10-07',400),(1.5,'2026-10-06','2026-10-07',400),(0.25,'2026-10-06','2026-10-06',400)])
def test_leave_duration_matches_dates(state,total,start,end,status):
    assert state['call']('POST','/api/leave/apply',1,json=leave_body(total,start,end)).status_code==status


def test_leave_overlap_and_other_employee_independence(state):
    assert state['call']('POST','/api/leave/apply',1,json=leave_body()).status_code==200
    assert state['call']('POST','/api/leave/apply',1,json=leave_body(1)).status_code==409
    assert state['call']('POST','/api/leave/apply',2,json=leave_body(1,employee_id=102)).status_code==200


def test_concurrent_leave_overlap_creates_one_request(state):
    def worker(): return state['call']('POST','/api/leave/apply',1,json=leave_body()).status_code
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda _:worker(),range(2)))
    assert sorted(results)==[200,409]
    assert state['sql']('SELECT COUNT(*) n FROM leave_requests',rows=True)[0]['n']==1


def test_leave_approval_and_cancellation_idempotent(state):
    leave_id=state['call']('POST','/api/leave/apply',1,json=leave_body()).json['leave_request_id']
    path=f'/api/approvals/leave/{leave_id}'
    assert state['call']('PUT',path,2,json={'status':'Approved'}).json['changed'] is True
    assert state['call']('PUT',path,2,json={'status':'Approved'}).json['changed'] is False
    cancel=f'/api/leave/cancel/{leave_id}'
    assert state['call']('DELETE',cancel,1).json['changed'] is True
    assert state['call']('DELETE',cancel,1).json['changed'] is False
    assert state['sql']('SELECT status FROM leave_requests',rows=True)==[{'status':'Cancelled'}]


def test_rejected_leave_does_not_block_new_request(state):
    leave_id=state['call']('POST','/api/leave/apply',1,json=leave_body()).json['leave_request_id']
    state['call']('PUT',f'/api/approvals/leave/{leave_id}',2,json={'status':'Rejected'})
    assert state['call']('POST','/api/leave/apply',1,json=leave_body()).status_code==200


def test_foreign_leave_hidden(state):
    leave_id=state['sql']("INSERT INTO leave_requests(tenant_id,employee_id,start_date,end_date,total_days) VALUES (2,201,'2026-10-06','2026-10-06',0.5)")
    assert state['call']('PUT',f'/api/approvals/leave/{leave_id}',2,json={'status':'Approved'}).status_code==404
    assert state['call']('DELETE',f'/api/leave/cancel/{leave_id}',1).status_code==404


def test_migration_f4_upgrade_rerun_preserves_data(schema_connection):
    from migrations.runner import _versions,run_migrations
    conn=schema_connection; cursor=conn.cursor()
    cursor.execute('CREATE TABLE schema_migrations(version VARCHAR(255) PRIMARY KEY,applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
    for version,module in _versions():
        if version.startswith('010'): break
        module.upgrade(conn); cursor.execute('INSERT INTO schema_migrations(version) VALUES (%s)',(version,)); conn.commit()
    cursor.execute("INSERT INTO employees(id,tenant_id,first_name,last_name,email) VALUES (901,1,'G1','History','g1-history@example.invalid')")
    cursor.execute("INSERT INTO leave_requests(tenant_id,employee_id,start_date,end_date,total_days) VALUES (1,901,'2026-01-01','2026-01-01',1)")
    cursor.execute("INSERT INTO payments(tenant_id,employee_id,month,net_salary) VALUES (1,901,'2026-01',10)")
    conn.commit(); run_migrations(conn)
    cursor.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version'); before=cursor.fetchall()
    assert before[-1][0]=='017_google_company_signup'
    run_migrations(conn); importlib.import_module('migrations.versions.010_phase_g1_payroll_leave_integrity').upgrade(conn); conn.commit()
    cursor.execute('SELECT version,applied_at FROM schema_migrations ORDER BY version'); assert cursor.fetchall()==before
    cursor.execute('SELECT total_days FROM leave_requests'); assert cursor.fetchone()[0]==Decimal('1.00')
    cursor.execute('SELECT payroll_id,legacy_unlinked FROM payments'); assert cursor.fetchone()==(None,1)
    cursor.close()
