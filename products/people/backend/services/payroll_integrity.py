"""Exact-money payroll lifecycle and settlement invariants."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import datetime
import re


class PayrollError(Exception):
    def __init__(self, code, status=400):
        self.code,self.status=code,status
        super().__init__(code)


MONEY = Decimal('0.01')
MONTH = re.compile(r'\d{4}-(0[1-9]|1[0-2])')
DAY = re.compile(r'\d{4}-\d{2}-\d{2}')


def dict_cursor(conn):
    try:
        return conn.cursor(dictionary=True)
    except TypeError:
        return conn.cursor()


def money(value, allow_negative=False):
    if isinstance(value,bool):
        raise PayrollError('INVALID_AMOUNT')
    try:
        result=Decimal(str(value)).quantize(MONEY,rounding=ROUND_HALF_UP)
    except (InvalidOperation,ValueError,TypeError):
        raise PayrollError('INVALID_AMOUNT') from None
    if not result.is_finite() or (result < 0 and not allow_negative):
        raise PayrollError('INVALID_AMOUNT')
    return result


def month(value):
    if not isinstance(value,str) or not MONTH.fullmatch(value):
        raise PayrollError('INVALID_PERIOD')
    return value


def payment_day(value,today=None):
    """Validate the settlement date an administrator recorded.

    The date is entered by hand, so it is validated as a real calendar day and
    never allowed to sit in the future: an unearned settlement date would make
    the payroll ledger show money that has not left the account yet.
    """
    if not isinstance(value,str) or not DAY.fullmatch(value):
        raise PayrollError('INVALID_PAYMENT_DATE')
    try:
        day=datetime.date.fromisoformat(value)
    except ValueError:
        raise PayrollError('INVALID_PAYMENT_DATE') from None
    if day > (today or datetime.date.today()):
        raise PayrollError('INVALID_PAYMENT_DATE')
    return day


def settlement_moment(now,value,today=None):
    """Return the settlement timestamp for a chosen calendar day."""
    if value is None:
        return now
    return datetime.datetime.combine(payment_day(value,today),now.time())


def totals(basic,hra,allowances,pf,tds):
    values=[money(value) for value in (basic,hra,allowances,pf,tds)]
    deductions=(values[3]+values[4]).quantize(MONEY)
    net=(values[0]+values[1]+values[2]-deductions).quantize(MONEY)
    if net < 0:
        raise PayrollError('INVALID_NET_AMOUNT')
    return (*values,deductions,net)


def payroll(conn, tenant_id, payroll_id, lock=False):
    cursor=dict_cursor(conn)
    try:
        cursor.execute('SELECT * FROM payroll WHERE id=%s AND tenant_id=%s'+(' FOR UPDATE' if lock else ''),(payroll_id,tenant_id))
        row=cursor.fetchone()
        if not row:
            raise PayrollError('NOT_FOUND',404)
        return row
    finally:
        cursor.close()


def generate(conn,tenant_id,period):
    period=month(period)
    cursor=dict_cursor(conn)
    count=0
    try:
        cursor.execute("""SELECT e.id,e.basic_salary,e.hra,e.allowances,e.pf_deduction,e.tds
                          FROM employees e LEFT JOIN users u ON u.employee_id=e.id
                          WHERE e.tenant_id=%s AND e.status='Active'
                          AND (COALESCE(e.basic_salary,0) + COALESCE(e.hra,0) + COALESCE(e.allowances,0)) > 0
                          AND (u.role IS NULL OR u.role NOT IN ('Admin','Administrator'))""",(tenant_id,))
        for employee in cursor.fetchall():
            values=totals(employee['basic_salary'] or 0,employee['hra'] or 0,employee['allowances'] or 0,
                          employee['pf_deduction'] or 0,employee['tds'] or 0)
            cursor.execute("""INSERT IGNORE INTO payroll
                           (tenant_id,employee_id,month,basic_salary,hra,allowances,pf_deduction,tds,deductions,net_salary,status)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Pending')""",
                           (tenant_id,employee['id'],period,*values))
            count += cursor.rowcount
        return count
    finally:
        cursor.close()


def update_draft(conn,tenant_id,payroll_id,data):
    row=payroll(conn,tenant_id,payroll_id,True)
    if row['status'] not in ('Pending','Paid'):
        raise PayrollError('PAYROLL_IMMUTABLE',409)
    allowed={'basic_salary','hra','allowances','pf_deduction','tds','allowance_type','allowance_reason'}
    if not isinstance(data,dict) or set(data)-allowed:
        raise PayrollError('INVALID_PAYROLL')
    values=totals(*(data.get(key,row[key]) for key in ('basic_salary','hra','allowances','pf_deduction','tds')))
    allowance_type=str(data.get('allowance_type',row.get('allowance_type')) or '').strip()[:100] or None
    reason=str(data.get('allowance_reason',row.get('allowance_reason')) or '').strip()[:500] or None
    if values[2]>0 and (not allowance_type or not reason):
        raise PayrollError('ALLOWANCE_REASON_REQUIRED')
    cursor=conn.cursor()
    try:
        cursor.execute("""UPDATE payroll SET basic_salary=%s,hra=%s,allowances=%s,pf_deduction=%s,tds=%s,
                       deductions=%s,net_salary=%s,allowance_type=%s,allowance_reason=%s,
                       allowance_manually_updated=%s WHERE id=%s AND tenant_id=%s AND status=%s""",
                       (*values,allowance_type,reason,bool(allowance_type or reason),payroll_id,tenant_id,row['status']))
        if cursor.rowcount!=1:
            raise PayrollError('PAYROLL_IMMUTABLE',409)
        net=values[-1]
        if row['status']=='Paid':
            net=payable(conn,tenant_id,payroll_id)
            cursor.execute("""UPDATE payments SET basic_salary=%s,bonus=%s,deductions=%s,net_salary=%s
                           WHERE tenant_id=%s AND payroll_id=%s""",
                           (values[0],values[1]+values[2],values[5],net,tenant_id,payroll_id))
        return net
    finally:
        cursor.close()


def payable(conn,tenant_id,payroll_id):
    row=payroll(conn,tenant_id,payroll_id)
    cursor=conn.cursor()
    try:
        cursor.execute("""SELECT COALESCE(SUM(CASE adjustment_type WHEN 'CREDIT' THEN amount ELSE -amount END),0) AS adjustment_total
                          FROM payroll_adjustments WHERE tenant_id=%s AND payroll_id=%s""",(tenant_id,payroll_id))
        adjustment=cursor.fetchone()
        value=money(row['net_salary'],True)+money(adjustment['adjustment_total'] if isinstance(adjustment,dict) else adjustment[0],True)
        if value<0:
            raise PayrollError('INVALID_PAYABLE',409)
        return value.quantize(MONEY)
    finally:
        cursor.close()


def finalize(conn,tenant_id,payroll_id,actor,now):
    row=payroll(conn,tenant_id,payroll_id,True)
    if row['status'] in ('Finalized','Paid'):
        return row
    if row['status']!='Pending':
        raise PayrollError('INVALID_PAYROLL_TRANSITION',409)
    cursor=conn.cursor()
    try:
        cursor.execute("UPDATE payroll SET status='Finalized',finalized_at=%s,finalized_by=%s WHERE id=%s AND tenant_id=%s AND status='Pending'",(now,actor,payroll_id,tenant_id))
        return payroll(conn,tenant_id,payroll_id)
    finally:
        cursor.close()


def adjust(conn,tenant_id,payroll_id,actor,kind,amount,reason):
    row=payroll(conn,tenant_id,payroll_id,True)
    if row['status']!='Finalized':
        raise PayrollError('ADJUSTMENT_NOT_ALLOWED',409)
    if kind not in ('CREDIT','DEBIT') or not isinstance(reason,str) or not reason.strip() or len(reason.strip())>500:
        raise PayrollError('INVALID_ADJUSTMENT')
    amount=money(amount)
    if amount<=0:
        raise PayrollError('INVALID_AMOUNT')
    cursor=conn.cursor()
    try:
        cursor.execute("""INSERT INTO payroll_adjustments(tenant_id,payroll_id,adjustment_type,amount,reason,created_by)
                          VALUES (%s,%s,%s,%s,%s,%s)""",(tenant_id,payroll_id,kind,amount,reason.strip(),actor))
        identifier=cursor.lastrowid
        payable(conn,tenant_id,payroll_id)
        return identifier
    finally:
        cursor.close()


def settle(conn,tenant_id,payroll_id,actor,now):
    row=payroll(conn,tenant_id,payroll_id,True)
    if row['status']=='Paid':
        cursor=dict_cursor(conn)
        try:
            cursor.execute('SELECT * FROM payments WHERE tenant_id=%s AND payroll_id=%s',(tenant_id,payroll_id))
            return cursor.fetchone(),False
        finally: cursor.close()
    if row['status']=='Pending':
        row=finalize(conn,tenant_id,payroll_id,actor,now)
    if row['status']!='Finalized':
        raise PayrollError('PAYROLL_NOT_SETTLEABLE',409)
    amount=payable(conn,tenant_id,payroll_id)
    cursor=dict_cursor(conn)
    try:
        cursor.execute("""INSERT INTO payments(tenant_id,employee_id,month,basic_salary,bonus,deductions,net_salary,status,
                          payroll_id,settled_at,settled_by,legacy_unlinked)
                          VALUES (%s,%s,%s,%s,0,0,%s,'Paid',%s,%s,%s,0)""",
                       (tenant_id,row['employee_id'],row['month'],row['basic_salary'],amount,payroll_id,now,actor))
        payment_id=cursor.lastrowid
        cursor.execute("UPDATE payroll SET status='Paid',payment_date=%s WHERE id=%s AND tenant_id=%s AND status='Finalized'",(now.date() if hasattr(now,'date') else now,payroll_id,tenant_id))
        cursor.execute('SELECT * FROM payments WHERE id=%s',(payment_id,))
        return cursor.fetchone(),True
    finally:
        cursor.close()


def reschedule(conn,tenant_id,payroll_id,actor,day):
    """Correct the recorded settlement date of an already paid payroll record.

    Only money that has already been settled can be re-dated, and the correction
    is mirrored onto the payments ledger row so both records keep telling the
    same story about when the employee was actually paid.
    """
    row=payroll(conn,tenant_id,payroll_id,True)
    if row['status']!='Paid':
        raise PayrollError('PAYROLL_NOT_PAID',409)
    cursor=conn.cursor()
    try:
        cursor.execute('UPDATE payroll SET payment_date=%s WHERE id=%s AND tenant_id=%s AND status=%s',(day,payroll_id,tenant_id,'Paid'))
        if not cursor.rowcount:
            raise PayrollError('PAYROLL_NOT_PAID',409)
        cursor.execute('UPDATE payments SET settled_at=%s WHERE tenant_id=%s AND payroll_id=%s',
                       (datetime.datetime.combine(day,datetime.time()),tenant_id,payroll_id))
        return day.isoformat()
    finally:
        cursor.close()
