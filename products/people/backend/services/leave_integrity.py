"""Exact leave durations and serialized overlap/state changes."""
from decimal import Decimal,InvalidOperation


class LeaveError(Exception):
    def __init__(self,code,status=400): self.code,self.status=code,status; super().__init__(code)


def duration(value):
    if isinstance(value,bool): raise LeaveError('INVALID_DURATION')
    try: result=Decimal(str(value))
    except (InvalidOperation,ValueError,TypeError): raise LeaveError('INVALID_DURATION') from None
    if not result.is_finite() or result<=0 or result*2 != (result*2).to_integral_value():
        raise LeaveError('INVALID_DURATION')
    return result


def ensure_no_overlap(cursor,tenant_id,employee_id,start,end,exclude=None):
    query="""SELECT id FROM leave_requests WHERE tenant_id=%s AND employee_id=%s
             AND status IN ('Pending','Approved') AND start_date<=%s AND end_date>=%s"""
    args=[tenant_id,employee_id,end,start]
    if exclude is not None: query+=' AND id<>%s'; args.append(exclude)
    query+=' LIMIT 1'
    cursor.execute(query,args)
    if cursor.fetchone(): raise LeaveError('LEAVE_OVERLAP',409)


def transition(conn,tenant_id,leave_id,target,remark='',actor_user_id=None):
    """Serialized leave state change with authoritative actor/timestamp tracking.

    ``actor_user_id`` is the acting user's id and is recorded on approve
    (approved_at/approved_by) and reject (rejected_at/approved_by). Cancel
    preserves any existing decision timestamps for history.
    """
    cursor=conn.cursor(dictionary=True)
    try:
        cursor.execute('SELECT * FROM leave_requests WHERE id=%s AND tenant_id=%s FOR UPDATE',(leave_id,tenant_id))
        row=cursor.fetchone()
        if not row: raise LeaveError('NOT_FOUND',404)
        current=row['status']
        if current==target: return False
        legal={'Pending':{'Approved','Rejected','Cancelled'},'Approved':{'Cancelled'},'Rejected':set(),'Cancelled':set()}
        if target not in legal.get(current,set()): raise LeaveError('INVALID_LEAVE_TRANSITION',409)
        if target=='Approved': ensure_no_overlap(cursor,tenant_id,row['employee_id'],row['start_date'],row['end_date'],leave_id)
        if target=='Approved':
            cursor.execute('UPDATE leave_requests SET status=%s,admin_remark=%s,approved_at=NOW(),approved_by=%s WHERE id=%s AND tenant_id=%s',(target,remark,actor_user_id,leave_id,tenant_id))
        elif target=='Rejected':
            cursor.execute('UPDATE leave_requests SET status=%s,admin_remark=%s,rejected_at=NOW(),approved_by=%s WHERE id=%s AND tenant_id=%s',(target,remark,actor_user_id,leave_id,tenant_id))
        else:
            cursor.execute('UPDATE leave_requests SET status=%s,admin_remark=%s WHERE id=%s AND tenant_id=%s',(target,remark,leave_id,tenant_id))
        return True
    finally: cursor.close()
