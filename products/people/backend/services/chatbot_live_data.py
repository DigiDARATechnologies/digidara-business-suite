"""Deterministic, tenant-scoped live HRMS answers. No generated SQL."""
import calendar
import os
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from company_holidays import get_company_holiday
from db import get_db_connection


def today_local():
    return datetime.now(ZoneInfo(os.environ.get("APP_TIMEZONE", "Asia/Kolkata"))).date()


def parse_period(text, today=None):
    today = today or today_local()
    value = text.lower()
    match = re.search(r"\b(" + "|".join(m.lower() for m in calendar.month_name[1:]) + r")(?:\s+(20\d{2}))?\b", value)
    if match:
        month = list(m.lower() for m in calendar.month_name).index(match.group(1)); year = int(match.group(2) or today.year)
        start = date(year, month, 1); end = date(year, month, calendar.monthrange(year, month)[1])
    elif "last month" in value:
        end = today.replace(day=1) - timedelta(days=1); start = end.replace(day=1)
    elif "last week" in value:
        end = today - timedelta(days=today.weekday() + 1); start = end - timedelta(days=6)
    elif "this week" in value:
        start = today - timedelta(days=today.weekday()); end = start + timedelta(days=6)
    elif "yesterday" in value:
        start = end = today - timedelta(days=1)
    elif "tomorrow" in value:
        start = end = today + timedelta(days=1)
    elif "today" in value:
        start = end = today
    else:
        start = today.replace(day=1); end = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
    return {"start": start, "end": end, "month": start.strftime("%Y-%m"), "label": start.strftime("%B %Y")}


def _money(value):
    return f"₹{float(value or 0):,.2f}"


def _names(rows):
    return "\n".join("• " + str(r.get("employee_name") or "").strip() + (f" [ID: {r['employee_id']}]" if r.get("employee_id") is not None else "") + (f" — {r['department']}" if r.get("department") else "") for r in rows)


def _unique_employees(rows):
    result = []
    seen = set()
    for row in rows:
        key = row.get("employee_id") if row.get("employee_id") is not None else row.get("employee_name")
        if key not in seen:
            seen.add(key); result.append(row)
    return result


def _query(sql, params, one=False):
    conn = get_db_connection(); cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchone() if one else cursor.fetchall()
    finally:
        cursor.close(); conn.close()


@dataclass(frozen=True)
class Intent:
    name: str
    domain: str
    permissions: tuple
    matcher: object
    handler: object


def _allowed(intent, can):
    return any(can(p) for p in intent.permissions)


def attendance(kind, text, tenant_id):
    period = parse_period(text); target = period["start"]
    if target == today_local() and get_company_holiday(target):
        holiday = get_company_holiday(target)
        return f"Today is a company holiday ({holiday['name']}), so nobody is counted as absent."
    base = """FROM employees e LEFT JOIN attendance a ON a.employee_id=e.id AND a.tenant_id=e.tenant_id AND a.date=%s LEFT JOIN leave_requests l ON l.employee_id=e.id AND l.tenant_id=e.tenant_id AND LOWER(TRIM(l.status))='approved' AND %s BETWEEN l.start_date AND l.end_date WHERE e.tenant_id=%s AND LOWER(TRIM(e.status))='active'"""
    params = (target, target, tenant_id)
    conditions = {
        "absent": " AND l.id IS NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late'))",
        "present": " AND LOWER(TRIM(a.status)) IN ('present','active','wfh','late')",
        "late": " AND LOWER(TRIM(a.status))='late'",
        "wfh": " AND LOWER(TRIM(a.status))='wfh'",
        "leave": " AND l.id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late'))",
    }
    if kind == "detailed":
        sections = []
        for state, heading in (("present", "Present"), ("absent", "Absent"), ("leave", "On leave")):
            state_params = params + ((target,) if state in ("absent", "leave") else ())
            rows = _query("SELECT DISTINCT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department " + base + conditions[state] + " ORDER BY employee_name LIMIT 50", state_params)
            sections.append(f"{heading} ({len(rows)}):\n" + (_names(rows) if rows else "• None"))
        return "Today's Detailed Attendance\n\n" + "\n\n".join(sections)
    if kind == "summary":
        row = _query("""SELECT COUNT(DISTINCT e.id) total, COUNT(DISTINCT CASE WHEN LOWER(TRIM(a.status)) IN ('present','active','wfh','late') THEN e.id END) present, COUNT(DISTINCT CASE WHEN LOWER(TRIM(a.status))='late' THEN e.id END) late, COUNT(DISTINCT CASE WHEN l.id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late')) THEN e.id END) on_leave, COUNT(DISTINCT CASE WHEN l.id IS NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late')) THEN e.id END) absent """ + base, (target,target)+params, True)
        return f"Today's Attendance Summary\n\nEmployees: {row['total']}\nPresent: {row['present']}\nAbsent: {row['absent']}\nLate: {row['late']}\nOn leave: {row['on_leave']}"
    query_params = params + ((target,) if kind in ("absent", "leave") else ())
    rows = _query("SELECT DISTINCT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department " + base + conditions[kind] + " ORDER BY employee_name LIMIT 50", query_params)
    noun = {"absent":"absent", "present":"present", "late":"late", "wfh":"working from home", "leave":"on leave"}[kind]
    if re.search(r"\b(how many|count)\b", text.lower()): return f"{len(rows)} employee{' is' if len(rows)==1 else 's are'} {noun} {('today' if target==today_local() else 'on '+target.isoformat())}."
    return (f"No employees are {noun} today." if not rows else f"{len(rows)} employee{' is' if len(rows)==1 else 's are'} {noun}:\n{_names(rows)}")


def _after_time(text):
    match = re.search(r"\bafter\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", text, re.I)
    if not match:
        return None
    hour = int(match.group(1)); minute = int(match.group(2) or 0); meridiem = (match.group(3) or "").lower()
    if minute > 59 or hour > (12 if meridiem else 23) or hour == 0 and meridiem:
        return None
    if meridiem == "pm" and hour != 12: hour += 12
    if meridiem == "am" and hour == 12: hour = 0
    return f"{hour:02d}:{minute:02d}:00"


def attendance_after(text, tenant_id):
    threshold = _after_time(text)
    if threshold is None:
        return "Please specify a valid time, for example 10 AM or 10:30 AM."
    period = parse_period(text); every_day = bool(re.search(r"\bevery\s*day\b", text, re.I))
    base = """SELECT ec.employee_id,DATE(ec.checkin_time) attendance_date,MIN(ec.checkin_time) first_checkin
              FROM employee_checkins ec WHERE ec.tenant_id=%s AND DATE(ec.checkin_time) BETWEEN %s AND %s
              GROUP BY ec.employee_id,DATE(ec.checkin_time)"""
    if every_day:
        rows = _query("""SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,
                                COUNT(*) recorded_days
                         FROM (""" + base + """) d JOIN employees e ON e.id=d.employee_id AND e.tenant_id=%s
                         GROUP BY e.id,e.first_name,e.last_name,e.department
                         HAVING SUM(TIME(d.first_checkin)>%s)=COUNT(*) ORDER BY employee_name LIMIT 50""",
                      (tenant_id,period['start'],period['end'],tenant_id,threshold))
        label = f"checked in after {threshold[:5]} on every day with a recorded check-in in {period['label']}"
    else:
        rows = _query("""SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,
                                COUNT(*) recorded_days
                         FROM (""" + base + """) d JOIN employees e ON e.id=d.employee_id AND e.tenant_id=%s
                         WHERE TIME(d.first_checkin)>%s GROUP BY e.id,e.first_name,e.last_name,e.department
                         ORDER BY employee_name LIMIT 50""",
                      (tenant_id,period['start'],period['end'],tenant_id,threshold))
        label = f"checked in after {threshold[:5]} during {period['label']}"
    if not rows: return f"No employees {label}."
    return f"{len(rows)} employee{'s' if len(rows)!=1 else ''} {label}:\n{_names(rows)}"


def employees(kind, text, tenant_id):
    if kind == "count":
        row=_query("SELECT COUNT(*) total FROM employees WHERE tenant_id=%s AND status!='Terminated'",(tenant_id,),True); return f"You have {row['total']} active/non-terminated employees."
    if kind == "departments":
        rows=_query("SELECT COALESCE(NULLIF(department,''),'Unassigned') department,COUNT(*) total FROM employees WHERE tenant_id=%s AND status!='Terminated' GROUP BY department ORDER BY total DESC",(tenant_id,)); return "Employees by department:\n"+"\n".join(f"• {r['department']}: {r['total']}" for r in rows)
    if kind == "joined":
        p=parse_period(text); rows=_query("SELECT CONCAT(first_name,' ',last_name) employee_name,department,joining_date FROM employees WHERE tenant_id=%s AND joining_date BETWEEN %s AND %s ORDER BY joining_date",(tenant_id,p['start'],p['end']));
        if re.search(r"\bhow many\b",text.lower()): return f"{len(rows)} employee{' joined' if len(rows)==1 else 's joined'} in {p['label']}."
        return (f"No employees joined in {p['label']}." if not rows else f"{len(rows)} employee{' joined' if len(rows)==1 else 's joined'} in {p['label']}:\n{_names(rows)}")
    status = "Active" if kind=="active" else "Inactive"
    rows=_query("SELECT CONCAT(first_name,' ',last_name) employee_name,department,designation FROM employees WHERE tenant_id=%s AND LOWER(status)=LOWER(%s) ORDER BY first_name,last_name LIMIT 50",(tenant_id,status))
    return (f"No {status.lower()} employees found." if not rows else f"{len(rows)} {status.lower()} employees:\n{_names(rows)}")


def employee_search(text, tenant_id):
    match=re.search(r"(?:find employee|details for)\s+(.+)$",text,re.I); name=(match.group(1).strip() if match else "")
    rows=_query("SELECT id,CONCAT(first_name,' ',last_name) employee_name,department,designation,status,joining_date FROM employees WHERE tenant_id=%s AND CONCAT(first_name,' ',last_name) LIKE %s ORDER BY first_name,last_name LIMIT 10",(tenant_id,f"%{name}%"))
    if not rows:return f"No employee matching “{name}” was found."
    if len(rows)>1:return f"I found {len(rows)} matching employees. Please specify an employee ID or department:\n{_names(rows)}"
    r=rows[0];return f"{r['employee_name']}\nDepartment: {r.get('department') or 'Not set'}\nDesignation: {r.get('designation') or 'Not set'}\nStatus: {r.get('status') or 'Not set'}\nJoined: {r.get('joining_date') or 'Not set'}"


def department_search(text, tenant_id):
    match=re.search(r"employees in\s+(.+)$",text,re.I); department=match.group(1).strip()
    rows=_query("SELECT CONCAT(first_name,' ',last_name) employee_name,department,designation FROM employees WHERE tenant_id=%s AND LOWER(department)=LOWER(%s) AND status!='Terminated' ORDER BY first_name,last_name LIMIT 50",(tenant_id,department))
    return (f"No employees were found in {department}." if not rows else f"{len(rows)} employees in {department}:\n{_names(rows)}")


def leave(kind,text,tenant_id):
    p=parse_period(text)
    if kind=="balance":return "A reliable leave-balance ledger is not available in the current schema. I can show approved or pending leave requests instead."
    status="Pending" if kind=="pending" else "Approved"
    if kind=="pending": clause="LOWER(TRIM(l.status))='pending'"; params=(tenant_id,)
    else: clause="LOWER(TRIM(l.status))='approved' AND l.start_date<=%s AND l.end_date>=%s"; params=(tenant_id,p['end'],p['start'])
    rows=_query("SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,l.leave_type,l.start_date,l.end_date,l.total_days,l.status FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id WHERE l.tenant_id=%s AND "+clause+" ORDER BY l.start_date,e.first_name LIMIT 50",params)
    if kind != "pending": rows = _unique_employees(rows)
    label="pending leave requests" if kind=="pending" else ("on leave today" if p['start']==p['end']==today_local() else f"on approved leave during {p['label']}")
    if re.search(r"\b(how many|count)\b",text.lower()):return f"There {'is' if len(rows)==1 else 'are'} {len(rows)} {label}."
    return (f"There are no {label}." if not rows else f"{len(rows)} employees/requests {label}:\n{_names(rows)}")


def payroll(text,tenant_id,kind="summary"):
    p=parse_period(text); month=p['month']
    if kind == "paid":
        rows=_query("""SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,
                              SUM(py.net_salary) net_salary
                       FROM payments py JOIN employees e ON e.id=py.employee_id AND e.tenant_id=py.tenant_id
                       WHERE py.tenant_id=%s AND py.month=%s AND LOWER(py.status)='paid'
                       GROUP BY e.id,e.first_name,e.last_name,e.department ORDER BY employee_name LIMIT 50""",(tenant_id,month))
        if not rows:return f"No employees were paid in {p['label']}."
        listing="\n".join(f"• {r['employee_name']} — {_money(r['net_salary'])}" for r in rows)
        return f"{len(rows)} employee{'s were' if len(rows)!=1 else ' was'} paid in {p['label']}:\n{listing}"
    if kind == "records":
        rows=_query("""SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,
                              p.net_salary,p.status
                       FROM payroll p JOIN employees e ON e.id=p.employee_id AND e.tenant_id=p.tenant_id
                       WHERE p.tenant_id=%s AND p.month=%s ORDER BY employee_name LIMIT 50""",(tenant_id,month))
        if not rows:return f"No employees have payroll records for {p['label']}."
        listing="\n".join(f"• {r['employee_name']} — {r['status']} — {_money(r['net_salary'])}" for r in rows)
        return f"{len(rows)} employee{'s have' if len(rows)!=1 else ' has'} payroll records for {p['label']}:\n{listing}"
    if kind == "pending" or ("pending" in text.lower() and re.search(r"\b(show|which|who)\b",text.lower())):
        rows=_query("SELECT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,p.net_salary FROM payroll p JOIN employees e ON e.id=p.employee_id AND e.tenant_id=p.tenant_id WHERE p.tenant_id=%s AND p.month=%s AND LOWER(p.status)='pending' ORDER BY e.first_name LIMIT 50",(tenant_id,month)); return (f"No payroll records are pending for {p['label']}." if not rows else f"{len(rows)} payroll records are pending for {p['label']}:\n{_names(rows)}")
    row=_query("SELECT COUNT(*) record_count,SUM(LOWER(status) IN ('generated','paid','finalized')) generated_count,SUM(LOWER(status)='pending') pending_count,COALESCE(SUM(basic_salary+hra+allowances),0) gross,COALESCE(SUM(pf_deduction+tds+deductions),0) total_deductions,COALESCE(SUM(net_salary),0) net FROM payroll WHERE tenant_id=%s AND month=%s",(tenant_id,month),True)
    if not row or not row['record_count']:return f"No payroll records have been generated for {p['label']} yet."
    return f"{p['label']} Payroll Summary\n\nEmployees / records: {row['record_count']}\nGenerated / finalized: {int(row['generated_count'] or 0)}\nPending: {int(row['pending_count'] or 0)}\nGross payroll: {_money(row['gross'])}\nTotal deductions: {_money(row['total_deductions'])}\nNet payroll: {_money(row['net'])}"


def resignations(kind,text,tenant_id):
    p=parse_period(text)
    if kind=="notice": clause="LOWER(r.status)='approved' AND r.notice_period_end_date>=CURDATE()"; params=(tenant_id,)
    elif kind=="month": clause="r.applied_date BETWEEN %s AND %s"; params=(tenant_id,p['start'],p['end'])
    else: clause="LOWER(r.status)='pending'"; params=(tenant_id,)
    rows=_query("SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,r.status,r.applied_date,r.notice_period_end_date FROM resignation_requests r JOIN employees e ON e.id=r.employee_id AND e.tenant_id=r.tenant_id WHERE r.tenant_id=%s AND "+clause+" ORDER BY r.applied_date DESC,r.id DESC LIMIT 50",params)
    if kind == "month": rows = _unique_employees(rows)
    label="serving notice" if kind=="notice" else "resignations"
    if re.search(r"\bhow many\b",text.lower()):return f"There are {len(rows)} {label}."
    return (f"No {label} found." if not rows else f"{len(rows)} {label}:\n{_names(rows)}")


def policy(text, tenant_id):
    """Return only published tenant policy content; never delegate policy facts to an LLM."""
    terms = [term for term in re.findall(r"[a-z0-9]{3,}", text.lower()) if term not in {"what", "does", "our", "the", "company", "policy", "show", "about", "with", "from"}]
    rows = _query("SELECT id,title,content FROM company_policies WHERE tenant_id=%s AND is_published=TRUE ORDER BY updated_at DESC,id DESC LIMIT 50", (tenant_id,))
    if not rows:
        return "No active company policies are currently available."
    matches = [row for row in rows if not terms or any(term in (str(row['title']) + ' ' + str(row['content'])).lower() for term in terms)]
    if not matches:
        topic = " ".join(terms[:4]) or "that topic"
        return f"I couldn't find an active company policy covering {topic}."
    row = matches[0]
    return f"{row['title']}\n\n{row['content']}"


def _company_policy_question(message):
    value = message.lower()
    if "best practice" in value or "common" in value or "general" in value:
        return False
    return bool(re.search(r"\b(our|company)\b.*\bpolic|\bpolic(?:y|ies)\b", value))


LIVE_DATA_INTENTS = [
 Intent("company_policy","policies",("policies.read",),_company_policy_question,policy),
 Intent("workforce_summary","dashboard",("reports.read",),lambda s:re.search(r"workforce summary|today.?s hr summary|what.?s happening today",s,re.I),None),
 Intent("attendance_after_time","attendance",("reports.read",),lambda s:re.search(r"\b(came|report(?:s|ed|ing)?|checked in|late)\b.*\bafter\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?\b",s,re.I),attendance_after),
 Intent("attendance_detailed","attendance",("reports.read",),lambda s:(re.search(r"show today.?s? attendance|show today attendance",s,re.I) or ("today" in s.lower() and "present" in s.lower() and "absent" in s.lower())),lambda s,t:attendance("detailed",s,t)),
 Intent("attendance_summary","attendance",("reports.read",),lambda s:re.search(r"(?:today.?s|attendance) (?:attendance )?summary|show today.?s attendance|^today.?s attendance$",s,re.I),lambda s,t:attendance("summary",s,t)),
 Intent("attendance_late","attendance",("reports.read",),lambda s:"late" in s.lower() and "today" in s.lower(),lambda s,t:attendance("late",s,t)),
 Intent("attendance_wfh","attendance",("reports.read",),lambda s:re.search(r"\b(wfh|work(?:ing)? from home|remote work)\b",s,re.I) and "today" in s.lower(),lambda s,t:attendance("wfh",s,t)),
 Intent("attendance_present","attendance",("reports.read",),lambda s:"present" in s.lower() and "today" in s.lower(),lambda s,t:attendance("present",s,t)),
 Intent("attendance_absent","attendance",("reports.read",),lambda s:("absent" in s.lower() or "not checked in" in s.lower()) and "today" in s.lower(),lambda s,t:attendance("absent",s,t)),
 Intent("employee_departments","employees",("employee.read","reports.read"),lambda s:"each department" in s.lower(),lambda s,t:employees("departments",s,t)),
 Intent("employee_department","employees",("employee.read",),lambda s:re.search(r"show employees in .+",s,re.I),department_search),
 Intent("employee_search","employees",("employee.read",),lambda s:re.search(r"(?:find employee|details for)\s+.+",s,re.I),employee_search),
 Intent("employee_joined","employees",("employee.read","reports.read"),lambda s:"joined" in s.lower(),lambda s,t:employees("joined",s,t)),
 Intent("employee_inactive","employees",("employee.read",),lambda s:"inactive employees" in s.lower(),lambda s,t:employees("inactive",s,t)),
 Intent("employee_active","employees",("employee.read",),lambda s:"active employees" in s.lower(),lambda s,t:employees("active",s,t)),
 Intent("employee_count","employees",("employee.read","reports.read"),lambda s:re.search(r"employee count|employee summary|how many employees do we have",s,re.I),lambda s,t:employees("count",s,t)),
 Intent("leave_balance","leave",("leave.approve","reports.read"),lambda s:"leave balance" in s.lower(),lambda s,t:leave("balance",s,t)),
 Intent("leave_pending","leave",("leave.approve",),lambda s:"pending leave" in s.lower(),lambda s,t:leave("pending",s,t)),
 Intent("leave_summary","leave",("leave.approve","reports.read"),lambda s:"leave summary" in s.lower(),lambda s,t:leave("approved",s,t)),
 Intent("leave_taken","leave",("leave.approve","reports.read"),lambda s:re.search(r"\b(?:who|which employees?|employees?)\b.*\b(?:take|takes|took|on)\s+leave\b",s,re.I),lambda s,t:leave("approved",s,t)),
 Intent("leave_approved","leave",("leave.approve","reports.read"),lambda s:("on leave" in s.lower() or "approved leave" in s.lower()),lambda s,t:leave("approved",s,t)),
 Intent("payroll_paid_employees","payroll",("payroll.read",),lambda s:re.search(r"\b(?:got|was|were)\s+paid\b|\bpaid\s+(?:salary\s+)?employees?\b|\breceived\s+(?:their\s+)?salary\b|\bsalary\s+(?:was\s+)?paid\b",s,re.I),lambda s,t:payroll(s,t,"paid")),
 Intent("payroll_record_employees","payroll",("payroll.read",),lambda s:re.search(r"\b(?:who|which employees?)\b.*\bgot\s+salary\b|\bwhose\s+payroll\b|\bpayroll\s+(?:was\s+)?generated\b|\bgenerated\s+payroll\b",s,re.I),lambda s,t:payroll(s,t,"records")),
 Intent("payroll","payroll",("payroll.read","reports.read"),lambda s:"payroll" in s.lower() and re.search(r"show|summary|how many|total|pending|which|what",s,re.I),payroll),
 Intent("resignation_notice","resignation",("employee.read","reports.read"),lambda s:"serving notice" in s.lower(),lambda s,t:resignations("notice",s,t)),
 Intent("resignation_month","resignation",("employee.read","reports.read"),lambda s:re.search(r"\b(?:resignation|resigned)\b",s,re.I) and "month" in s.lower(),lambda s,t:resignations("month",s,t)),
 Intent("resignation_pending","resignation",("employee.read","reports.read"),lambda s:"pending resignation" in s.lower(),lambda s,t:resignations("pending",s,t)),
]


def route_live_data(message, tenant_id, can):
    if re.search(r"\bhow (?!many\b).*\b(payroll|leave|attendance|employee|resignation)\b|\b(?:steps?|process)\b.*\b(payroll|leave|attendance|employee|resignation)\b",message,re.I): return None
    for intent in LIVE_DATA_INTENTS:
        if intent.matcher(message):
            if not _allowed(intent,can): return {"response":f"You don't have permission to view {intent.domain} information.","intent":intent.name,"authorized":False}
            if intent.name=="workforce_summary":
                parts=[attendance("summary","today",tenant_id),employees("count",message,tenant_id)]
                if can("leave.approve"):parts.append(leave("pending",message,tenant_id))
                if can("payroll.read") or can("reports.read"):parts.append(payroll("payroll summary this month",tenant_id))
                response="\n\n".join(parts)
            else: response=intent.handler(message,tenant_id)
            return {"response":response,"intent":intent.name,"authorized":True}
    return None


WORKFLOW_GUIDANCE = (
    (re.compile(r"\bhow\b.*\b(generate|process)\b.*\bpayroll\b", re.I), "Open Payroll, select the month, review calculated salary inputs, generate the records, verify totals, and finalize or process them using your authorized payroll workflow."),
    (re.compile(r"\bhow\b.*\bapprove\b.*\bleave\b", re.I), "Open Approvals, review the employee, dates, leave type, balance context, and reason, then approve or reject the request with an appropriate remark."),
    (re.compile(r"\bhow\b.*\b(add|create)\b.*\bemployee\b", re.I), "Open Employees, choose Add Employee, complete the required employment and contact fields, then save and provision access through the approved credentials workflow."),
    (re.compile(r"\bhow\b.*\b(mark|record)\b.*\battendance\b", re.I), "Open Attendance and use the authorized attendance workflow to review or record the employee's daily status."),
    (re.compile(r"\bhow\b.*\b(process|approve|reject)\b.*\bresignation\b", re.I), "Open Resignation Management, review the request and notice details, then use the authorized approve or reject action."),
    (re.compile(r"\bhow\b.*\b(edit|update)\b.*\bemployee\b", re.I), "Go to Employees → Employee Profiles, select the employee, choose Edit, update the permitted fields, and save the profile."),
    (re.compile(r"\bhow\b.*\b(deactivate|archive|remove|delete)\b.*\bemployee\b", re.I), "Go to Employees → Employee Profiles, select the employee, and use the available deactivate or remove action. Historical HR records are retained according to the application lifecycle rules."),
    (re.compile(r"\bhow\b.*\b(view|check)\b.*\b(employee )?documents?\b", re.I), "Open Employees → Employee Profiles, select the employee, and use the Documents section to view or download documents you are authorized to access."),
    (re.compile(r"\b(?:how|where)\b.*\b(view|check)\b.*\battendance\b", re.I), "Open Attendance → Attendance Summary for totals or Detailed Attendance for employee-level records, then select the relevant date or period."),
    (re.compile(r"\bhow\b.*\b(view|check)\b.*\bpayroll\b", re.I), "Open Payroll Run → Payroll History to review prior runs, or use the payroll dashboard and calculation pages for the selected month."),
    (re.compile(r"\bhow\b.*\b(view|use|open)\b.*\b(reports?|analytics|dashboard)\b", re.I), "Open Dashboard for workforce indicators, Attendance for attendance reports, Employees → Analytics for workforce views, or Payroll Run for payroll summaries."),
    (re.compile(r"\bhow\b.*\b(configure|manage|set up)\b.*\b(integrations?|hikcentral)\b", re.I), "Use the authorized integration configuration API to create the tenant connection, approve its secret reference, add destinations, and map external identities explicitly before synchronization."),
    (re.compile(r"\bhow\b.*\b(manage|reset|activate|provision)\b.*\b(credentials?|accounts?|users?)\b", re.I), "Go to Employees → Credentials to provision access, resend activation, or perform an authorized credential recovery action."),
)


def route_workflow_guidance(message):
    for matcher, response in WORKFLOW_GUIDANCE:
        if matcher.search(message): return {"response":response,"intent":"WORKFLOW_GUIDANCE"}
    return None
