"""Deterministic, tenant-scoped live HRMS answers. No generated SQL."""
import calendar
import logging
import os
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from company_holidays import get_company_holiday, get_company_holidays
from db import get_db_connection
from services.query_classifier import normalize_compounds

try:
    from flask import g, has_request_context
except ImportError:  # pragma: no cover
    g = None
    has_request_context = lambda: False

logger = logging.getLogger(__name__)


def today_local():
    return datetime.now(ZoneInfo(os.environ.get("APP_TIMEZONE", "Asia/Kolkata"))).date()


_MONTH_NAMES = [name.lower() for name in calendar.month_name[1:]]


def _fuzzy_month(value):
    """Resolve a near-miss month token (e.g. 'augest') so a typo can never
    silently select a different month. Only 5+ character tokens are compared
    and short month names (may, june, july) stay exact-only, which keeps
    ordinary words from being misread as a month."""
    from difflib import SequenceMatcher
    best = None
    best_ratio = 0.0
    for token in re.findall(r"[a-z]{5,}", value):
        if token in _MONTH_NAMES:
            continue
        for name in _MONTH_NAMES:
            if len(name) < 5:
                continue
            ratio = SequenceMatcher(None, token, name).ratio()
            if ratio > best_ratio:
                best, best_ratio = name, ratio
    return best if best_ratio >= 0.8 else None


def parse_period(text, today=None):
    today = today or today_local()
    value = text.lower()
    match = re.search(r"\b(" + "|".join(_MONTH_NAMES) + r")(?:\s+(20\d{2}))?\b", value)
    near_miss = None if match else _fuzzy_month(value)
    if match:
        month = _MONTH_NAMES.index(match.group(1)) + 1; year = int(match.group(2) or today.year)
        start = date(year, month, 1); end = date(year, month, calendar.monthrange(year, month)[1])
    elif near_miss:
        month = _MONTH_NAMES.index(near_miss) + 1
        year_match = re.search(r"\b(20\d{2})\b", value)
        year = int(year_match.group(1)) if year_match else today.year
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


_DATE_PERIOD_HINTS = ("today", "yesterday", "tomorrow", "this week", "last week",
                      "this month", "last month", "monthly", "january", "february",
                      "march", "april", "june", "july", "august", "september",
                      "october", "november", "december")


def _has_date_period(text):
    """True when the message mentions a date period the handlers resolve."""
    value = text.lower()
    return any(hint in value for hint in _DATE_PERIOD_HINTS) or _fuzzy_month(value) is not None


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


def _month_label(month_value):
    """'2026-09' -> 'September 2026' (payroll/attendance month strings)."""
    parts = str(month_value).split("-")
    return date(int(parts[0]), int(parts[1]), 1).strftime("%B %Y")


def _recent_months(count, today=None):
    """Oldest-first 'YYYY-MM' month strings ending with the current month."""
    today = today or today_local()
    months = []; year, month = today.year, today.month
    for _ in range(count):
        months.append(f"{year:04d}-{month:02d}"); month -= 1
        if month == 0: year, month = year - 1, 12
    months.reverse(); return months


def _months_back_start(count, today=None):
    """First day of the month `count - 1` months before the current month."""
    today = today or today_local()
    year, month = today.year, today.month; month -= count - 1
    while month <= 0: month += 12; year -= 1
    return date(year, month, 1)


@dataclass(frozen=True)
class Intent:
    name: str
    domain: str
    permissions: tuple
    matcher: object
    handler: object


def _allowed(intent, can):
    return any(can(p) for p in intent.permissions)


def _current_employee_id():
    """Return the authenticated employee without trusting chatbot text."""
    if not has_request_context():
        return None
    return getattr(g, "employee_id", None)


def _duration_label(decimal_hours):
    """Render stored decimal hours as the same hours/minutes users see in UI."""
    value = max(float(decimal_hours or 0), 0.0)
    total_minutes = int(round(value * 60))
    return f"{total_minutes // 60}h {total_minutes % 60}m"


def own_attendance(text, tenant_id):
    employee_id = _current_employee_id()
    if employee_id is None:
        return "Your employee profile is not linked to this account."
    period = parse_period(text)
    rows = _query(
        "SELECT date,status,check_in_time,check_out_time,total_hours FROM attendance "
        "WHERE tenant_id=%s AND employee_id=%s AND date BETWEEN %s AND %s ORDER BY date",
        (tenant_id, employee_id, period["start"], period["end"]),
    ) or []
    if not rows:
        return f"You have no attendance records for {period['label']}."
    counts = {}
    total_hours = 0.0
    for row in rows:
        status = str(row.get("status") or "Unspecified").strip().title()
        counts[status] = counts.get(status, 0) + 1
        total_hours += float(row.get("total_hours") or 0)
    breakdown = ", ".join(f"{status}: {count}" for status, count in sorted(counts.items()))
    return (f"Your attendance for {period['label']}: {len(rows)} recorded day"
            f"{'s' if len(rows) != 1 else ''} ({breakdown}). "
            f"Total recorded time: {_duration_label(total_hours)} ({total_hours:.2f} decimal hours).")


def own_leave_balance(text, tenant_id):
    employee_id = _current_employee_id()
    if employee_id is None:
        return "Your employee profile is not linked to this account."
    leave_type = next((candidate for candidate in ("casual", "sick", "earned", "emergency")
                       if re.search(rf"\b{candidate}\b", text, re.I)), None)
    year = today_local().year
    params = [tenant_id, employee_id, date(year, 12, 31), date(year, 1, 1)]
    type_clause = ""
    if leave_type:
        type_clause = " AND LOWER(l.leave_type) LIKE %s"
        params.append(f"%{leave_type}%")
    row = _query(
        "SELECT COALESCE(SUM(l.total_days),0) approved_days,COUNT(*) approved_requests "
        "FROM leave_requests l WHERE l.tenant_id=%s AND l.employee_id=%s "
        "AND LOWER(TRIM(l.status))='approved' AND l.start_date<=%s AND l.end_date>=%s"
        + type_clause, tuple(params), True) or {}
    label = f"{leave_type.title()} leave" if leave_type else "Leave"
    used = float(row.get("approved_days") or 0)
    requests = int(row.get("approved_requests") or 0)
    return (f"Your approved {label.lower()} usage in {year} is {used:g} day"
            f"{'s' if used != 1 else ''} across {requests} request{'s' if requests != 1 else ''}. "
            "A remaining balance cannot be calculated because this system does not yet store leave entitlements; "
            "please check your published leave policy or contact HR for the entitlement.")


def next_holiday(text, tenant_id):
    holidays = get_company_holidays(today_local())
    if not holidays:
        return "No upcoming company holiday is currently published."
    holiday = holidays[0]
    holiday_date = holiday["date"]
    if isinstance(holiday_date, str):
        holiday_date = date.fromisoformat(holiday_date)
    return (f"The next company holiday is {holiday['name']} on "
            f"{holiday_date.strftime('%A, %d %B %Y')}.")


def own_tasks(text, tenant_id):
    role = str(getattr(g, "user_role", "") if has_request_context() else "").lower()
    if role in ("admin", "administrator", "company_admin", "hr_admin"):
        return ("Admin accounts do not use the employee personal task inbox. "
                "Open Activities to assign tasks and monitor employee deadlines and completion status.")
    employee_id = _current_employee_id()
    if employee_id is None:
        return "Your employee profile is not linked to this account."
    pending_only = bool(re.search(r"\b(?:pending|open|incomplete|to[- ]?do)\b", text, re.I))
    status_clause = " AND LOWER(TRIM(status))='pending'" if pending_only else ""
    rows = _query(
        "SELECT task_title,deadline,status FROM activity "
        "WHERE tenant_id=%s AND employee_id=%s" + status_clause + " ORDER BY deadline LIMIT 50",
        (tenant_id, employee_id),
    ) or []
    label = "pending tasks" if pending_only else "assigned tasks"
    if not rows:
        return f"You have no {label}."
    listing = "\n".join(
        f"• {row.get('task_title') or 'Untitled task'} — due {row.get('deadline') or 'not set'}"
        f" — {row.get('status') or 'pending'}" for row in rows)
    return f"You have {len(rows)} {label}:\n{listing}"


_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                 "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fourteen": 14,
                 "fifteen": 15, "twenty": 20, "thirty": 30}


def _range_days(text):
    """Day span for 'last N days' / 'last ten days' phrasing, else None."""
    match = re.search(r"\blast\s+(\d{1,3}|[a-z]+)\s+days?\b", text, re.I)
    if not match:
        return None
    token = match.group(1).lower()
    span = int(token) if token.isdigit() else _NUMBER_WORDS.get(token)
    return span if span and 1 <= span <= 90 else None


# Shared single-date attendance SQL: `attendance()` and the span handler both
# use these constants so "absent" keeps exactly one definition.
_ATTENDANCE_BASE = ("FROM employees e LEFT JOIN attendance a ON a.employee_id=e.id AND a.tenant_id=e.tenant_id "
                    "AND a.date=%s LEFT JOIN leave_requests l ON l.employee_id=e.id AND l.tenant_id=e.tenant_id "
                    "AND LOWER(TRIM(l.status))='approved' AND %s BETWEEN l.start_date AND l.end_date "
                    "WHERE e.tenant_id=%s AND LOWER(TRIM(e.status))='active'")
_ATTENDANCE_CONDITIONS = {
    "absent": " AND l.id IS NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late'))",
    "present": " AND LOWER(TRIM(a.status)) IN ('present','active','wfh','late')",
    "late": " AND LOWER(TRIM(a.status))='late'",
    "wfh": " AND LOWER(TRIM(a.status))='wfh'",
    "leave": " AND l.id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late'))",
}


def _attendance_day_rows(state, target, tenant_id, working_day_only=False):
    """Employees in `state` on one date, using the single-date definitions.

    ``working_day_only`` also drops each employee's weekly off (defaulting to
    Sunday, the same default the attendance page applies), so a weekend never
    counts as an absence inside a multi-day window.
    """
    sql = ("SELECT DISTINCT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department "
           + _ATTENDANCE_BASE + _ATTENDANCE_CONDITIONS[state])
    params = (target, target, tenant_id) + ((target,) if state in ("absent", "leave") else ())
    if working_day_only:
        sql += " AND LOWER(COALESCE(NULLIF(TRIM(e.weekly_off),''),'sunday'))<>%s"
        params = params + (target.strftime("%A").lower(),)
    return _query(sql + " ORDER BY employee_name LIMIT 50", params) or []


# Statuses read straight from the attendance column for a multi-day window.
_ATTENDANCE_SPAN_STATUSES = {
    "present": ("present", "active", "wfh", "late"),
    "late": ("late",),
    "wfh": ("wfh",),
}
_ATTENDANCE_SPAN_NOUNS = {"present": "present", "late": "late",
                          "wfh": "working from home", "absent": "absent"}


def attendance_last_days(kind, text, tenant_id):
    """Employees in `kind` (late/present/absent) across the last N days.

    ``attendance()`` resolves a single target date, so span questions need their
    own handler ("who is on late for last 10 days"). Derived states (absent) are
    aggregated day by day over working days; status states use one grouped query.
    """
    span = _range_days(text) or 10
    end = today_local(); start = end - timedelta(days=span - 1)
    window = f"the last {span} days ({start.isoformat()} to {end.isoformat()})"
    noun = _ATTENDANCE_SPAN_NOUNS.get(kind, kind)
    if kind in _ATTENDANCE_SPAN_STATUSES:
        statuses = _ATTENDANCE_SPAN_STATUSES[kind]
        rows = _query("SELECT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,"
                      "COUNT(DISTINCT a.date) days "
                      "FROM attendance a JOIN employees e ON e.id=a.employee_id AND e.tenant_id=a.tenant_id "
                      "WHERE a.tenant_id=%s AND a.date BETWEEN %s AND %s "
                      "AND LOWER(TRIM(a.status)) IN (" + ",".join(["%s"] * len(statuses)) + ") "
                      "GROUP BY e.id,employee_name,e.department ORDER BY days DESC,employee_name LIMIT 50",
                      (tenant_id, start, end, *statuses))
    else:
        tally = {}
        for offset in range(span):
            day = start + timedelta(days=offset)
            if get_company_holiday(day):
                continue  # a declared company holiday is never an absence
            for row in _attendance_day_rows(kind, day, tenant_id, working_day_only=True):
                key = (row.get("employee_name"), row.get("department"))
                tally[key] = tally.get(key, 0) + 1
        rows = [{"employee_name": name, "department": department, "days": days}
                for (name, department), days in sorted(
                    tally.items(), key=lambda item: (-item[1], str(item[0][0])))[:50]]
    if not rows:
        return f"No employees were {noun} during {window}."
    listing = "\n".join(
        "• " + str(r["employee_name"]) + (f" — {r['department']}" if r.get("department") else "")
        + f" — {r['days']} day{'s' if r['days'] != 1 else ''}" for r in rows)
    return (f"{len(rows)} employee{'s were' if len(rows) != 1 else ' was'} {noun} "
            f"during {window}:\n{listing}")


def attendance(kind, text, tenant_id, include_names=False):
    period = parse_period(text); target = period["start"]
    target_label = "Today's" if target == today_local() else target.isoformat()
    if target == today_local() and get_company_holiday(target):
        holiday = get_company_holiday(target)
        return f"Today is a company holiday ({holiday['name']}), so nobody is counted as absent."
    base = _ATTENDANCE_BASE
    params = (target, target, tenant_id)
    conditions = _ATTENDANCE_CONDITIONS
    if kind == "detailed":
        sections = []
        for state, heading in (("present", "Present"), ("absent", "Absent"), ("leave", "On leave")):
            state_params = params + ((target,) if state in ("absent", "leave") else ())
            rows = _query("SELECT DISTINCT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department " + base + conditions[state] + " ORDER BY employee_name LIMIT 50", state_params)
            sections.append(f"{heading} ({len(rows)}):\n" + (_names(rows) if rows else "• None"))
        return f"{target_label} Detailed Attendance\n\n" + "\n\n".join(sections)
    if kind == "summary":
        row = _query("""SELECT COUNT(DISTINCT e.id) total, COUNT(DISTINCT CASE WHEN LOWER(TRIM(a.status)) IN ('present','active','wfh','late') THEN e.id END) present, COUNT(DISTINCT CASE WHEN LOWER(TRIM(a.status))='late' THEN e.id END) late, COUNT(DISTINCT CASE WHEN l.id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late')) THEN e.id END) on_leave, COUNT(DISTINCT CASE WHEN l.id IS NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late')) THEN e.id END) absent """ + base, (target,target)+params, True)
        lines = [f"{target_label} Attendance Summary", "",
                 f"Employees: {row['total']}",
                 f"Present: {row['present']}",
                 f"Absent: {row['absent']}",
                 f"Late: {row['late']}",
                 f"On leave: {row['on_leave']}"]
        if include_names:
            # Counts plus the who: an admin asking for the attendance summary
            # wants the employees behind the numbers, not just the totals.
            for state, heading in (("present", "Present"), ("absent", "Absent"),
                                   ("late", "Late"), ("leave", "On leave")):
                state_params = params + ((target,) if state in ("absent", "leave") else ())
                state_rows = _query("SELECT DISTINCT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department " + base + conditions[state] + " ORDER BY employee_name LIMIT 50", state_params)
                lines += ["", f"{heading} ({len(state_rows)}):", (_names(state_rows) if state_rows else "• None")]
        return "\n".join(lines)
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


def headcount_growth(text, tenant_id):
    """Monthly new-joiner counts for the last 6 months plus current headcount."""
    today = today_local(); months = _recent_months(6); start = _months_back_start(6)
    rows = _query("SELECT DATE_FORMAT(joining_date,'%Y-%m') month,COUNT(*) joiners FROM employees "
                  "WHERE tenant_id=%s AND joining_date >= %s AND joining_date <= %s "
                  "GROUP BY DATE_FORMAT(joining_date,'%Y-%m') ORDER BY month", (tenant_id, start, today))
    joiners = {r["month"]: int(r["joiners"]) for r in rows}
    total = _query("SELECT COUNT(*) total FROM employees WHERE tenant_id=%s AND status!='Terminated'", (tenant_id,), True)
    lines = ["Headcount growth (last 6 months):"]
    lines.extend(f"• {_month_label(m)}: {joiners.get(m, 0)} new joiner{'s' if joiners.get(m, 0) != 1 else ''}" for m in months)
    lines.append(f"Current headcount: {total['total']} active/non-terminated employees.")
    return "\n".join(lines)


def employee_exits(text, tenant_id):
    """Employees who have left (inactive or terminated status)."""
    rows = _query("SELECT id employee_id,CONCAT(first_name,' ',last_name) employee_name,"
                  "department,designation,status FROM employees "
                  "WHERE tenant_id=%s AND LOWER(status) IN ('inactive','terminated') "
                  "ORDER BY first_name,last_name LIMIT 50", (tenant_id,))
    if not rows:
        return "No employees have exited (no inactive or terminated records)."
    return (f"{len(rows)} employee{' has' if len(rows) == 1 else 's have'} exited "
            f"(inactive or terminated):\n{_names(rows)}")


def employees_active_vs_inactive(text, tenant_id):
    """Side-by-side active and inactive headcounts."""
    rows = _query("SELECT LOWER(status) status,COUNT(*) total FROM employees "
                  "WHERE tenant_id=%s AND LOWER(status) IN ('active','inactive') "
                  "GROUP BY LOWER(status)", (tenant_id,))
    counts = {r["status"]: int(r["total"]) for r in rows}
    return (f"Active vs inactive employees:\n"
            f"Active: {counts.get('active', 0)}\n"
            f"Inactive: {counts.get('inactive', 0)}")


def employee_search(text, tenant_id):
    match=re.search(r"(?:find employee|details for)\s+(.+)$",text,re.I); name=(match.group(1).strip() if match else "")
    rows=_query("SELECT id,CONCAT(first_name,' ',last_name) employee_name,department,designation,status,joining_date FROM employees WHERE tenant_id=%s AND CONCAT(first_name,' ',last_name) LIKE %s ORDER BY first_name,last_name LIMIT 10",(tenant_id,f"%{name}%"))
    if not rows:return f"No employee matching “{name}” was found."
    if len(rows)>1:return f"I found {len(rows)} matching employees. Please specify an employee ID or department:\n{_names(rows)}"
    r=rows[0];return f"{r['employee_name']}\nDepartment: {r.get('department') or 'Not set'}\nDesignation: {r.get('designation') or 'Not set'}\nStatus: {r.get('status') or 'Not set'}\nJoined: {r.get('joining_date') or 'Not set'}"


def department_search(text, tenant_id):
    match=re.search(r"employees in\s+(.+)$",text,re.I); department=re.sub(r" department$", "", match.group(1).strip(), flags=re.I)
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
    if not rows:
        return "No employees are on leave today." if label == "on leave today" else f"There are no {label}."
    return f"{len(rows)} employees/requests {label}:\n{_names(rows)}"


def leave_ranking(text, tenant_id):
    """Rank employees by approved leave days inside the requested period."""
    p = parse_period(text)
    rows = _query("SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,"
                  "COUNT(l.id) requests,COALESCE(SUM(l.total_days),0) total_days "
                  "FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id "
                  "WHERE l.tenant_id=%s AND LOWER(TRIM(l.status))='approved' AND l.start_date<=%s AND l.end_date>=%s "
                  "GROUP BY e.id,e.first_name,e.last_name,e.department "
                  "ORDER BY total_days DESC,employee_name LIMIT 10", (tenant_id, p["end"], p["start"]))
    if not rows:
        return f"No approved leave was found during {p['label']}."
    listing = "\n".join(
        str(index + 1) + ". " + str(r["employee_name"]) + (f" ({r['department']})" if r.get("department") else "")
        + " - " + str(r["total_days"]) + (" day" if r["total_days"] == 1 else " days") + " across "
        + str(r["requests"]) + (" request" if r["requests"] == 1 else " requests")
        for index, r in enumerate(rows))
    heading = ("Leave by employee" if re.search(r"\bby\s+employee\b|\bemployee[\s-]?wise\b", text, re.I)
               else "Leave ranking - highest leave count")
    return heading + " during " + p["label"] + ":\n" + listing


def leave_trend(text, tenant_id):
    """Approved leave volume per month over the last 6 months."""
    rows = _query("SELECT DATE_FORMAT(l.start_date,'%Y-%m') month,COUNT(*) requests,COALESCE(SUM(l.total_days),0) total_days "
                  "FROM leave_requests l WHERE l.tenant_id=%s AND LOWER(TRIM(l.status))='approved' AND l.start_date >= %s "
                  "GROUP BY DATE_FORMAT(l.start_date,'%Y-%m') ORDER BY month", (tenant_id, _months_back_start(6)))
    if not rows:
        return "No approved leave was found for the last 6 months."
    listing = "\n".join(f"• {_month_label(r['month'])}: {r['total_days']} day{'s' if r['total_days'] != 1 else ''} "
                        f"across {r['requests']} request{'s' if r['requests'] != 1 else ''}" for r in rows)
    return "Leave trend - approved leave days per month (last 6 months):\n" + listing


def leave_by_department(text, tenant_id):
    """Approved leave days grouped by department inside the requested period."""
    p = parse_period(text)
    rows = _query("SELECT COALESCE(NULLIF(e.department,''),'Unassigned') department,"
                  "COUNT(l.id) requests,COALESCE(SUM(l.total_days),0) total_days "
                  "FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id "
                  "WHERE l.tenant_id=%s AND LOWER(TRIM(l.status))='approved' AND l.start_date<=%s AND l.end_date>=%s "
                  "GROUP BY COALESCE(NULLIF(e.department,''),'Unassigned') ORDER BY total_days DESC,department",
                  (tenant_id, p["end"], p["start"]))
    if not rows:
        return f"No approved leave was found during {p['label']}."
    listing = "\n".join(f"• {r['department']}: {r['total_days']} day{'s' if r['total_days'] != 1 else ''} "
                        f"across {r['requests']} request{'s' if r['requests'] != 1 else ''}" for r in rows)
    return f"Department leave report for {p['label']}:\n{listing}"


def leave_upcoming(text, tenant_id):
    """Approved leave requests starting today or later."""
    today = today_local()
    rows = _query("SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,l.leave_type "
                  "FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id "
                  "WHERE l.tenant_id=%s AND LOWER(TRIM(l.status))='approved' AND l.start_date>=%s AND l.end_date>=%s "
                  "ORDER BY l.start_date,e.first_name LIMIT 50", (tenant_id, today, today))
    if re.search(r"\bhow many\b", text.lower()):
        return f"There {'is' if len(rows) == 1 else 'are'} {len(rows)} upcoming approved leaves."
    return ("There are no upcoming approved leaves." if not rows
            else f"{len(rows)} upcoming approved leave{'s' if len(rows) != 1 else ''}:\n{_names(rows)}")


def leave_rejected(text, tenant_id):
    """Rejected leave requests (no period filter, mirroring pending handling)."""
    rows = _query("SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,"
                  "e.department,l.leave_type,l.start_date,l.end_date,l.total_days "
                  "FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id "
                  "WHERE l.tenant_id=%s AND LOWER(TRIM(l.status))='rejected' "
                  "ORDER BY l.start_date,e.first_name LIMIT 50", (tenant_id,))
    if re.search(r"\bhow many\b", text.lower()):
        return f"There {'is' if len(rows) == 1 else 'are'} {len(rows)} rejected leave requests."
    return ("There are no rejected leave requests." if not rows
            else f"{len(rows)} rejected leave request{'s' if len(rows) != 1 else ''}:\n{_names(rows)}")


def leave_long(text, tenant_id):
    """Approved leaves of 5+ days overlapping the requested period."""
    p = parse_period(text)
    rows = _query("SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,"
                  "e.department,l.leave_type,l.total_days "
                  "FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id "
                  "WHERE l.tenant_id=%s AND LOWER(TRIM(l.status))='approved' AND l.total_days >= 5 "
                  "AND l.start_date<=%s AND l.end_date>=%s "
                  "ORDER BY l.total_days DESC,l.start_date LIMIT 50", (tenant_id, p["end"], p["start"]))
    if not rows:
        return f"No approved leaves of 5 or more days were found during {p['label']}."
    listing = "\n".join("• " + str(r["employee_name"])
                        + (f" ({r['department']})" if r.get("department") else "")
                        + " — " + str(r["total_days"]) + " days"
                        + (f" ({r['leave_type']})" if r.get("leave_type") else "")
                        for r in rows)
    return f"Long leaves (5+ days) during {p['label']}:\n{listing}"


def leave_analytics(text, tenant_id):
    """Consolidated leave analytics for the requested period."""
    p = parse_period(text)
    summary = _query("SELECT SUM(LOWER(TRIM(l.status))='approved') approved_count,"
                     "COALESCE(SUM(CASE WHEN LOWER(TRIM(l.status))='approved' THEN l.total_days END),0) approved_days,"
                     "SUM(LOWER(TRIM(l.status))='pending') pending_count,"
                     "SUM(LOWER(TRIM(l.status))='rejected') rejected_count "
                     "FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id "
                     "WHERE l.tenant_id=%s AND l.start_date<=%s AND l.end_date>=%s",
                     (tenant_id, p["end"], p["start"]), True)
    departments = _query("SELECT COALESCE(NULLIF(e.department,''),'Unassigned') department,"
                         "COALESCE(SUM(l.total_days),0) total_days "
                         "FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id "
                         "WHERE l.tenant_id=%s AND LOWER(TRIM(l.status))='approved' "
                         "AND l.start_date<=%s AND l.end_date>=%s "
                         "GROUP BY COALESCE(NULLIF(e.department,''),'Unassigned') "
                         "ORDER BY total_days DESC,department LIMIT 5", (tenant_id, p["end"], p["start"]))
    top = _query("SELECT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,"
                 "COALESCE(SUM(l.total_days),0) total_days "
                 "FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id "
                 "WHERE l.tenant_id=%s AND LOWER(TRIM(l.status))='approved' "
                 "AND l.start_date<=%s AND l.end_date>=%s "
                 "GROUP BY e.id,e.first_name,e.last_name,e.department "
                 "ORDER BY total_days DESC,employee_name LIMIT 5", (tenant_id, p["end"], p["start"]))
    lines = [f"Leave Analytics — {p['label']}",
             f"Approved: {int(summary['approved_count'] or 0)} requests / "
             f"{int(summary['approved_days'] or 0)} days",
             f"Pending: {int(summary['pending_count'] or 0)} requests",
             f"Rejected: {int(summary['rejected_count'] or 0)} requests"]
    if departments:
        lines.append("")
        lines.append("Approved leave by department:")
        lines.extend(f"• {r['department']}: {int(r['total_days'])} days" for r in departments)
    if top:
        lines.append("")
        lines.append("Top employees by approved leave:")
        lines.extend(f"{index + 1}. {r['employee_name']}"
                     + (f" ({r['department']})" if r.get("department") else "")
                     + " — " + str(int(r["total_days"])) + " days"
                     for index, r in enumerate(top))
    return "\n".join(lines)


_NAME_STOPWORDS = {
    "all", "everyone", "employee", "employees", "staff", "team", "department", "departments", "today", "tomorrow",
    "yesterday", "week", "month", "year", "this", "last", "next", "the", "me", "us", "them", "pending", "approved",
    "rejected", "leave", "leaves", "request", "requests", "permission", "permissions", "people", "anyone", "each",
}
_LEAVE_WORDS = r"(?:leaves?|leave\s+(?:history|details?|records?|requests?|status|balance|summary|taken)|permissions?(?:\s+(?:history|details?|requests?|records?))?|time\s+off|pto)"
_NAME_PATTERNS = (
    re.compile(r"\b" + _LEAVE_WORDS + r"\s+(?:of|for|by|taken\s+by)\s+([A-Za-z][A-Za-z.'\- ]{1,60}?)(?=\s+(?:in|during|from|this|last|on|between|since)\b|[?.!,]*$)", re.I),
    re.compile(r"\b([A-Za-z][A-Za-z.'\-]*(?:\s+[A-Za-z][A-Za-z.'\-]*){0,2})['’]s\s+" + _LEAVE_WORDS + r"\b", re.I),
    re.compile(r"\bhow\s+many\s+(?:leaves?|days|permissions?)\s+(?:has|have|did|does)\s+([A-Za-z][A-Za-z.'\- ]{1,60}?)\s+(?:take|taken|took|availed|apply|applied|get|got)\b", re.I),
    re.compile(r"\b(?:has|did|does)\s+([A-Za-z][A-Za-z.'\- ]{1,60}?)\s+(?:take|taken|took|apply|applied|availed)\s+(?:any\s+)?(?:leaves?|permissions?|time\s+off)\b", re.I),
)


def _extract_employee_name(text):
    for pattern in _NAME_PATTERNS:
        m = pattern.search(text)
        if not m:
            continue
        name = re.sub(r"\s+", " ", m.group(1)).strip(" .'-")
        tokens = [t for t in name.split() if t.lower() not in _NAME_STOPWORDS]
        if tokens:
            return " ".join(tokens)
    return None


def _is_permission_text(text):
    return bool(re.search(r"\bpermissions?\b", text, re.I)) and not re.search(
        r"\b(?:role|access|rbac|user)\s+permissions?\b|\bpermissions?\s+(?:for|of)\s+(?:role|user)s?\b", text, re.I)


def _leave_type_clause(text):
    """Optional leave_type filter when the admin asks specifically for permissions."""
    if _is_permission_text(text):
        return " AND LOWER(l.leave_type) LIKE %s", ("%permission%",)
    return "", ()


def _status_from_text(text):
    s = text.lower()
    for word, status in (("pending", "pending"), ("approved", "approved"), ("rejected", "rejected"),
                         ("declined", "rejected"), ("cancelled", "cancelled"), ("canceled", "cancelled")):
        if re.search(r"\b" + word + r"\b", s):
            return status
    return None


def _fmt_leave_row(r, with_employee=True):
    start, end = str(r["start_date"]), str(r["end_date"])
    span = start if start == end else f"{start} to {end}"
    days = r.get("total_days")
    parts = []
    if with_employee:
        parts.append(str(r["employee_name"]) + (f" ({r['department']})" if r.get("department") else ""))
    parts.append(str(r.get("leave_type") or "Leave"))
    parts.append(span + (f" · {days} day{'s' if days != 1 else ''}" if days is not None else ""))
    parts.append(str(r.get("status") or ""))
    line = "• " + " — ".join(p for p in parts if p)
    if r.get("reason"):
        line += f"\n    Reason: {str(r['reason']).strip()[:120]}"
    if r.get("admin_remark"):
        line += f"\n    Admin remark: {str(r['admin_remark']).strip()[:120]}"
    return line


def employee_leave_detail(text, tenant_id):
    """Leave / permission history of one named employee, with totals."""
    name = _extract_employee_name(text)
    if not name:
        return "Please tell me which employee, e.g. “leave history of Priya Kumar”."
    tokens = name.split()
    where = " AND ".join(["CONCAT(e.first_name,' ',COALESCE(e.last_name,'')) LIKE %s"] * len(tokens))
    emps = _query("SELECT e.id,CONCAT(e.first_name,' ',COALESCE(e.last_name,'')) employee_name,e.department,e.designation,e.status "
                  "FROM employees e WHERE e.tenant_id=%s AND " + where + " ORDER BY e.first_name,e.last_name LIMIT 6",
                  (tenant_id, *[f"%{t}%" for t in tokens]))
    if not emps:
        return f"No employee matching “{name}” was found."
    if len(emps) > 1:
        return (f"I found {len(emps)} employees matching “{name}”. Please use the full name:\n"
                + "\n".join(f"• {e['employee_name']}" + (f" ({e['department']})" if e.get("department") else "") for e in emps))
    emp = emps[0]
    type_sql, type_params = _leave_type_clause(text)
    status = _status_from_text(text)
    status_sql, status_params = (" AND LOWER(TRIM(l.status))=%s", (status,)) if status else ("", ())
    period_sql, period_params = "", ()
    if _has_date_period(text):
        p = parse_period(text)
        period_sql, period_params = " AND l.start_date<=%s AND l.end_date>=%s", (p["end"], p["start"])
    rows = _query("SELECT l.leave_type,l.start_date,l.end_date,l.total_days,l.status,l.reason,l.admin_remark "
                  "FROM leave_requests l WHERE l.tenant_id=%s AND l.employee_id=%s" + type_sql + status_sql + period_sql +
                  " ORDER BY l.start_date DESC LIMIT 25",
                  (tenant_id, emp["id"], *type_params, *status_params, *period_params))
    noun = "permission" if type_params else "leave"
    header = f"{emp['employee_name']}" + (f" · {emp['department']}" if emp.get("department") else "") + \
        (f" · {emp['designation']}" if emp.get("designation") else "")
    if not rows:
        return f"{header}\nNo {status + ' ' if status else ''}{noun} records were found" + \
               (f" during {parse_period(text)['label']}." if period_params else ".")
    totals = {}
    for r in rows:
        key = str(r.get("status") or "Unknown").strip().title()
        agg = totals.setdefault(key, [0, 0])
        agg[0] += 1
        agg[1] += int(r.get("total_days") or 0)
    summary = ", ".join(f"{k}: {v[0]} request{'s' if v[0] != 1 else ''} / {v[1]} day{'s' if v[1] != 1 else ''}" for k, v in totals.items())
    if re.search(r"\bhow\s+many\b", text, re.I):
        return f"{header}\n{summary}"
    return f"{header}\n{noun.title()} summary — {summary}\n\n" + "\n".join(_fmt_leave_row(r, False) for r in rows)


def leave_requests_detail(text, tenant_id):
    """Leave (or permission) requests with full detail, optionally by status/type/period."""
    type_sql, type_params = _leave_type_clause(text)
    status = _status_from_text(text)
    sql_status, status_params = (" AND LOWER(TRIM(l.status))=%s", (status,)) if status else ("", ())
    period_sql, period_params, label = "", (), ""
    if _has_date_period(text) and status != "pending":
        p = parse_period(text)
        period_sql, period_params, label = " AND l.start_date<=%s AND l.end_date>=%s", (p["end"], p["start"]), f" during {p['label']}"
    lt = re.search(r"\b(sick|casual|annual|earned|maternity|paternity|unpaid|loss of pay|lop|comp(?:ensatory)?[- ]?off|marriage|bereavement)\b", text, re.I)
    if lt and not type_params:
        type_sql, type_params = " AND LOWER(l.leave_type) LIKE %s", (f"%{lt.group(1).lower()}%",)
    rows = _query("SELECT CONCAT(e.first_name,' ',COALESCE(e.last_name,'')) employee_name,e.department,l.leave_type,l.start_date,l.end_date,"
                  "l.total_days,l.status,l.reason,l.admin_remark "
                  "FROM leave_requests l JOIN employees e ON e.id=l.employee_id AND e.tenant_id=l.tenant_id "
                  "WHERE l.tenant_id=%s" + type_sql + sql_status + period_sql + " ORDER BY l.created_at DESC,l.start_date DESC LIMIT 30",
                  (tenant_id, *type_params, *status_params, *period_params))
    noun = ("permission" if _is_permission_text(text) else (lt.group(1).lower() + " leave" if lt else "leave")) + " request"
    desc = f"{status + ' ' if status else ''}{noun}"
    if re.search(r"\b(how many|count|number of)\b", text, re.I):
        return f"There {'is' if len(rows) == 1 else 'are'} {len(rows)} {desc}{'' if len(rows) == 1 else 's'}{label}."
    if not rows:
        return f"There are no {desc}s{label}."
    return f"{len(rows)} {desc}{'s' if len(rows) != 1 else ''}{label}:\n" + "\n".join(_fmt_leave_row(r) for r in rows)


_ATT_WORDS = r"attendance(?:\s+(?:details?|report|history|records?|summary|data))?"
_ATT_END = r"(?=\s+(?:from|since|in|during|this|last|on|between|till|until|for|till\s+date|to\s+date)\b|[?.!,]*$)"
_ATT_PATTERNS = (
    re.compile(r"\b" + _ATT_WORDS + r"\s+(?:of|for|by)\s+([A-Za-z][A-Za-z.'\- ]{1,60}?)" + _ATT_END, re.I),
    re.compile(r"\b([A-Za-z][A-Za-z.'\-]*(?:\s+[A-Za-z][A-Za-z.'\-]*){0,2})['’]s\s+" + _ATT_WORDS + r"\b", re.I),
)
_ATT_NAME = r"([A-Za-z][A-Za-z.'\-]*(?:\s+[A-Za-z][A-Za-z.'\-]*){0,2}?)"
_ATT_PATTERNS += (
    re.compile(r"\b(?:show|give|get|display|tell|view)\s+(?:me\s+)?(?:the\s+)?" + _ATT_NAME + r"\s+" + _ATT_WORDS + r"\b", re.I),
    re.compile(r"^\s*" + _ATT_NAME + r"\s+" + _ATT_WORDS + r"\b", re.I),
)
_ATT_EXTRA_STOP = set(['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december', 'jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']) | {"of","in","on","at","a","an","and","to","from","month","months","wise","everyone","all","every","each","entire","whole","year","till","until","date","details","detail","data","records","record","history","staff","staffs","employees","employee","workforce","department","team","list","number","count","mine","me","us","daily", "monthly", "weekly", "overall", "my", "company", "total", "detailed", "present", "absent", "late", "wfh",
                   "office", "organization", "organisation", "full", "complete", "live", "current", "recent", "hr", "report", "summary"}
_ATT_STATUS_GROUP = {"present": ("present", "active", "wfh", "late"), "late": ("late",), "wfh": ("wfh",), "absent": ("absent",)}


def _extract_attendance_name(text):
    for pattern in _ATT_PATTERNS:
        m = pattern.search(text)
        if not m:
            continue
        tokens = [t for t in re.sub(r"\s+", " ", m.group(1)).strip(" .'-").split()
                  if re.sub(r"['’]s$", "", t.lower()) not in _NAME_STOPWORDS | _ATT_EXTRA_STOP | {"details", "detail", "report", "give", "show", "me", "could", "you", "please", "get", "tell", "about", "attendance"}]
        if tokens:
            return " ".join(tokens)
    return None


def _find_employee(name, tenant_id):
    """Return (employee_row, None) or (None, message) for an unknown/ambiguous name."""
    tokens = name.split()
    where = " AND ".join(["CONCAT(e.first_name,' ',COALESCE(e.last_name,'')) LIKE %s"] * len(tokens))
    emps = _query("SELECT e.id,CONCAT(e.first_name,' ',COALESCE(e.last_name,'')) employee_name,e.department,e.designation,e.status,e.joining_date "
                  "FROM employees e WHERE e.tenant_id=%s AND " + where + " ORDER BY e.first_name,e.last_name LIMIT 8",
                  (tenant_id, *[f"%{t}%" for t in tokens]))
    if not emps:
        return None, f"No employee matching “{name}” was found."
    exact = [e for e in emps if str(e["employee_name"]).strip().lower() == name.lower()]
    if len(exact) == 1:
        return exact[0], None
    if len(emps) > 1:
        return None, (f"I found {len(emps)} employees matching “{name}”. Which one do you mean?\n"
                      + "\n".join(f"• {e['employee_name'].strip()} [ID: {e['id']}]" + (f" — {e['department']}" if e.get("department") else "") for e in emps)
                      + "\nAsk again with the full name, e.g. “attendance of " + emps[0]["employee_name"].strip() + "”.")
    return emps[0], None


def employee_attendance_detail(text, tenant_id):
    name = _extract_attendance_name(text)
    emp, msg = _find_employee(name, tenant_id)
    if msg:
        return msg
    today = today_local()
    joined = emp.get("joining_date")
    if re.search(r"\b(?:joining|joined|join\s+date|beginning|start|overall|all\s+time|till\s+date|to\s+date)\b", text, re.I):
        start, end = (joined if joined else today.replace(day=1)), today
        label = f"{start} to {end}" + (" (since joining)" if joined else "")
    else:
        p = parse_period(text)
        start, end, label = p["start"], min(p["end"], today) if p["start"] <= today else p["end"], p["label"]
    rows = _query("SELECT a.date,a.status,a.check_in_time,a.check_out_time,a.total_hours FROM attendance a "
                  "WHERE a.tenant_id=%s AND a.employee_id=%s AND a.date BETWEEN %s AND %s ORDER BY a.date DESC",
                  (tenant_id, emp["id"], start, end))
    leave_days = _query("SELECT COALESCE(SUM(l.total_days),0) d FROM leave_requests l WHERE l.tenant_id=%s AND l.employee_id=%s "
                        "AND LOWER(TRIM(l.status))='approved' AND l.start_date<=%s AND l.end_date>=%s",
                        (tenant_id, emp["id"], end, start), True)
    header = f"{emp['employee_name'].strip()}" + (f" · {emp['department']}" if emp.get("department") else "") + \
        (f" · {emp['designation']}" if emp.get("designation") else "") + \
        (f"\nJoined: {joined}" if joined else "")
    if not rows:
        return f"{header}\nNo attendance records were found for {label}."
    counts = {}
    hours = 0.0
    for r in rows:
        key = str(r.get("status") or "Unknown").strip().title()
        counts[key] = counts.get(key, 0) + 1
        hours += float(r.get("total_hours") or 0)
    summary = ", ".join(f"{k}: {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1]))
    lines = [f"{header}", f"Attendance for {label}", f"Recorded days: {len(rows)} — {summary}",
             f"Total hours worked: {hours:.1f}" + (f" · Approved leave days: {int(leave_days['d'])}" if leave_days and leave_days["d"] else "")]
    if re.search(r"\b(?:summary|how many|count|total)\b", text, re.I) and not re.search(r"\b(?:details?|records?|history|daily|day[- ]wise)\b", text, re.I):
        return "\n".join(lines)
    shown = rows[:31]
    lines.append("")
    lines.append(f"Daily records (latest {len(shown)} of {len(rows)}):" if len(rows) > len(shown) else "Daily records:")
    for r in shown:
        cin = r["check_in_time"].strftime("%H:%M") if r.get("check_in_time") else "—"
        cout = r["check_out_time"].strftime("%H:%M") if r.get("check_out_time") else "—"
        lines.append(f"• {r['date']} — {str(r.get('status') or '').strip()} (in {cin}, out {cout}"
                     + (f", {float(r['total_hours']):.1f}h" if r.get("total_hours") else "") + ")")
    return "\n".join(lines)


def attendance_all_employees(text, tenant_id):
    """Per-employee attendance summary for a month/week/day (all employees)."""
    p = parse_period(text)
    start, end = p["start"], min(p["end"], today_local())
    rows = _query("SELECT e.id employee_id,CONCAT(e.first_name,' ',COALESCE(e.last_name,'')) employee_name,e.department,"
                  "SUM(LOWER(TRIM(a.status)) IN ('present','active')) present,SUM(LOWER(TRIM(a.status))='late') late,"
                  "SUM(LOWER(TRIM(a.status))='wfh') wfh,SUM(LOWER(TRIM(a.status))='absent') absent,"
                  "COUNT(a.id) recorded,COALESCE(SUM(a.total_hours),0) hours "
                  "FROM employees e LEFT JOIN attendance a ON a.employee_id=e.id AND a.tenant_id=e.tenant_id AND a.date BETWEEN %s AND %s "
                  "WHERE e.tenant_id=%s AND LOWER(TRIM(e.status))='active' GROUP BY e.id,e.first_name,e.last_name,e.department "
                  "ORDER BY employee_name LIMIT 100", (start, end, tenant_id))
    if not rows:
        return f"No active employees found for {p['label']}."
    lines = [f"Attendance summary for all employees — {p['label']} ({start} to {end})", ""]
    for r in rows:
        if not int(r["recorded"] or 0):
            detail = "no attendance recorded"
        else:
            detail = (f"Present {int(r['present'] or 0)}, Late {int(r['late'] or 0)}, WFH {int(r['wfh'] or 0)}, "
                      f"Absent {int(r['absent'] or 0)} · {float(r['hours'] or 0):.1f}h")
        lines.append(f"• {str(r['employee_name']).strip()} [ID: {r['employee_id']}]"
                     + (f" ({r['department']})" if r.get("department") else "") + f" — {detail}")
    lines.append("")
    lines.append("Ask “attendance details of <name> for " + p["label"].split()[0] + "” for one person's daily records.")
    return "\n".join(lines)


def leave_by_type(text, tenant_id):
    p = parse_period(text)
    rows = _query("SELECT COALESCE(NULLIF(l.leave_type,''),'Unspecified') leave_type,COUNT(*) requests,COALESCE(SUM(l.total_days),0) total_days "
                  "FROM leave_requests l WHERE l.tenant_id=%s AND LOWER(TRIM(l.status))='approved' AND l.start_date<=%s AND l.end_date>=%s "
                  "GROUP BY COALESCE(NULLIF(l.leave_type,''),'Unspecified') ORDER BY total_days DESC",
                  (tenant_id, p["end"], p["start"]))
    if not rows:
        return f"No approved leave was found during {p['label']}."
    return f"Approved leave by type during {p['label']}:\n" + "\n".join(
        f"• {r['leave_type']}: {int(r['total_days'])} days across {r['requests']} request{'s' if r['requests'] != 1 else ''}" for r in rows)


def _not_policy(s):
    return not re.search(r"\b(?:policy|policies|handbook|document)\b", s, re.I)


def payroll(text,tenant_id,kind="summary"):
    p=parse_period(text); month=p['month']
    if kind == "paid":
        rows=_query("""SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,
                              SUM(py.net_salary) net_salary
                       FROM payments py JOIN employees e ON e.id=py.employee_id AND e.tenant_id=py.tenant_id
                       WHERE py.tenant_id=%s AND py.month=%s AND LOWER(py.status)='paid'
                         AND e.status != 'Terminated'
                       GROUP BY e.id,e.first_name,e.last_name,e.department ORDER BY employee_name LIMIT 50""",(tenant_id,month))
        if not rows:return f"No employees were paid in {p['label']}."
        listing="\n".join(f"• {r['employee_name']} — {_money(r['net_salary'])}" for r in rows)
        return f"{len(rows)} employee{'s were' if len(rows)!=1 else ' was'} paid in {p['label']}:\n{listing}"
    if kind == "records":
        rows=_query("""SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,
                              p.net_salary,p.status
                       FROM payroll p JOIN employees e ON e.id=p.employee_id AND e.tenant_id=p.tenant_id
                       WHERE p.tenant_id=%s AND p.month=%s AND e.status != 'Terminated'
                       ORDER BY employee_name LIMIT 50""",(tenant_id,month))
        if not rows:return f"No employees have payroll records for {p['label']}."
        listing="\n".join(f"• {r['employee_name']} — {r['status']} — {_money(r['net_salary'])}" for r in rows)
        return f"{len(rows)} employee{'s have' if len(rows)!=1 else ' has'} payroll records for {p['label']}:\n{listing}"
    if kind == "pending" or ("pending" in text.lower() and re.search(r"\b(show|which|who)\b",text.lower())):
        rows=_query("SELECT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,p.net_salary FROM payroll p JOIN employees e ON e.id=p.employee_id AND e.tenant_id=p.tenant_id WHERE p.tenant_id=%s AND p.month=%s AND LOWER(p.status)='pending' AND e.status != 'Terminated' ORDER BY e.first_name LIMIT 50",(tenant_id,month)); return (f"No payroll records are pending for {p['label']}." if not rows else f"{len(rows)} payroll records are pending for {p['label']}:\n{_names(rows)}")
    row=_query("SELECT COUNT(*) record_count,SUM(LOWER(status) IN ('generated','paid','finalized')) generated_count,SUM(LOWER(status)='pending') pending_count,COALESCE(SUM(basic_salary+hra+allowances),0) gross,COALESCE(SUM(pf_deduction+tds+deductions),0) total_deductions,COALESCE(SUM(net_salary),0) net FROM payroll WHERE tenant_id=%s AND month=%s",(tenant_id,month),True)
    if not row or not row['record_count']:return f"No payroll records have been generated for {p['label']} yet."
    return f"{p['label']} Payroll Summary\n\nEmployees / records: {row['record_count']}\nGenerated / finalized: {int(row['generated_count'] or 0)}\nPending: {int(row['pending_count'] or 0)}\nGross payroll: {_money(row['gross'])}\nTotal deductions: {_money(row['total_deductions'])}\nNet payroll: {_money(row['net'])}"


def _payroll_top_rows(tenant_id, month, limit, lowest=False):
    # Person-level payroll listings exclude deleted (soft-deleted/Terminated)
    # employees; money aggregates deliberately keep them for the ledger.
    return _query("SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,"
                  "SUM(p.net_salary) net_salary "
                  "FROM payroll p JOIN employees e ON e.id=p.employee_id AND e.tenant_id=p.tenant_id "
                  "WHERE p.tenant_id=%s AND p.month=%s AND e.status != 'Terminated' "
                  "GROUP BY e.id,e.first_name,e.last_name,e.department "
                  "ORDER BY net_salary " + ("ASC" if lowest else "DESC") + ",employee_name LIMIT "
                  + str(int(limit)), (tenant_id, month))


def _payroll_department_rows(tenant_id, month):
    return _query("SELECT COALESCE(NULLIF(e.department,''),'Unassigned') department,"
                  "COUNT(*) records,COALESCE(SUM(p.net_salary),0) net "
                  "FROM payroll p JOIN employees e ON e.id=p.employee_id AND e.tenant_id=p.tenant_id "
                  "WHERE p.tenant_id=%s AND p.month=%s "
                  "GROUP BY COALESCE(NULLIF(e.department,''),'Unassigned') ORDER BY net DESC,department", (tenant_id, month))


def _ranked_people(rows, amount_key):
    return "\n".join(
        str(index + 1) + ". " + str(r["employee_name"]) + (f" ({r['department']})" if r.get("department") else "")
        + " — " + _money(r[amount_key])
        for index, r in enumerate(rows))


def payroll_top(text, tenant_id):
    """Highest/lowest paid employees and salary ranking for the period month."""
    p = parse_period(text)
    lowest = bool(re.search(r"\b(?:lowest|bottom|minimum|least)\b", text, re.I))
    match = re.search(r"\btop\s+(\d{1,2})\b", text, re.I)
    if match:
        limit = max(1, min(int(match.group(1)), 50))
    elif re.search(r"\brank(?:ing)?\b", text, re.I):
        limit = 10
    elif re.search(r"\bemployees\b", text, re.I):
        limit = 5
    else:
        limit = 1
    rows = _payroll_top_rows(tenant_id, p["month"], limit, lowest=lowest)
    if not rows:
        return f"No payroll records were found for {p['label']}."
    if limit == 1 and len(rows) == 1:
        label = "Lowest paid employee" if lowest else "Highest paid employee"
        return f"{label} for {p['label']}:\n{_ranked_people(rows, 'net_salary')}"
    label = "Lowest paid employees" if lowest else "Top paid employees"
    return f"{label} for {p['label']}:\n{_ranked_people(rows, 'net_salary')}"


def payroll_by_department(text, tenant_id):
    """Net payroll grouped by department for the period month."""
    p = parse_period(text)
    rows = _payroll_department_rows(tenant_id, p["month"])
    if not rows:
        return f"No payroll records were found for {p['label']}."
    listing = "\n".join(f"• {r['department']}: {_money(r['net'])} ({r['records']} "
                        f"record{'s' if r['records'] != 1 else ''})" for r in rows)
    return f"Payroll by department for {p['label']}:\n{listing}"


def payroll_trend(text, tenant_id):
    """Net payroll totals for the last 6 months."""
    months = _recent_months(6)
    rows = _query("SELECT month,COUNT(*) records,COALESCE(SUM(net_salary),0) net FROM payroll "
                  "WHERE tenant_id=%s AND month IN (" + ",".join(["%s"] * len(months)) + ") "
                  "GROUP BY month ORDER BY month", (tenant_id, *months))
    if not rows:
        return "No payroll records were found for the last 6 months."
    listing = "\n".join(f"• {_month_label(r['month'])}: {_money(r['net'])} ({r['records']} "
                        f"record{'s' if r['records'] != 1 else ''})" for r in rows)
    return "Payroll trend (last 6 months):\n" + listing


_NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                 "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_MULTI_MONTH_RE = re.compile(r"\b(?:last|past|previous|recent|preceding)\s+(\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")\s+months?\b", re.I)


def _requested_month_count(text, default=6):
    """'last 6 months' / 'past three months' -> 6 / 3 (clamped to 1-24)."""
    match = _MULTI_MONTH_RE.search(text)
    if not match: return default
    raw = match.group(1).lower()
    count = int(raw) if raw.isdigit() else _NUMBER_WORDS[raw]
    return max(1, min(count, 24))


def _is_multi_month_payroll(text):
    value = text.lower()
    if not ("payroll" in value or "salary" in value or "salaries" in value or "paysli" in value): return False
    return bool(_MULTI_MONTH_RE.search(text)) or bool(re.search(r"\b(?:history|historical)\b", value))


def payroll_history(text, tenant_id):
    """Month-by-month payroll (paid vs pending) for the last N months."""
    count = _requested_month_count(text); months = _recent_months(count)
    rows = _query("SELECT month,COUNT(*) records,"
                  "SUM(LOWER(status)='paid') paid_count,"
                  "COALESCE(SUM(CASE WHEN LOWER(status)='paid' THEN net_salary END),0) paid_net,"
                  "COALESCE(SUM(net_salary),0) total_net FROM payroll "
                  "WHERE tenant_id=%s AND month IN (" + ",".join(["%s"] * len(months)) + ") "
                  "GROUP BY month ORDER BY month", (tenant_id, *months))
    by_month = {r["month"]: r for r in rows}
    if not by_month:
        return f"No payroll records were found for the last {count} month{'s' if count != 1 else ''}."
    lines = []
    for m in reversed(months):
        r = by_month.get(m)
        if not r:
            lines.append(f"• {_month_label(m)}: no payroll records")
            continue
        lines.append(f"• {_month_label(m)}: {int(r['paid_count'] or 0)} of {r['records']} paid — "
                     f"{_money(r['paid_net'])} paid (total payroll {_money(r['total_net'])})")
    total_paid = sum(float(r["paid_net"] or 0) for r in rows)
    return (f"Salary paid history (last {count} month{'s' if count != 1 else ''}, newest first):\n"
            + "\n".join(lines) + f"\n\nTotal salary paid: {_money(total_paid)}")


def payroll_comparison(text, tenant_id):
    """Current-month payroll versus the previous month, with the delta."""
    today = today_local()
    current_start = today.replace(day=1)
    prev_end = current_start - timedelta(days=1); prev_start = prev_end.replace(day=1)
    current_month = current_start.strftime("%Y-%m"); prev_month = prev_start.strftime("%Y-%m")
    rows = _query("SELECT month,COUNT(*) records,COALESCE(SUM(net_salary),0) net FROM payroll "
                  "WHERE tenant_id=%s AND month IN (%s,%s) GROUP BY month", (tenant_id, current_month, prev_month))
    by_month = {r["month"]: r for r in rows}
    current = by_month.get(current_month) or {"records": 0, "net": 0}
    previous = by_month.get(prev_month) or {"records": 0, "net": 0}
    delta = float(current["net"]) - float(previous["net"])
    if delta > 0: change = f"higher by {_money(delta)}"
    elif delta < 0: change = f"lower by {_money(abs(delta))}"
    else: change = "unchanged"
    return (f"Payroll comparison — {current_start.strftime('%B %Y')} vs {prev_start.strftime('%B %Y')}:\n"
            f"{current_start.strftime('%B %Y')}: {_money(current['net'])} ({current['records']} records)\n"
            f"{prev_start.strftime('%B %Y')}: {_money(previous['net'])} ({previous['records']} records)\n"
            f"Change: {change}")


def payroll_total_paid(text, tenant_id):
    """Total disbursed salary for the period month from the payments ledger."""
    p = parse_period(text)
    row = _query("SELECT COUNT(*) payment_count,COALESCE(SUM(net_salary),0) total FROM payments "
                 "WHERE tenant_id=%s AND month=%s AND LOWER(status)='paid'", (tenant_id, p["month"]), True)
    if not row or not row["payment_count"]:
        return f"No salary payments were disbursed in {p['label']}."
    return (f"Total salary disbursed in {p['label']}: {_money(row['total'])} across "
            f"{row['payment_count']} paid payment{'s' if row['payment_count'] != 1 else ''}.")


def payroll_generated_today(text, tenant_id):
    """Payroll records created today with their net total."""
    today = today_local()
    row = _query("SELECT COUNT(*) record_count,COALESCE(SUM(net_salary),0) net,"
                 "COALESCE(SUM(LOWER(status)='pending'),0) pending "
                 "FROM payroll WHERE tenant_id=%s AND DATE(created_at)=%s", (tenant_id, today), True)
    label = today.strftime("%B %d, %Y")
    if not row or not row["record_count"]:
        return f"No payroll records were generated today ({label})."
    return (f"Payroll generated today ({label}): {row['record_count']} "
            f"record{'s' if row['record_count'] != 1 else ''} totaling {_money(row['net'])} "
            f"({int(row['pending'] or 0)} still pending).")


def payroll_analytics_report(text, tenant_id):
    """Consolidated payroll analytics: summary, department split, top earners."""
    p = parse_period(text)
    summary = _query("SELECT COUNT(*) record_count,SUM(LOWER(status) IN ('generated','paid','finalized')) generated_count,"
                     "SUM(LOWER(status)='pending') pending_count,"
                     "COALESCE(SUM(basic_salary+hra+allowances),0) gross,"
                     "COALESCE(SUM(pf_deduction+tds+deductions),0) total_deductions,"
                     "COALESCE(SUM(net_salary),0) net "
                     "FROM payroll WHERE tenant_id=%s AND month=%s", (tenant_id, p["month"]), True)
    if not summary or not summary["record_count"]:
        return f"No payroll records have been generated for {p['label']} yet."
    lines = [f"{p['label']} Payroll Analytics",
             f"Employees / records: {summary['record_count']}",
             f"Generated / finalized: {int(summary['generated_count'] or 0)}",
             f"Pending: {int(summary['pending_count'] or 0)}",
             f"Gross payroll: {_money(summary['gross'])}",
             f"Total deductions: {_money(summary['total_deductions'])}",
             f"Net payroll: {_money(summary['net'])}"]
    departments = _payroll_department_rows(tenant_id, p["month"])
    if departments:
        lines.append("")
        lines.append("Payroll by department:")
        lines.extend(f"• {r['department']}: {_money(r['net'])}" for r in departments)
    top = _payroll_top_rows(tenant_id, p["month"], 5)
    if top:
        lines.append("")
        lines.append("Top paid employees:")
        lines.append(_ranked_people(top, "net_salary"))
    return "\n".join(lines)


def resignations(kind,text,tenant_id):
    p=parse_period(text)
    # Status lifecycle: Pending -> Notice Period (admin approve) -> Resigned
    # (scheduler auto-process); Pending -> Rejected. "Approved" resignations
    # are therefore rows in Notice Period or Resigned state ('approved' kept
    # for legacy rows).
    if kind=="notice": clause="LOWER(TRIM(r.status))='notice period' AND r.notice_period_end_date>=CURDATE()"; params=(tenant_id,)
    elif kind=="month": clause="r.applied_date BETWEEN %s AND %s"; params=(tenant_id,p['start'],p['end'])
    elif kind=="relieved": clause="LOWER(TRIM(r.status)) IN ('resigned','relieved')"; params=(tenant_id,)
    elif kind=="approved": clause="LOWER(TRIM(r.status)) IN ('approved','notice period','resigned')"; params=(tenant_id,)
    elif kind=="rejected": clause="LOWER(TRIM(r.status))='rejected'"; params=(tenant_id,)
    else: clause="LOWER(TRIM(r.status))='pending'"; params=(tenant_id,)
    rows=_query("SELECT e.id employee_id,CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,r.status,r.applied_date,r.notice_period_end_date FROM resignation_requests r JOIN employees e ON e.id=r.employee_id AND e.tenant_id=r.tenant_id WHERE r.tenant_id=%s AND "+clause+" ORDER BY r.applied_date DESC,r.id DESC LIMIT 50",params)
    if kind in ("month", "approved", "relieved"): rows = _unique_employees(rows)
    label=("serving notice" if kind=="notice" else "approved resignations" if kind=="approved"
           else "relieved employees" if kind=="relieved"
           else "rejected resignations" if kind=="rejected"
           else "pending resignations" if kind=="pending" else "resignations")
    if re.search(r"\bhow many\b",text.lower()):return f"There are {len(rows)} {label}."
    return (f"No {label} found." if not rows else f"{len(rows)} {label}:\n{_names(rows)}")


def resignation_analytics(text, tenant_id):
    """Resignation funnel: applied this month plus counts by lifecycle status."""
    p = parse_period(text)
    row = _query("SELECT SUM(LOWER(TRIM(status))='pending') pending_count,"
                 "SUM(LOWER(TRIM(status)) IN ('approved','notice period','resigned')) approved_count,"
                 "SUM(LOWER(TRIM(status))='rejected') rejected_count,"
                 "SUM(applied_date BETWEEN %s AND %s) applied_month "
                 "FROM resignation_requests WHERE tenant_id=%s",
                 (p["start"], p["end"], tenant_id), True)
    return (f"Resignation analytics — {p['label']}\n\n"
            f"Applied this month: {int(row['applied_month'] or 0)}\n"
            f"Pending: {int(row['pending_count'] or 0)}\n"
            f"Approved: {int(row['approved_count'] or 0)}\n"
            f"Rejected: {int(row['rejected_count'] or 0)}")


def resignation_attrition_trend(text, tenant_id):
    """Monthly attrition (approved resignations) against new joiners, last 6 months."""
    start = _months_back_start(6)
    exits = _query("SELECT DATE_FORMAT(r.applied_date,'%Y-%m') month,COUNT(*) exits "
                   "FROM resignation_requests r WHERE r.tenant_id=%s "
                   "AND LOWER(TRIM(r.status)) IN ('approved','notice period','resigned') "
                   "AND r.applied_date >= %s GROUP BY DATE_FORMAT(r.applied_date,'%Y-%m')",
                   (tenant_id, start))
    joiners = _query("SELECT DATE_FORMAT(joining_date,'%Y-%m') month,COUNT(*) joiners FROM employees "
                     "WHERE tenant_id=%s AND joining_date >= %s AND joining_date <= %s "
                     "GROUP BY DATE_FORMAT(joining_date,'%Y-%m') ORDER BY month",
                     (tenant_id, start, today_local()))
    exit_map = {r["month"]: int(r["exits"]) for r in exits}
    joiner_map = {r["month"]: int(r["joiners"]) for r in joiners}
    lines = ["Attrition trend (last 6 months):"]
    lines.extend(f"• {_month_label(m)}: {exit_map.get(m, 0)} exits, {joiner_map.get(m, 0)} joiners"
                 for m in _recent_months(6))
    return "\n".join(lines)


def _tenant_identity_fallback(text, tenant_id):
    """Own-tenant registered identity (the `tenants` row) when the detailed
    company profile has not been saved yet. Reads only the session tenant."""
    tenant = _query("SELECT name,slug,country,timezone,currency FROM tenants WHERE id=%s",
                    (tenant_id,), True)
    value = text.lower()
    if re.search(r"\bshift\s+(?:configuration|timings?|hours)\b|\bworking\s+hours?\b", value):
        return ("No shift configuration has been set for this organization yet. "
                "Save shift hours in Settings → Company Profile and ask again.")
    if re.search(r"\bbranches\b|\bbranch offices?\b|\blocations?\b", value):
        message = "Branch and location details are not tracked separately in the system."
        if tenant:
            message += f" Registered organization: {tenant['name']}"
            if tenant.get("country"):
                message += f" ({tenant['country']})"
            message += "."
        return message + " Save the head-office address in Settings → Company Profile."
    lines = ["No company profile has been configured for this organization yet."]
    if tenant:
        lines.append(f"Organization: {tenant['name']}")
        if tenant.get("country"):
            lines.append(f"Country: {tenant['country']}")
        if tenant.get("timezone"):
            lines.append(f"Timezone: {tenant['timezone']}")
        if tenant.get("currency"):
            lines.append(f"Currency: {tenant['currency']}")
    lines.append("Open Settings → Company Profile, complete the details and save, "
                 "then ask again.")
    return "\n".join(lines)


def company_info(text, tenant_id):
    """Tenant-scoped company profile facts from the company_profile record."""
    row = _query("SELECT company_name,address,contact,tax_id,support_email,shift_start,shift_end FROM company_profile WHERE tenant_id=%s ORDER BY id DESC LIMIT 1", (tenant_id,), True)
    if not row:
        return _tenant_identity_fallback(text, tenant_id)
    value = text.lower()
    if re.search(r"\bbranches\b|\bbranch offices?\b|\blocations?\b", value):
        return ("Branch and location details are not tracked separately in the system. "
                "Registered office address on file: " + str(row.get("address") or "not set") + ".")
    if re.search(r"\bshift\s+(?:configuration|timings?|hours)\b|\bworking\s+hours?\b", value):
        if row.get("shift_start") and row.get("shift_end"):
            return ("Shift configuration / working hours:\n"
                    "Shift start: " + str(row["shift_start"])[:5] + "\n"
                    "Shift end: " + str(row["shift_end"])[:5])
        return "No shift configuration has been set for this organization yet."
    lines = ["Company: " + str(row.get("company_name") or "")]
    if row.get("address"): lines.append("Address: " + str(row["address"]))
    if row.get("contact"): lines.append("Contact: " + str(row["contact"]))
    if row.get("tax_id"): lines.append("Tax ID: " + str(row["tax_id"]))
    if row.get("support_email"): lines.append("Support email: " + str(row["support_email"]))
    if row.get("shift_start") and row.get("shift_end"):
        lines.append("Shift hours: " + str(row["shift_start"])[:5] + " - " + str(row["shift_end"])[:5])
    return "\n".join(lines)


def attendance_ranking(kind, text, tenant_id):
    """Rank employees by recorded absent/late days inside the requested period."""
    p = parse_period(text)
    status_value = "absent" if kind == "absent" else "late"
    rows = _query("SELECT CONCAT(e.first_name,' ',e.last_name) employee_name, e.department, COUNT(a.id) days FROM attendance a JOIN employees e ON e.id=a.employee_id AND e.tenant_id=a.tenant_id WHERE a.tenant_id=%s AND a.date BETWEEN %s AND %s AND LOWER(TRIM(a.status))=%s GROUP BY e.id,e.first_name,e.last_name,e.department ORDER BY days DESC, employee_name LIMIT 10", (tenant_id, p["start"], p["end"], status_value))
    noun = "absent" if kind == "absent" else "late"
    if not rows:
        return "No " + noun + " attendance records were found during " + p["label"] + "."
    listing = "\n".join(str(index + 1) + ". " + str(r["employee_name"]) + " (" + str(r.get("department") or "-") + ") - " + str(r["days"]) + (" day" if r["days"] == 1 else " days") for index, r in enumerate(rows))
    return "Attendance ranking - most " + noun + " employees during " + p["label"] + ":\n" + listing


def attendance_ranking_least(kind, text, tenant_id):
    """Rank employees by fewest absence/late days (or punctuality) in the period."""
    p = parse_period(text)
    if kind == "punctual":
        column = "SUM(LOWER(TRIM(a.status))='late')"; heading = "Most punctual employees"
        noun = "late day"
    elif kind == "least_late":
        column = "SUM(LOWER(TRIM(a.status))='late')"; heading = "Employees with the fewest late days"
        noun = "late day"
    else:
        column = "SUM(LOWER(TRIM(a.status))='absent')"; heading = "Employees with the fewest absences"
        noun = "absence"
    rows = _query("SELECT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,"
                  "COUNT(a.id) recorded_days," + column + " days "
                  "FROM attendance a JOIN employees e ON e.id=a.employee_id AND e.tenant_id=a.tenant_id "
                  "WHERE a.tenant_id=%s AND a.date BETWEEN %s AND %s "
                  "GROUP BY e.id,e.first_name,e.last_name,e.department "
                  "HAVING COUNT(a.id)>0 ORDER BY days ASC,recorded_days DESC,employee_name LIMIT 10",
                  (tenant_id, p["start"], p["end"]))
    if not rows:
        return f"No attendance records were found during {p['label']}."
    listing = "\n".join(str(index + 1) + ". " + str(r["employee_name"])
                        + (f" ({r['department']})" if r.get("department") else "")
                        + " - " + str(r["days"]) + " " + noun + ("" if r["days"] == 1 else "s")
                        for index, r in enumerate(rows))
    return heading + " during " + p["label"] + ":\n" + listing


def attendance_trend(text, tenant_id):
    """Monthly present/absent/late attendance counts for the last 6 months."""
    rows = _query("SELECT DATE_FORMAT(a.date,'%Y-%m') month,"
                  "SUM(LOWER(TRIM(a.status)) IN ('present','active','wfh','late')) present,"
                  "SUM(LOWER(TRIM(a.status))='absent') absent,"
                  "SUM(LOWER(TRIM(a.status))='late') late "
                  "FROM attendance a WHERE a.tenant_id=%s AND a.date >= %s "
                  "GROUP BY DATE_FORMAT(a.date,'%Y-%m') ORDER BY month", (tenant_id, _months_back_start(6)))
    if not rows:
        return "No attendance records were found for the last 6 months."
    listing = "\n".join(f"• {_month_label(r['month'])}: {int(r['present'] or 0)} present, "
                        f"{int(r['absent'] or 0)} absent, {int(r['late'] or 0)} late" for r in rows)
    return "Attendance trend (last 6 months):\n" + listing


def attendance_by_department(text, tenant_id):
    """Present/absent/late attendance volume grouped by department for the period."""
    p = parse_period(text)
    rows = _query("SELECT COALESCE(NULLIF(e.department,''),'Unassigned') department,"
                  "SUM(LOWER(TRIM(a.status)) IN ('present','active','wfh','late')) present,"
                  "SUM(LOWER(TRIM(a.status))='absent') absent,"
                  "SUM(LOWER(TRIM(a.status))='late') late "
                  "FROM attendance a JOIN employees e ON e.id=a.employee_id AND e.tenant_id=a.tenant_id "
                  "WHERE a.tenant_id=%s AND a.date BETWEEN %s AND %s "
                  "GROUP BY COALESCE(NULLIF(e.department,''),'Unassigned') ORDER BY department",
                  (tenant_id, p["start"], p["end"]))
    if not rows:
        return f"No attendance records were found during {p['label']}."
    listing = "\n".join(f"• {r['department']}: {int(r['present'] or 0)} present, "
                        f"{int(r['absent'] or 0)} absent, {int(r['late'] or 0)} late" for r in rows)
    return f"Attendance by department for {p['label']}:\n{listing}"


def attendance_comparison(text, tenant_id):
    """Current-month attendance volumes versus the previous month."""
    today = today_local()
    current_start = today.replace(day=1)
    prev_end = current_start - timedelta(days=1); prev_start = prev_end.replace(day=1)
    current_end = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
    rows = _query("SELECT DATE_FORMAT(a.date,'%Y-%m') month,"
                  "SUM(LOWER(TRIM(a.status)) IN ('present','active','wfh','late')) present,"
                  "SUM(LOWER(TRIM(a.status))='absent') absent,"
                  "SUM(LOWER(TRIM(a.status))='late') late "
                  "FROM attendance a WHERE a.tenant_id=%s AND a.date BETWEEN %s AND %s "
                  "GROUP BY DATE_FORMAT(a.date,'%Y-%m') ORDER BY month",
                  (tenant_id, prev_start, current_end))
    by_month = {r["month"]: r for r in rows}
    current = by_month.get(current_start.strftime("%Y-%m")) or {}
    previous = by_month.get(prev_start.strftime("%Y-%m")) or {}

    def _cmp_line(label, row):
        return (f"{label}: {int(row.get('present') or 0)} present, "
                f"{int(row.get('absent') or 0)} absent, {int(row.get('late') or 0)} late")
    return ("Attendance comparison:\n"
            + _cmp_line(current_start.strftime("%B %Y") + " (to date)", current) + "\n"
            + _cmp_line(prev_start.strftime("%B %Y"), previous))


def _shift_hours(tenant_id):
    """Configured shift length in hours from company_profile (default 9)."""
    row = _query("SELECT shift_start,shift_end FROM company_profile WHERE tenant_id=%s "
                 "ORDER BY id DESC LIMIT 1", (tenant_id,), True)
    try:
        start = str(row.get("shift_start") or "")[:5] if row else ""
        end = str(row.get("shift_end") or "")[:5] if row else ""
        sh, sm = (int(part) for part in start.split(":")) if start else (9, 0)
        eh, em = (int(part) for part in end.split(":")) if end else (18, 0)
        hours = (eh * 60 + em - sh * 60 - sm) / 60.0
        return (hours if hours > 0 else 9.0), (start or "09:00"), (end or "18:00")
    except (ValueError, AttributeError):
        return 9.0, "09:00", "18:00"


def attendance_overtime(text, tenant_id):
    """Overtime hours per employee (recorded day hours beyond the configured shift)."""
    p = parse_period(text)
    shift_hours, shift_start, shift_end = _shift_hours(tenant_id)
    rows = _query("SELECT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,"
                  "SUM(GREATEST(COALESCE(a.total_hours,0) - %s, 0)) overtime_hours,"
                  "SUM(a.total_hours > %s) overtime_days "
                  "FROM attendance a JOIN employees e ON e.id=a.employee_id AND e.tenant_id=a.tenant_id "
                  "WHERE a.tenant_id=%s AND a.date BETWEEN %s AND %s "
                  "GROUP BY e.id,e.first_name,e.last_name,e.department "
                  "HAVING overtime_days > 0 ORDER BY overtime_hours DESC,employee_name LIMIT 10",
                  (shift_hours, shift_hours, tenant_id, p["start"], p["end"]))
    if not rows:
        return (f"No overtime was recorded during {p['label']} "
                f"(shift {shift_start}-{shift_end}).")
    listing = "\n".join(
        str(index + 1) + ". " + str(r["employee_name"])
        + (f" ({r['department']})" if r.get("department") else "")
        + " — " + str(round(float(r["overtime_hours"] or 0), 2)) + " overtime hours across "
        + str(int(r["overtime_days"] or 0)) + (" day" if int(r["overtime_days"] or 0) == 1 else " days")
        for index, r in enumerate(rows))
    return (f"Overtime report for {p['label']} (shift {shift_start}-{shift_end}):\n{listing}")


def attendance_shift_report(text, tenant_id):
    """Shift configuration plus on-time/late/absent day distribution for the period."""
    p = parse_period(text)
    _, shift_start, shift_end = _shift_hours(tenant_id)
    row = _query("SELECT COUNT(*) records,"
                 "SUM(LOWER(TRIM(a.status)) IN ('present','active','wfh')) on_time,"
                 "SUM(LOWER(TRIM(a.status))='late') late,"
                 "SUM(LOWER(TRIM(a.status))='absent') absent "
                 "FROM attendance a WHERE a.tenant_id=%s AND a.date BETWEEN %s AND %s",
                 (tenant_id, p["start"], p["end"]), True)
    return (f"Shift report for {p['label']}\n\n"
            f"Shift hours: {shift_start} - {shift_end}\n"
            f"On-time days: {int(row['on_time'] or 0)}\n"
            f"Late days: {int(row['late'] or 0)}\n"
            f"Absent days: {int(row['absent'] or 0)}")


def attendance_anomalies(text, tenant_id):
    """Worked days with a missing check-in or check-out timestamp in the period."""
    p = parse_period(text)
    rows = _query("SELECT CONCAT(e.first_name,' ',e.last_name) employee_name,e.department,a.date,"
                  "a.check_in_time,a.check_out_time "
                  "FROM attendance a JOIN employees e ON e.id=a.employee_id AND e.tenant_id=a.tenant_id "
                  "WHERE a.tenant_id=%s AND a.date BETWEEN %s AND %s "
                  "AND LOWER(TRIM(a.status)) IN ('present','active','late') "
                  "AND (a.check_in_time IS NULL OR a.check_out_time IS NULL) "
                  "ORDER BY a.date,e.first_name LIMIT 10", (tenant_id, p["start"], p["end"]))
    if not rows:
        return f"No attendance anomalies were found during {p['label']}."
    listing = "\n".join(
        "• " + str(r["employee_name"]) + (f" ({r['department']})" if r.get("department") else "")
        + " — " + str(r["date"]) + ": "
        + ("missing check-in" if r.get("check_in_time") is None else "missing check-out")
        for r in rows)
    return f"Attendance anomalies during {p['label']}:\n{listing}"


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


def _pending_count(table, status_clause, params):
    row = _query(f"SELECT COUNT(*) total FROM {table} WHERE " + status_clause, params, True)
    return int((row or {}).get("total") or 0)


def hr_dashboard_report(tenant_id, can):
    """Consolidated executive HR dashboard. Sections follow the same permission
    model as the underlying live intents (workforce_summary pattern)."""
    today = today_local()
    total = _query("SELECT COUNT(*) total FROM employees WHERE tenant_id=%s AND status!='Terminated'", (tenant_id,), True)
    snapshot = _query("SELECT COUNT(DISTINCT CASE WHEN LOWER(TRIM(a.status)) IN ('present','active','wfh','late') THEN e.id END) present,"
                      "COUNT(DISTINCT CASE WHEN LOWER(TRIM(a.status))='late' THEN e.id END) late,"
                      "COUNT(DISTINCT CASE WHEN l.id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late')) THEN e.id END) on_leave,"
                      "COUNT(DISTINCT CASE WHEN l.id IS NULL AND NOT EXISTS (SELECT 1 FROM attendance ap WHERE ap.tenant_id=e.tenant_id AND ap.employee_id=e.id AND ap.date=%s AND LOWER(TRIM(ap.status)) IN ('present','active','wfh','late')) THEN e.id END) absent "
                      "FROM employees e LEFT JOIN attendance a ON a.employee_id=e.id AND a.tenant_id=e.tenant_id AND a.date=%s "
                      "LEFT JOIN leave_requests l ON l.employee_id=e.id AND l.tenant_id=e.tenant_id AND LOWER(TRIM(l.status))='approved' AND %s BETWEEN l.start_date AND l.end_date "
                      "WHERE e.tenant_id=%s AND LOWER(TRIM(e.status))='active'", (today, today, today, today, tenant_id), True)
    parts = ["HR Dashboard",
             f"Total Employees: {int(total['total'])}\n"
             f"Present: {int(snapshot['present'] or 0)}\n"
             f"Absent: {int(snapshot['absent'] or 0)}\n"
             f"On Leave: {int(snapshot['on_leave'] or 0)}\n"
             f"Late: {int(snapshot['late'] or 0)}"]
    if can("leave.approve") or can("reports.read"):
        pending_leave = _pending_count("leave_requests", "tenant_id=%s AND LOWER(TRIM(status))='pending'", (tenant_id,))
        parts.append(f"Pending Leave Requests: {pending_leave}\nPending Approvals: {pending_leave}")
    if can("employee.read") or can("reports.read"):
        pending_resignations = _pending_count("resignation_requests", "tenant_id=%s AND LOWER(status)='pending'", (tenant_id,))
        parts.append(f"Pending Resignations: {pending_resignations}")
    if can("payroll.read") or can("reports.read"):
        month = today.strftime("%Y-%m")
        payroll_row = _query("SELECT SUM(LOWER(status) IN ('generated','paid','finalized')) generated_count,"
                             "SUM(LOWER(status)='pending') pending_count "
                             "FROM payroll WHERE tenant_id=%s AND month=%s", (tenant_id, month), True)
        parts.append(f"Payroll Generated: {int((payroll_row or {}).get('generated_count') or 0)}\n"
                     f"Payroll Pending: {int((payroll_row or {}).get('pending_count') or 0)}")
    month_start = today.replace(day=1)
    month_end = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
    joiners = _query("SELECT COUNT(*) total FROM employees WHERE tenant_id=%s AND joining_date BETWEEN %s AND %s",
                     (tenant_id, month_start, month_end), True)
    parts.append(f"New Joiners This Month: {int(joiners['total'])}")
    return "\n\n".join(parts)


def hr_alerts_report(tenant_id, can):
    """Executive alerts: counts that typically need attention today."""
    today = today_local()
    month_start = today.replace(day=1)
    alerts = []
    if can("employee.read") or can("reports.read"):
        pending_resignations = _pending_count("resignation_requests", "tenant_id=%s AND LOWER(status)='pending'", (tenant_id,))
        alerts.append(f"• Pending resignations: {pending_resignations}")
    if can("leave.approve") or can("reports.read"):
        pending_leave = _pending_count("leave_requests", "tenant_id=%s AND LOWER(TRIM(status))='pending'", (tenant_id,))
        alerts.append(f"• Pending leave approvals: {pending_leave}")
    if can("reports.read"):
        repeated = _query("SELECT COUNT(*) total FROM (SELECT a.employee_id FROM attendance a "
                          "WHERE a.tenant_id=%s AND a.date BETWEEN %s AND %s AND LOWER(TRIM(a.status))='absent' "
                          "GROUP BY a.employee_id HAVING COUNT(*) >= 2) repeated_absences",
                          (tenant_id, month_start, today), True)
        alerts.append(f"• Employees absent multiple days: {int((repeated or {}).get('total') or 0)}")
    if can("payroll.read") or can("reports.read"):
        pending_payroll = _pending_count("payroll", "tenant_id=%s AND month=%s AND LOWER(status)='pending'",
                                         (tenant_id, month_start.strftime("%Y-%m")))
        alerts.append(f"• Payroll pending: {pending_payroll}")
    if not alerts:
        return "No alerts are available for your permissions."
    return "HR Alerts\n\n" + "\n".join(alerts)


LIVE_DATA_INTENTS = [
 Intent("company_policy","policies",("policies.read",),_company_policy_question,policy),
 Intent("next_holiday","holidays",("employee.self.read","reports.read"),lambda s:bool(re.search(r"\bnext\s+(?:company\s+)?holiday\b|\bwhen\s+is\s+.*\bholiday\b",s,re.I)),next_holiday),
 Intent("own_leave_balance","leave",("employee.self.read",),lambda s:bool(re.search(r"\b(?:my|i|i've|i have)\b.*\b(?:leave|leaves|pto)\b.*\b(?:balance|left|remaining|available)\b|\bhow many\b.*\b(?:leave|leaves|pto)\b.*\b(?:do i have|left|remaining)\b",s,re.I)),own_leave_balance),
 Intent("own_attendance","attendance",("employee.self.read",),lambda s:bool(re.search(
     r"\bmy\s+attendance\b|\battendance\b.*\b(?:for me|of mine)\b"
     r"|\bmy\s+(?:total\s+)?(?:working|worked|work)\s+(?:hours?|time)\b"
     r"|\bhow\s+(?:many|much)\s+hours?\s+(?:did|have)\s+i\s+work(?:ed)?\b"
     r"|\b(?:total\s+)?hours?\s+i\s+(?:worked|have worked)\b",s,re.I)),own_attendance),
 Intent("own_tasks","tasks",("employee.self.read",),lambda s:bool(re.search(r"\bmy\b.*\b(?:tasks?|todos?|deliverables?)\b|\b(?:tasks?|todos?|deliverables?)\b.*\b(?:assigned to me|for me)\b",s,re.I)),own_tasks),
 Intent("attendance_all_employees","attendance",("reports.read","employee.read"),lambda s:bool(re.search(r"\battendance\b",s,re.I)) and _not_policy(s) and bool(re.search(r"\b(?:all|every|each)\s+(?:the\s+)?(?:employees?|staff|people|members)\b|\b(?:employees?|staff)[- ]?wise\b|\bevery(?:one|body)\b|\bmonth(?:ly)?\s+(?:attendance|report)\b|\b(?:attendance\s+(?:details?|report|summary)\s+(?:for|of|in)\s+(?:the\s+)?(?:month\s+of\s+)?(?:January|February|March|April|May|June|July|August|September|October|November|December)\b)",s,re.I)) and not _extract_attendance_name(s),attendance_all_employees),
 Intent("employee_attendance_detail","attendance",("reports.read","employee.read"),lambda s:bool(_extract_attendance_name(s)) and _not_policy(s),employee_attendance_detail),
 Intent("employee_leave_detail","leave",("leave.approve","reports.read"),lambda s:bool(_extract_employee_name(s)) and _not_policy(s),employee_leave_detail),
 Intent("leave_by_type","leave",("leave.approve","reports.read"),lambda s:bool(re.search(r"\bleaves?\s+(?:by|per|wise)\s*(?:type|category)\b|\b(?:type|category)[- ]?wise\s+leaves?\b|\bleave\s+types?\s+(?:breakdown|summary|report|wise)\b",s,re.I)),leave_by_type),
 Intent("leave_requests_detail","leave",("leave.approve","reports.read"),lambda s:_not_policy(s) and (_is_permission_text(s) or bool(_status_from_text(s)) or _has_date_period(s) or bool(re.search(r"(?:sick|casual|annual|earned|maternity|paternity|unpaid)",s,re.I))) and bool(re.search(r"\b(?:leave|permission)s?\s+requests?\b|\brequests?\s+for\s+(?:leave|permission)s?\b|\b(?:sick|casual|annual|earned|maternity|paternity|unpaid)\s+leaves?\s+requests?\b",s,re.I) or (_is_permission_text(s) and re.search(r"\b(?:leaves?|requests?|pending|approved|rejected|today|how many|show|list|who)\b",s,re.I))),lambda s,t:leave_requests_detail(s if (_status_from_text(s) or _is_permission_text(s)) else s+" pending",t)),
 Intent("workforce_summary","dashboard",("reports.read",),lambda s:re.search(r"workforce summary|today.?s hr summary|what.?s happening today",s,re.I),None),
 Intent("hr_dashboard","dashboard",("reports.read",),lambda s:re.search(r"\b(?:hr|workforce|management|organization|organisation)\s+dashboard\b|\b(?:organization|organisation)\s+summary\b|\bdaily\s+hr\s+report\b|\bexecutive\s+summary\b|\boperational\s+health\b",s,re.I),None),
 Intent("hr_alerts","dashboard",("reports.read",),lambda s:re.search(r"\bneeds?\s+(?:my\s+)?attention\b|\b(?:hr|workforce)\s+alerts?\b|\bcritical\s+(?:issues|actions)\b|\bworkforce\s+risks?\b",s,re.I),None),
 Intent("company_profile","company",("tenant.settings.read",),lambda s:("company profile" in s.lower() or "organization profile" in s.lower() or "about company" in s.lower() or "about the company" in s.lower() or "company information" in s.lower() or "company details" in s.lower() or "company info" in s.lower() or (re.search(r"\bbranches\b|\bbranch offices?\b|\blocations?\b|\bworking\s+hours?\b|\bshift\s+(?:configuration|timings?|hours)\b",s,re.I) and "policy" not in s.lower() and "handbook" not in s.lower())),company_info),
 Intent("attendance_after_time","attendance",("reports.read",),lambda s:re.search(r"\b(came|report(?:s|ed|ing)?|checked in|late)\b.*\bafter\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?\b",s,re.I),attendance_after),
 Intent("attendance_detailed","attendance",("reports.read",),lambda s:((re.search(r"show today.?s? attendance|show today attendance",s,re.I) and "summary" not in s.lower()) or (_has_date_period(s) and "present" in s.lower() and "absent" in s.lower())),lambda s,t:attendance("detailed",s,t)),
 Intent("attendance_summary","attendance",("reports.read",),lambda s:re.search(r"(?:today.?s|attendance) (?:attendance )?summary|show today.?s attendance|^today.?s attendance$",s,re.I),lambda s,t:attendance("summary",s,t,include_names=True)),
 Intent("attendance_ranking_least","attendance",("reports.read",),lambda s:re.search(r"\bpunctual\b|\bleast\s+(?:absent|late|absence|lateness)\b",s,re.I),lambda s,t:attendance_ranking_least("punctual" if "punctual" in s.lower() else ("least_late" if "late" in s.lower() else "least_absent"),s,t)),
 Intent("attendance_trend","attendance",("reports.read",),lambda s:("attendance" in s.lower() and "trend" in s.lower()),attendance_trend),
 Intent("attendance_by_department","attendance",("reports.read",),lambda s:("attendance" in s.lower() and re.search(r"\bdepartments?\b",s,re.I)),attendance_by_department),
 Intent("attendance_comparison","attendance",("reports.read",),lambda s:("attendance" in s.lower() and re.search(r"\bcompar",s,re.I)),attendance_comparison),
 Intent("attendance_overtime","attendance",("reports.read",),lambda s:("overtime" in s.lower() and "policy" not in s.lower() and "handbook" not in s.lower()),attendance_overtime),
 Intent("attendance_shift_report","attendance",("reports.read",),lambda s:(re.search(r"\bshifts?\b",s,re.I) and re.search(r"\breports?\b",s,re.I) and "policy" not in s.lower() and "handbook" not in s.lower()),attendance_shift_report),
 Intent("attendance_anomalies","attendance",("reports.read",),lambda s:(re.search(r"\banomal",s,re.I) and "policy" not in s.lower() and "handbook" not in s.lower()),attendance_anomalies),
 Intent("attendance_freq_absent","attendance",("reports.read",),lambda s:("frequent" in s.lower() or "frequently" in s.lower() or "highest" in s.lower() or "ranking" in s.lower() or "rank" in s.lower() or "most absent" in s.lower()) and ("absent" in s.lower() or "absentee" in s.lower() or "attendance" in s.lower()),lambda s,t:attendance_ranking("absent",s,t)),
 Intent("attendance_freq_late","attendance",("reports.read",),lambda s:"late" in s.lower() and ("frequent" in s.lower() or "frequently" in s.lower() or ("attendance" in s.lower() and "report" in s.lower()) or "most late" in s.lower()),lambda s,t:attendance_ranking("late",s,t)),
 Intent("attendance_late_days","attendance",("reports.read",),lambda s:("late" in s.lower() or "latecomer" in s.lower()) and _range_days(s) is not None,lambda s,t:attendance_last_days("late",s,t)),
 Intent("attendance_absent_days","attendance",("reports.read",),lambda s:("absent" in s.lower() or "not checked in" in s.lower()) and _range_days(s) is not None,lambda s,t:attendance_last_days("absent",s,t)),
 Intent("attendance_present_days","attendance",("reports.read",),lambda s:("present" in s.lower() or "wfh" in s.lower() or "working from home" in s.lower()) and _range_days(s) is not None,lambda s,t:attendance_last_days("present" if "present" in s.lower() else "wfh",s,t)),
 Intent("attendance_late","attendance",("reports.read",),lambda s:"late" in s.lower() and _has_date_period(s),lambda s,t:attendance("late",s,t)),
 Intent("attendance_wfh","attendance",("reports.read",),lambda s:re.search(r"\b(wfh|work(?:ing)? from home|remote work)\b",s,re.I) and (_has_date_period(s) or "report" in s.lower()),lambda s,t:attendance("wfh",s,t)),
 Intent("attendance_present","attendance",("reports.read",),lambda s:"present" in s.lower() and _has_date_period(s),lambda s,t:attendance("present",s,t)),
 Intent("attendance_absent","attendance",("reports.read",),lambda s:("absent" in s.lower() or "not checked in" in s.lower()) and _has_date_period(s),lambda s,t:attendance("absent",s,t)),
 Intent("attendance_report","attendance",("reports.read",),lambda s:("attendance" in s.lower() or "day-wise" in s.lower() or "daily" in s.lower() or "timesheet" in s.lower() or "register" in s.lower()),lambda s,t:attendance("detailed",s,t)),
 # Payroll department split must win over the employee headcount listing for
 # queries like "payroll by department" (requires a payroll/salary noun, so
 # headcount questions like "employees by department" are unaffected).
 Intent("payroll_by_department","payroll",("payroll.read","reports.read"),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and re.search(r"\bdepartments?\b",s,re.I),payroll_by_department),
 # Same precedence rule for the department leave report ("leave by department").
 Intent("leave_department_report","leave",("leave.approve","reports.read"),lambda s:re.search(r"\bdepartments?\b",s,re.I) and ("leave" in s.lower() or "pto" in s.lower()),lambda s,t:leave_by_department(s,t)),
 Intent("employee_departments","employees",("employee.read","reports.read"),lambda s:(re.search(r"\b(show|view|list|available)\b.*\bdepartments?\b|\bdepartments?\b.*\b(list|available|summary|headcount|wise|listings?)\b",s,re.I) or "each department" in s.lower() or "by department" in s.lower()),lambda s,t:employees("departments",s,t)),
 Intent("employee_department","employees",("employee.read",),lambda s:re.search(r"employees? in (.+)$",s,re.I),department_search),
 Intent("employee_search","employees",("employee.read",),lambda s:re.search(r"(?:find employee|details for)\s+.+",s,re.I),employee_search),
 Intent("employee_joined","employees",("employee.read","reports.read"),lambda s:("joined" in s.lower() or "joiners" in s.lower() or "new hire" in s.lower() or "new hires" in s.lower()),lambda s,t:employees("joined",s,t)),
 Intent("employee_active_vs_inactive","employees",("employee.read","reports.read"),lambda s:(re.search(r"\bactive\b",s,re.I) and "inactive" in s.lower()),employees_active_vs_inactive),
 Intent("employee_inactive","employees",("employee.read",),lambda s:re.search(r"\binactive\s+employees?\b",s,re.I),lambda s,t:employees("inactive",s,t)),
 Intent("employee_active","employees",("employee.read",),lambda s:re.search(r"\bactive\s+employees?\b",s,re.I),lambda s,t:employees("active",s,t)),
 Intent("employee_count","employees",("employee.read","reports.read"),lambda s:re.search(r"employee count|employee summary|how many employees do we have",s,re.I),lambda s,t:employees("count",s,t)),
 Intent("employee_headcount_growth","employees",("employee.read","reports.read"),lambda s:(("headcount" in s.lower() or "workforce" in s.lower()) and ("growth" in s.lower() or "trend" in s.lower())),headcount_growth),
 Intent("employee_distribution","employees",("employee.read","reports.read"),lambda s:("distribution" in s.lower() and re.search(r"\b(?:employees?|workforce|staff|headcount|departments?|teams?)\b",s,re.I)),lambda s,t:employees("departments",s,t)),
 Intent("employee_exits","employees",("employee.read","reports.read"),lambda s:bool(re.search(r"\bexits\b|\bexited\b|\b(?:employee|staff)\s+exits?\b",s,re.I)),employee_exits),
 Intent("leave_balance","leave",("leave.approve","reports.read"),lambda s:"leave balance" in s.lower(),lambda s,t:leave("balance",s,t)),
 Intent("leave_pending","leave",("leave.approve",),lambda s:"pending leave" in s.lower(),lambda s,t:leave("pending",s,t)),
 Intent("leave_requests","leave",("leave.approve",),lambda s:re.search(r"\bleave requests?\b",s,re.I),lambda s,t:leave("pending",s,t)),
 Intent("pending_approvals","approvals",("leave.approve",),lambda s:re.search(r"\bpending approvals?\b|\bapprovals?\s+pending\b|\bawaiting (?:my )?approval\b|\bshow\s+approvals?\b",s,re.I),lambda s,t:leave("pending",s,t)),
 Intent("leave_summary","leave",("leave.approve","reports.read"),lambda s:"leave summary" in s.lower(),lambda s,t:leave("approved",s,t)),
 Intent("leave_ranking","leave",("leave.approve","reports.read"),lambda s:(re.search(r"\b(?:highest|most|ranking|rank|top|maximum)\b",s,re.I) or re.search(r"\bleave\s+by\s+employee\b|\bleave\s+employee\s+wise\b",s,re.I)) and ("leave" in s.lower() or "pto" in s.lower()) and "balance" not in s.lower(),leave_ranking),
 Intent("leave_trend","leave",("leave.approve","reports.read"),lambda s:"trend" in s.lower() and ("leave" in s.lower() or "pto" in s.lower() or "vacation" in s.lower() or "time off" in s.lower()),leave_trend),
 Intent("leave_upcoming","leave",("leave.approve","reports.read"),lambda s:re.search(r"\bupcoming\b",s,re.I) and ("leave" in s.lower() or "pto" in s.lower() or "vacation" in s.lower() or "time off" in s.lower()),leave_upcoming),
 Intent("leave_rejected","leave",("leave.approve","reports.read"),lambda s:re.search(r"\brejected\s+(?:leaves?|leave|pto)\b|\bleaves?\s+rejected\b",s,re.I),leave_rejected),
 Intent("leave_analytics","leave",("leave.approve","reports.read"),lambda s:("analytics" in s.lower() and ("leave" in s.lower() or "pto" in s.lower() or "vacation" in s.lower() or "time off" in s.lower())),leave_analytics),
 Intent("leave_long","leave",("leave.approve","reports.read"),lambda s:(bool(re.search(r"\blong\s+leaves?\b|\bextended\s+leaves?\b|\blong\s+term\s+leaves?\b",s,re.I)) and "policy" not in s.lower() and "handbook" not in s.lower()),leave_long),
 Intent("leave_taken","leave",("leave.approve","reports.read"),lambda s:re.search(r"\b(?:who|which employees?|employees?)\b.*\b(?:take|takes|took|on)\s+leave\b",s,re.I),lambda s,t:leave("approved",s,t)),
 Intent("leave_approved","leave",("leave.approve","reports.read"),lambda s:("on leave" in s.lower() or "approved leave" in s.lower()),lambda s,t:leave("approved",s,t)),
 Intent("leave_today","leave",("leave.approve","reports.read"),lambda s:re.search(r"\bleaves?\s+today\b|\btoday'?s?\s+leaves?\b",s,re.I),lambda s,t:leave("approved",s,t)),
 Intent("leave_status","leave",("leave.approve","reports.read"),lambda s:re.search(r"\bleave status\b",s,re.I),lambda s,t:leave("approved",s,t) if "today" in s.lower() else leave("pending",s,t)),
 Intent("leave_report","leave",("leave.approve","reports.read"),lambda s:("leave" in s.lower() or "pto" in s.lower() or "vacation" in s.lower() or "time off" in s.lower()) and not any(t in s.lower() for t in ("policy","document","handbook")),lambda s,t:leave("pending",s,t) if "pending" in s.lower() else leave("approved",s,t)),
 Intent("payroll_generated_today","payroll",("payroll.read",),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and re.search(r"\bgenerated\b",s,re.I) and re.search(r"\btoday\b",s,re.I),payroll_generated_today),
 Intent("payroll_top_paid","payroll",("payroll.read","reports.read"),lambda s:re.search(r"\b(?:highest|top)\b.{0,20}\bpaid\b|\b(?:highest|top)\b.{0,20}\bsalar|\bsalary\s+rank(?:ing)?\b|\brank(?:ing)?\b.{0,20}\bsalar|\bsalar.{0,20}\brank(?:ing)?\b|\b(?:lowest|bottom|minimum|least)\b.{0,20}\bpaid\b|\b(?:lowest|bottom|minimum)\b.{0,20}\bsalar",s,re.I),payroll_top),
 Intent("payroll_history","payroll",("payroll.read","reports.read"),lambda s:_is_multi_month_payroll(s) and not re.search(r"\btrend\b|\bcompar|\bvs\.?\b|\bversus\b|\bpolic(?:y|ies)\b|\bhandbook\b",s,re.I),payroll_history),
 Intent("payroll_trend","payroll",("payroll.read","reports.read"),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and "trend" in s.lower(),payroll_trend),
 Intent("payroll_comparison","payroll",("payroll.read","reports.read"),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and re.search(r"\bcompar(?:e|es|ed|ing|ison|isons)?\b|\bvs\.?\b|\bversus\b",s,re.I),payroll_comparison),
 Intent("payroll_analytics","payroll",("payroll.read","reports.read"),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and "analytics" in s.lower(),payroll_analytics_report),
 Intent("payroll_total_paid","payroll",("payroll.read",),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and re.search(r"\bhow\s+much\b",s,re.I),payroll_total_paid),
 Intent("payroll_paid_employees","payroll",("payroll.read",),lambda s:re.search(r"\b(?:got|was|were)\s+paid\b|\bpaid\s+(?:salary\s+)?employees?\b|\breceived\s+(?:their\s+)?salary\b|\bsalary\s+(?:was\s+)?paid\b",s,re.I),lambda s,t:payroll(s,t,"paid")),
 Intent("payroll_record_employees","payroll",("payroll.read",),lambda s:re.search(r"\b(?:who|which employees?)\b.*\bgot\s+salary\b|\bwhose\s+payroll\b|\bpayroll\s+(?:was\s+)?generated\b|\bgenerated\s+payroll\b",s,re.I),lambda s,t:payroll(s,t,"records")),
 Intent("payroll_pending","payroll",("payroll.read",),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and "pending" in s.lower(),lambda s,t:payroll(s,t,"pending")),
 Intent("payroll_paid_report","payroll",("payroll.read",),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and ("paid" in s.lower() or "disburse" in s.lower()) and "pending" not in s.lower(),lambda s,t:payroll(s,t,"paid")),
 Intent("payroll_detail","payroll",("payroll.read","reports.read"),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and ("detailed" in s.lower() or "employee wise" in s.lower() or "employee-wise" in s.lower() or "per employee" in s.lower() or "by employee" in s.lower() or "breakdown" in s.lower() or "details" in s.lower() or ("employees" in s.lower() and "list" in s.lower())),lambda s,t:payroll(s,t,"records")),
 Intent("payroll","payroll",("payroll.read","reports.read"),lambda s: (re.search(r"\bpayroll\b",s,re.I) and re.search(r"\b(?:show|summary|how many|total|pending|which|what|reports?|details?|information|status|this|current|today|month)\b",s,re.I)) or re.search(r"\bsalar(?:y|ies)\b[^\n]*\b(?:this|current|today|month|reports?|details?|information|status|summary)\b",s,re.I),payroll),
 Intent("payroll_report","payroll",("payroll.read","reports.read"),lambda s:("payroll" in s.lower() or "salary" in s.lower() or "paysli" in s.lower()) and _has_date_period(s),payroll),
 Intent("resignation_notice","resignation",("employee.read","reports.read"),lambda s:("serving notice" in s.lower() or ("notice" in s.lower() and "employ" in s.lower()) or (re.search(r"\bnotice\s+period\b",s,re.I) and re.search(r"\b(show|list|who|which|any|all|view|see|status)\b",s,re.I))),lambda s,t:resignations("notice",s,t)),
 Intent("resignation_status","resignation",("employee.read","reports.read"),lambda s:bool(re.search(r"\bstatus\b",s,re.I)) and ("resignation" in s.lower() or "resigned" in s.lower()),resignation_analytics),
 Intent("resignation_month","resignation",("employee.read","reports.read"),lambda s:re.search(r"\b(?:resignations?|resigned)\b",s,re.I) and "month" in s.lower(),lambda s,t:resignations("month",s,t)),
 Intent("resignation_pending","resignation",("employee.read","reports.read"),lambda s:("pending resignation" in s.lower() or "pending resignations" in s.lower() or "resignation pending" in s.lower() or "resignations pending" in s.lower()),lambda s,t:resignations("pending",s,t)),
 Intent("resignation_approved","resignation",("employee.read","reports.read"),lambda s:(re.search(r"\b(?:approved|accepted|completed|relieved)\b",s,re.I) and ("resignation" in s.lower() or "resigned" in s.lower() or "relieved" in s.lower())),lambda s,t:resignations("relieved" if re.search(r"\b(?:relieved|completed|resigned)\b",s,re.I) else "approved",s,t)),
 Intent("resignation_rejected","resignation",("employee.read","reports.read"),lambda s:bool(re.search(r"\brejected\s+resignations?\b|\bresignations?\s+rejected\b",s,re.I)),lambda s,t:resignations("rejected",s,t)),
 Intent("resignation_analytics","resignation",("employee.read","reports.read"),lambda s:("analytics" in s.lower() and ("resignation" in s.lower() or "resigned" in s.lower() or "attrition" in s.lower())),resignation_analytics),
 Intent("resignation_attrition_trend","resignation",("employee.read","reports.read"),lambda s:"attrition" in s.lower(),resignation_attrition_trend),
 Intent("resignation_list","resignation",("employee.read","reports.read"),lambda s:("resignation" in s.lower() or "resigned" in s.lower()),lambda s,t:resignations("pending",s,t)),
 Intent("employee_list","employees",("employee.read","reports.read"),lambda s:("employee" in s.lower() or "staff" in s.lower() or "workforce" in s.lower() or "colleagues" in s.lower()) and ("list" in s.lower() or "directory" in s.lower() or "all" in s.lower() or ("employee" in s.lower() and "details" in s.lower())),lambda s,t:employees("active",s,t)),
]


def route_live_data(message, tenant_id, can):
    # Glued compounds ("who is onleave today") must match like the spaced form.
    message = normalize_compounds(message)
    # "how much ..." is a data question ("how much salary was paid this month");
    # only other how-questions ("how do I ...") are workflow guidance.
    if re.search(r"\bhow (?!many\b|much\b).*\b(payroll|leave|attendance|employee|resignation)\b|\b(?:steps?|process)\b.*\b(payroll|leave|attendance|employee|resignation)\b|\bwhere\b.*\b(?:view|check|find|see)\b",message,re.I): return None
    for intent in LIVE_DATA_INTENTS:
        if intent.matcher(message):
            if not _allowed(intent,can): return {"response":f"You don't have permission to view {intent.domain} information.","intent":intent.name,"authorized":False}
            if intent.name=="workforce_summary":
                parts=[attendance("summary","today",tenant_id),employees("count",message,tenant_id)]
                if can("leave.approve"):parts.append(leave("pending",message,tenant_id))
                if can("payroll.read") or can("reports.read"):parts.append(payroll("payroll summary this month",tenant_id))
                response="\n\n".join(parts)
            elif intent.name=="hr_dashboard":
                response=hr_dashboard_report(tenant_id,can)
            elif intent.name=="hr_alerts":
                response=hr_alerts_report(tenant_id,can)
            else: response=intent.handler(message,tenant_id)
            return {"response":response,"intent":intent.name,"authorized":True}
    return None


WORKFLOW_GUIDANCE = (
    (re.compile(r"\bhow\b.*\b(generate|process)\b.*\bpayroll\b", re.I), "Open Payroll, select the month, review calculated salary inputs, generate the records, verify totals, and finalize or process them using your authorized payroll workflow."),
    (re.compile(r"\bhow\b.*\bapprove\b.*\bleave\b", re.I), "Open Approvals, review the employee, dates, leave type, balance context, and reason, then approve or reject the request with an appropriate remark."),
    (re.compile(r"\bhow\b.*\b(add|create)\b.*\bemployee\b", re.I), "Open Employees, choose Add Employee, complete the required employment and contact fields, then save and provision access through the approved credentials workflow."),
    (re.compile(r"\bhow\b.*\b(mark|record)\b.*\battendance\b", re.I), "Open Attendance and use the authorized attendance workflow to review or record the employee's daily status."),
    (re.compile(r"\bhow\b.*\b(process|approve|reject)\b.*\bresignation\b", re.I), "Open Resignation Management, review the request and notice details, then use the authorized approve or reject action."),
    (re.compile(r"\bhow\b.*\b(apply|submit|request)\b.*\bresignation\b", re.I), "In the employee portal, open Resignation from the sidebar, select Submit Resignation, enter your proposed last working day and reason, then submit it and track the approval status on the same page."),
    (re.compile(r"\bhow\b.*\b(update|edit|change)\b.*\bmy\s+profile\b", re.I), "In the employee portal, open My Profile from the sidebar, choose Edit Profile, update the permitted personal fields, and select Save Changes. Contact your administrator for locked employment fields."),
    (re.compile(r"\bhow\b.*\b(edit|update)\b.*\bemployee\b", re.I), "Go to Employees → Employee Profiles, select the employee, choose Edit, update the permitted fields, and save the profile."),
    (re.compile(r"\bhow\b.*\b(deactivate|archive|remove|delete)\b.*\bemployee\b", re.I), "Go to Employees → Employee Profiles, select the employee, and use the available deactivate or remove action. Historical HR records are retained according to the application lifecycle rules."),
    (re.compile(r"\bhow\b.*\b(view|check)\b.*\b(employee )?documents?\b", re.I), "Open Employees → Employee Profiles, select the employee, and use the Documents section to view or download documents you are authorized to access."),
    (re.compile(r"\b(?:how|where)\b.*\b(view|check)\b.*\battendance\b", re.I), "Open Attendance → Attendance Summary for totals or Detailed Attendance for employee-level records, then select the relevant date or period."),
    (re.compile(r"\bhow\b.*\b(view|check)\b.*\bpayroll\b", re.I), "Open Payroll Run → Payroll History to review prior runs, or use the payroll dashboard and calculation pages for the selected month."),
    (re.compile(r"\bhow\b.*\b(view|use|open)\b.*\b(reports?|analytics|dashboard)\b", re.I), "Open Dashboard for workforce indicators, Attendance for attendance reports, Employees → Analytics for workforce views, or Payroll Run for payroll summaries."),
    (re.compile(r"\bhow\b.*\b(configure|manage|set up)\b.*\b(integrations?|hikcentral)\b", re.I), "Use the authorized integration configuration API to create the tenant connection, approve its secret reference, add destinations, and map external identities explicitly before synchronization."),
    (re.compile(r"\bhow\b.*\b(manage|reset|activate|provision)\b.*\b(credentials?|accounts?|users?)\b", re.I), "Go to Employees → Credentials to provision access, resend activation, or perform an authorized credential recovery action."),
    (re.compile(r"\bhow\b.*\b(change|modify)\b.*\bemployee\b", re.I), "Go to Employees → Employee Profiles, select the employee, choose Edit, update the permitted fields, and save the profile."),
    (re.compile(r"\bhow\b.*\b(create|add|write|draft|publish)\b.*\bpolic(?:y|ies)\b", re.I), "Open Policies, draft the policy content, review it carefully, then publish it using the authorized policy workflow."),
    (re.compile(r"\bhow\b.*\b(create|add|publish|post|share)\b.*\bannouncements?\b", re.I), "Open Announcements, compose the message, then publish it using the authorized announcement workflow."),
    (re.compile(r"\bhow\b.*\b(apply|request|book|cancel|withdraw|reject)\b.*\bleave\b", re.I), "In the employee portal, Open Leave & Approvals, select Apply Leave, choose the leave type and dates, enter the reason, then submit. Track or cancel the request from Leave & Approvals."),
    (re.compile(r"\bhow\b.*\b(password|passcode)\b", re.I), "Use the authorized credential recovery flow to verify your identity and reset your password, or ask an administrator to reset it for you."),
    (re.compile(r"\bhow\b.*\b(add|invite|send)\b.*\b(users?|accounts?)\b", re.I), "Go to Employees → Credentials to add an account, send an activation invite, and provision the employee’s access."),
    (re.compile(r"\bhow\b.*\b(payslips?|salary\s+slips?|salary\s+breakup)\b", re.I), "Open My Profile → Salary Details to view your payslip, salary break-up, and payroll history for the selected month."),
    (re.compile(r"\bhow\b.*\b(check|view|see)\b.*\bmy\s+(?:salary|payroll|payslip)\b", re.I), "In the employee portal, open My Profile and select Salary Details to view your salary configuration, payslip, and available payroll history."),
    (re.compile(r"\bhow\b.*\b(timesheets?|time\s+sheets?)\b", re.I), "Open Timesheets, record your entries for the period, and submit them using the authorized timesheet workflow."),
)


ADMIN_WORKFLOW_GUIDANCE = (
    (re.compile(r"\bhow\b.*\b(apply|request|book|cancel|withdraw)\b.*\bleave\b", re.I),
     "Employees submit personal leave from their employee portal. As an administrator, open Approvals → Monitor to review pending requests, inspect dates and reasons, then approve or reject them."),
    (re.compile(r"\bhow\b.*\b(check|view|see)\b.*\bmy\s+(?:salary|payroll|payslip)\b", re.I),
     "Admin AI does not expose a personal salary view. Use Payroll Run → Salary Paid History for authorized payroll records, or sign in through the employee portal to view your own Salary Details."),
    (re.compile(r"\bhow\b.*\b(apply|submit|request)\b.*\bresignation\b", re.I),
     "Employees submit resignations from their employee portal. As an administrator, open Resignations to review requests, notice details, and approval status."),
    (re.compile(r"\bhow\b.*\b(update|edit|change)\b.*\bmy\s+profile\b", re.I),
     "Open your profile menu and choose Profile to update your permitted administrator account details. Use Employees → Employee Management only when updating an employee record."),
)


def route_workflow_guidance(message, audience=None):
    if str(audience or "").lower() == "admin":
        for matcher, response in ADMIN_WORKFLOW_GUIDANCE:
            if matcher.search(message):
                return {"response": response, "intent": "WORKFLOW_GUIDANCE"}
    for matcher, response in WORKFLOW_GUIDANCE:
        if matcher.search(message): return {"response":response,"intent":"WORKFLOW_GUIDANCE"}
    return None
