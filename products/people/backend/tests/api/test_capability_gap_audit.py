"""Capability-gap audit regression tests.

Covers every capability confirmed missing by the audit (each must route to
deterministic live data - never operational_no_data, never a knowledge
fallback):
- Attendance: by department, comparison, WFH reports, overtime, shift reports,
  anomalies
- Leave: rejected leaves, leave analytics, leave by employee, long leaves
- Payroll: lowest paid employees, salary disbursement reports
- Employees: department listings, exits, workforce growth, active vs inactive
- Resignations: rejected, resignation analytics, attrition trends
- Dashboard: executive summary, critical actions, operational health
- Company: branches, locations, shift configuration, working hours

Also pins adjacent pre-existing behavior so nothing is shadowed.
"""
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask, g

import services.chatbot_live_data as live
from services.ai_gateway_service import AIGatewayService
from services.query_classifier import classify_query

ALLOW_ALL = lambda perm: True  # noqa: E731
NO_PERMS = lambda perm: False  # noqa: E731
REPORTS_ONLY = lambda perm: perm == "reports.read"  # noqa: E731

TENANT = 41
OTHER_TENANT = 77


@pytest.fixture
def current_month(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 9))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)


PEOPLE_ROWS = [
    {"employee_id": 1, "employee_name": "Employee A", "department": "Engineering",
     "designation": "Associate", "status": "Active", "days": 4, "recorded_days": 20,
     "requests": 2, "total_days": 6, "overtime_hours": 12.5, "overtime_days": 3,
     "net_salary": 42000, "date": "2026-09-02", "check_in_time": "09:05:00",
     "check_out_time": None, "leave_type": "Casual Leave", "applied_date": "2026-09-01",
     "notice_period_end_date": None, "month": "2026-09", "exits": 1, "joiners": 2},
    {"employee_id": 2, "employee_name": "Employee B", "department": "Support",
     "designation": "Executive", "status": "Active", "days": 2, "recorded_days": 18,
     "requests": 1, "total_days": 2, "overtime_hours": 4.0, "overtime_days": 1,
     "net_salary": 38000, "date": "2026-09-03", "check_in_time": None,
     "check_out_time": "18:00:00", "leave_type": "Sick Leave", "applied_date": "2026-08-28",
     "notice_period_end_date": "2026-10-01", "month": "2026-09", "exits": 1, "joiners": 2},
]
DEPT_ROWS = [{"department": "Engineering", "total": 12, "records": 2, "requests": 2,
              "total_days": 8, "present": 180, "absent": 9, "late": 6, "net": 95000}]
MONTH_ROWS = [{"month": "2026-09", "present": 100, "absent": 5, "late": 3},
              {"month": "2026-08", "present": 120, "absent": 8, "late": 4}]
PROFILE_ROW = {"company_name": "DigiDARA Technologies", "address": "Trichy, Tamil Nadu",
               "contact": "+91-90000-00000", "tax_id": "TIN123",
               "support_email": "support@corp.example", "shift_start": "09:00:00",
               "shift_end": "18:00:00"}


def fake_gap_db(sql, params, one=False):
    if one:
        if "FROM company_profile" in sql:
            return dict(PROFILE_ROW)
        return {"total": 25, "record_count": 12, "generated_count": 9, "pending_count": 4,
                "pending": 4, "gross": 300000, "total_deductions": 24000, "net": 276000,
                "payment_count": 10, "present": 18, "absent": 4, "late": 2, "on_leave": 3,
                "on_time": 210, "approved_count": 12, "approved_days": 30,
                "rejected_count": 2, "applied_month": 3}
    if "FROM payments" in sql:
        return [{"employee_id": 1, "employee_name": "Employee A", "department": "Engineering",
                 "net_salary": 50000}]
    if "DATE_FORMAT(a.date" in sql:
        return [dict(r) for r in MONTH_ROWS]
    if "FROM resignation_requests" in sql and "DATE_FORMAT" in sql:
        return [{"month": "2026-09", "exits": 1}]
    if "FROM employees" in sql and "DATE_FORMAT" in sql:
        return [{"month": "2026-09", "joiners": 2}]
    if "GROUP BY LOWER(status)" in sql:
        return [{"status": "active", "total": 20}, {"status": "inactive", "total": 5}]
    if "COALESCE(NULLIF" in sql:
        return [dict(r) for r in DEPT_ROWS]
    return [dict(r) for r in PEOPLE_ROWS]


@pytest.fixture
def gap_db(monkeypatch):
    monkeypatch.setattr(live, "_query", fake_gap_db)


# ─── Classifier routing: every audited gap is operational ───────────────────

class TestClassifierRouting:
    @pytest.mark.parametrize("message", [
        "attendance by department", "attendance comparison", "wfh reports",
        "overtime reports", "shift reports", "attendance anomalies",
        "rejected leaves", "leave analytics", "leave by employee",
        "long leave employees", "extended leaves",
        "lowest paid employees", "salary disbursement reports",
        "department listings", "exits", "exited employees", "workforce growth",
        "active vs inactive employees",
        "rejected resignations", "resignation analytics", "attrition trends",
        "executive summary", "critical actions", "operational health",
        "branches", "locations", "shift configuration", "working hours",
    ])
    def test_gap_queries_are_operational(self, message):
        assert classify_query(message)[0] is True, message

    @pytest.mark.parametrize("message,domain", [
        ("attendance anomalies", "attendance"),
        ("overtime reports", "attendance"),
        ("attrition trends", "resignations"),
        ("long leave employees", "leave"),
        ("branches", "company"),
        ("working hours", "company"),
        ("shift configuration", "company"),
    ])
    def test_gap_domain_resolution(self, message, domain):
        assert classify_query(message) == (True, domain), message

    @pytest.mark.parametrize("message", [
        "exit policy", "branch opening policy", "night shift policy",
        "relocation policy", "employee handbook",
    ])
    def test_knowledge_stays_knowledge(self, message):
        assert not classify_query(message)[0], message


# ─── Attendance gap handlers ────────────────────────────────────────────────

class TestAttendanceGapHandlers:
    def test_attendance_by_department(self, current_month, gap_db):
        result = live.route_live_data("attendance by department", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_by_department"
        assert "Attendance by department for September 2026:" in result["response"]
        assert "• Engineering: 180 present, 9 absent, 6 late" in result["response"]

    def test_attendance_comparison(self, current_month, gap_db):
        result = live.route_live_data("attendance comparison", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_comparison"
        response = result["response"]
        assert "Attendance comparison:" in response
        assert "September 2026 (to date): 100 present, 5 absent, 3 late" in response
        assert "August 2026: 120 present, 8 absent, 4 late" in response

    def test_wfh_reports_without_period(self, current_month, gap_db):
        result = live.route_live_data("wfh reports", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_wfh"
        assert "working from home" in result["response"]

    def test_overtime_report(self, current_month, gap_db):
        result = live.route_live_data("overtime reports", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_overtime"
        response = result["response"]
        assert "Overtime report for September 2026 (shift 09:00-18:00):" in response
        assert "1. Employee A (Engineering) — 12.5 overtime hours across 3 days" in response

    def test_shift_report(self, current_month, gap_db):
        result = live.route_live_data("shift reports", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_shift_report"
        response = result["response"]
        assert "Shift report for September 2026" in response
        assert "Shift hours: 09:00 - 18:00" in response
        assert "On-time days: 210" in response
        assert "Late days: 2" in response
        assert "Absent days: 4" in response

    def test_attendance_anomalies(self, current_month, gap_db):
        result = live.route_live_data("attendance anomalies", TENANT, ALLOW_ALL)
        assert result["intent"] == "attendance_anomalies"
        response = result["response"]
        assert "Attendance anomalies during September 2026:" in response
        assert "Employee A (Engineering) — 2026-09-02: missing check-out" in response
        assert "Employee B (Support) — 2026-09-03: missing check-in" in response


# ─── Leave / payroll gap handlers ───────────────────────────────────────────

class TestLeaveGapHandlers:
    def test_rejected_leaves(self, current_month, gap_db):
        result = live.route_live_data("rejected leaves", TENANT, ALLOW_ALL)
        assert result["intent"] == "leave_rejected"
        assert "2 rejected leave requests:\n• Employee A [ID: 1] — Engineering" \
            in result["response"]

    def test_leave_analytics(self, current_month, gap_db):
        result = live.route_live_data("leave analytics", TENANT, ALLOW_ALL)
        assert result["intent"] == "leave_analytics"
        response = result["response"]
        assert "Leave Analytics — September 2026" in response
        assert "Approved: 12 requests / 30 days" in response
        assert "Pending: 4 requests" in response
        assert "Rejected: 2 requests" in response
        assert "• Engineering: 8 days" in response
        assert "1. Employee A (Engineering) — 6 days" in response

    def test_leave_by_employee(self, current_month, gap_db):
        result = live.route_live_data("leave by employee", TENANT, ALLOW_ALL)
        assert result["intent"] == "leave_ranking"
        assert "Leave by employee during September 2026:" in result["response"]
        assert "1. Employee A (Engineering) - 6 days across 2 requests" \
            in result["response"]

    def test_long_leave_employees(self, current_month, gap_db):
        result = live.route_live_data("long leave employees", TENANT, ALLOW_ALL)
        assert result["intent"] == "leave_long"
        assert "Long leaves (5+ days) during September 2026:" in result["response"]
        assert "• Employee A (Engineering) — 6 days (Casual Leave)" in result["response"]


class TestPayrollGapHandlers:
    def test_lowest_paid_employees(self, current_month, gap_db):
        result = live.route_live_data("lowest paid employees", TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_top_paid"
        assert "Lowest paid employees for September 2026:" in result["response"]
        # Row order follows the mock's list order; ascending sort is asserted
        # via SQL inspection in test_lowest_paid_uses_ascending_order.
        assert "1. Employee A (Engineering) — ₹42,000.00" in result["response"]
        assert "2. Employee B (Support) — ₹38,000.00" in result["response"]

    def test_salary_disbursement_reports(self, current_month, gap_db):
        result = live.route_live_data("salary disbursement reports", TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_paid_report"
        assert "paid in September 2026" in result["response"]


# ─── Employee / resignation / dashboard / company gap handlers ──────────────

class TestEmployeeGapHandlers:
    def test_department_listings(self, current_month, gap_db):
        result = live.route_live_data("department listings", TENANT, ALLOW_ALL)
        assert result["intent"] == "employee_departments"
        assert "Employees by department:" in result["response"]

    def test_exits(self, current_month, gap_db):
        result = live.route_live_data("exits", TENANT, ALLOW_ALL)
        assert result["intent"] == "employee_exits"
        assert "2 employees have exited (inactive or terminated):" in result["response"]

    def test_workforce_growth(self, current_month, gap_db):
        result = live.route_live_data("workforce growth", TENANT, ALLOW_ALL)
        assert result["intent"] == "employee_headcount_growth"
        assert "Headcount growth (last 6 months):" in result["response"]

    def test_active_vs_inactive_employees(self, current_month, gap_db):
        result = live.route_live_data("active vs inactive employees", TENANT, ALLOW_ALL)
        assert result["intent"] == "employee_active_vs_inactive"
        assert "Active vs inactive employees:\nActive: 20\nInactive: 5" \
            in result["response"]


class TestResignationGapHandlers:
    def test_rejected_resignations(self, current_month, gap_db):
        result = live.route_live_data("rejected resignations", TENANT, ALLOW_ALL)
        assert result["intent"] == "resignation_rejected"
        assert "2 rejected resignations:\n• Employee A [ID: 1] — Engineering" \
            in result["response"]

    def test_resignation_analytics(self, current_month, gap_db):
        result = live.route_live_data("resignation analytics", TENANT, ALLOW_ALL)
        assert result["intent"] == "resignation_analytics"
        response = result["response"]
        assert "Resignation analytics — September 2026" in response
        assert "Applied this month: 3" in response
        assert "Rejected: 2" in response

    def test_attrition_trends(self, current_month, gap_db):
        result = live.route_live_data("attrition trends", TENANT, ALLOW_ALL)
        assert result["intent"] == "resignation_attrition_trend"
        assert "Attrition trend (last 6 months):" in result["response"]
        assert "• September 2026: 1 exits, 2 joiners" in result["response"]


# ─── Resignation status lifecycle (Pending → Notice Period → Resigned) ──────

class TestResignationStatusLifecycle:
    """The approval flow stores status='Notice Period' (routes/resignation.py)
    and the scheduler later marks it 'Resigned' (resignation_service.py).
    'Approved' is never stored, so the chatbot must query the real lifecycle."""

    def test_approved_resignations_match_notice_period_rows(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append(sql)
            return [{"employee_id": 5, "employee_name": "Approved Person",
                     "department": "Sales", "status": "Notice Period",
                     "applied_date": "2026-09-01", "notice_period_end_date": "2026-10-01"}]

        monkeypatch.setattr(live, "_query", recording_query)
        result = live.route_live_data("approved resignations", TENANT, ALLOW_ALL)
        assert result["intent"] == "resignation_approved"
        assert result["authorized"] is True
        assert "1 approved resignations:\n• Approved Person [ID: 5] — Sales" \
            in result["response"]
        assert calls and "IN ('approved','notice period','resigned')" in calls[0]

    def test_approved_resignations_never_says_empty_for_notice_period_data(self, current_month,
                                                                           monkeypatch):
        """Regression: 'No approved resignations found' was returned because the
        handler queried a status value the approval flow never writes."""
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: [
            {"employee_id": 5, "employee_name": "Approved Person", "department": "Sales",
             "status": "Notice Period", "applied_date": "2026-09-01",
             "notice_period_end_date": "2026-10-01"}])
        response = live.route_live_data("approved resignations", TENANT, ALLOW_ALL)["response"]
        assert "No approved resignations found" not in response
        assert "Approved Person" in response

    def test_serving_notice_uses_notice_period_status(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append(sql)
            return [{"employee_id": 5, "employee_name": "Notice Person",
                     "department": "Sales", "status": "Notice Period",
                     "applied_date": "2026-09-01", "notice_period_end_date": "2026-10-01"}]

        monkeypatch.setattr(live, "_query", recording_query)
        result = live.route_live_data("who is serving notice", TENANT, ALLOW_ALL)
        assert result["intent"] == "resignation_notice"
        assert "Notice Person" in result["response"]
        assert calls and "'notice period'" in calls[0]
        assert "notice_period_end_date>=CURDATE()" in calls[0]

    def test_relieved_employees_target_resigned_status(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append(sql)
            return [{"employee_id": 6, "employee_name": "Relieved Person",
                     "department": "Sales", "status": "Resigned",
                     "applied_date": "2026-08-01", "notice_period_end_date": "2026-09-01"}]

        monkeypatch.setattr(live, "_query", recording_query)
        result = live.route_live_data("relieved employees", TENANT, ALLOW_ALL)
        assert result["intent"] == "resignation_approved"
        assert "1 relieved employees:\n• Relieved Person [ID: 6] — Sales" \
            in result["response"]
        assert calls and "IN ('resigned','relieved')" in calls[0]

    def test_resignation_analytics_counts_lifecycle_statuses(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append(sql)
            return {"pending_count": 2, "approved_count": 5, "rejected_count": 1,
                    "applied_month": 3}

        monkeypatch.setattr(live, "_query", recording_query)
        result = live.route_live_data("resignation analytics", TENANT, ALLOW_ALL)
        assert result["intent"] == "resignation_analytics"
        assert "Approved: 5" in result["response"]
        assert calls and "IN ('approved','notice period','resigned')" in calls[0]

    def test_attrition_counts_notice_period_and_resigned(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append((sql, params))
            if "FROM employees" in sql:
                return [{"month": "2026-09", "joiners": 2}]
            return [{"month": "2026-09", "exits": 2}]

        monkeypatch.setattr(live, "_query", recording_query)
        result = live.route_live_data("attrition trends", TENANT, ALLOW_ALL)
        assert "• September 2026: 2 exits, 2 joiners" in result["response"]
        exit_sql = next(sql for sql, _ in calls if "exits" in sql)
        assert "IN ('approved','notice period','resigned')" in exit_sql

    def test_approved_resignations_tenant_scoped(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append((sql, params))
            return [{"employee_id": 5, "employee_name": "Approved Person",
                     "department": "Sales", "status": "Notice Period",
                     "applied_date": "2026-09-01", "notice_period_end_date": None}]

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("approved resignations", OTHER_TENANT, ALLOW_ALL)
        assert calls and all("tenant_id=%s" in sql and OTHER_TENANT in params
                             for sql, params in calls)

    def test_gateway_approved_resignations_deterministic(self, current_month, monkeypatch):
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: [
            {"employee_id": 5, "employee_name": "Approved Person", "department": "Sales",
             "status": "Notice Period", "applied_date": "2026-09-01",
             "notice_period_end_date": "2026-10-01"}])
        with patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query("approved resignations", TENANT, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert result["response_mode"] == "deterministic_live_data"
        assert result["intent"] == "resignation_approved"
        assert "Approved Person" in result["response"]
        unified.return_value.handle_query.assert_not_called()


class TestDashboardAndCompanyGaps:
    @pytest.mark.parametrize("question", ["executive summary", "operational health"])
    def test_dashboard_aliases(self, current_month, monkeypatch, question):
        monkeypatch.setattr(live, "_query", fake_gap_db)
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "hr_dashboard", question
        assert "HR Dashboard" in result["response"]

    def test_critical_actions(self, current_month, monkeypatch):
        monkeypatch.setattr(live, "_query", fake_gap_db)
        result = live.route_live_data("critical actions", TENANT, ALLOW_ALL)
        assert result["intent"] == "hr_alerts"
        assert "HR Alerts" in result["response"]

    @pytest.mark.parametrize("question", ["branches", "locations"])
    def test_branches_and_locations_honest_response(self, current_month, gap_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "company_profile", question
        assert "Branch and location details are not tracked separately in the system." \
            in result["response"]
        assert "Registered office address on file: Trichy, Tamil Nadu." \
            in result["response"]

    @pytest.mark.parametrize("question", ["shift configuration", "working hours"])
    def test_shift_configuration(self, current_month, gap_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "company_profile", question
        assert "Shift configuration / working hours:\nShift start: 09:00\nShift end: 18:00" \
            in result["response"]

    def test_company_profile_output_unchanged(self, current_month, gap_db):
        result = live.route_live_data("company profile", TENANT, ALLOW_ALL)
        assert result["intent"] == "company_profile"
        assert result["response"].startswith("Company: DigiDARA Technologies")

    # ── No profile row saved for the tenant (post-migration state) ──────────

    @staticmethod
    def _absent_profile_db(sql, params, one=False):
        if one and "FROM company_profile" in sql:
            return None
        if one and "FROM tenants" in sql:
            return {"name": "Acme Corp", "slug": "acme", "country": "India",
                    "timezone": "Asia/Kolkata", "currency": "INR"}
        return []

    def test_profile_absent_returns_tenant_identity_and_guidance(self, current_month,
                                                                 monkeypatch):
        monkeypatch.setattr(live, "_query", self._absent_profile_db)
        response = live.route_live_data("show company profile", TENANT, ALLOW_ALL)["response"]
        assert "No company profile has been configured for this organization yet." in response
        assert "Organization: Acme Corp" in response
        assert "Country: India" in response
        assert "Timezone: Asia/Kolkata" in response
        assert "Currency: INR" in response
        assert "Settings → Company Profile" in response
        assert "ask again" in response

    def test_working_hours_absent_profile_gives_guidance(self, current_month, monkeypatch):
        monkeypatch.setattr(live, "_query", self._absent_profile_db)
        response = live.route_live_data("working hours", TENANT, ALLOW_ALL)["response"]
        assert "No shift configuration has been set" in response
        assert "Settings → Company Profile" in response

    def test_branches_absent_profile_names_organization(self, current_month, monkeypatch):
        monkeypatch.setattr(live, "_query", self._absent_profile_db)
        response = live.route_live_data("branches", TENANT, ALLOW_ALL)["response"]
        assert "Branch and location details are not tracked separately" in response
        assert "Registered organization: Acme Corp (India)" in response
        assert "Settings → Company Profile" in response

    def test_tenant_identity_lookup_is_own_tenant_only(self, current_month, monkeypatch):
        """The fallback may only read the session tenant's own `tenants` row -
        never another tenant's profile (no cross-tenant or unbounded reads)."""
        calls = []

        def recording_query(sql, params, one=False):
            calls.append((sql, params))
            return self._absent_profile_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("show company profile", TENANT, ALLOW_ALL)
        assert calls
        for sql, params in calls:
            assert "tenant_id=%s" in sql or "WHERE id=%s" in sql, sql
            assert TENANT in params, (sql, params)
        tenant_sql = next(sql for sql, _ in calls if "FROM tenants" in sql)
        assert "WHERE id=%s" in tenant_sql

    def test_gateway_profile_absent_still_deterministic(self, current_month, monkeypatch):
        monkeypatch.setattr(live, "_query", self._absent_profile_db)
        with patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query("about company", TENANT, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert result["response_mode"] == "deterministic_live_data"
        assert result["intent"] == "company_profile"
        assert "Organization: Acme Corp" in result["response"]
        unified.return_value.handle_query.assert_not_called()


# ─── Tenant isolation: every fixed gap is tenant-scoped ─────────────────────

class TestTenantIsolation:
    def test_all_new_queries_are_tenant_scoped(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append((sql, params))
            return fake_gap_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        for question in ("attendance by department", "attendance comparison",
                         "overtime reports", "shift reports", "attendance anomalies",
                         "rejected leaves", "leave analytics", "long leave employees",
                         "lowest paid employees", "salary disbursement reports",
                         "exits", "active vs inactive employees",
                         "rejected resignations", "resignation analytics",
                         "attrition trends", "branches", "shift configuration"):
            calls.clear()
            live.route_live_data(question, TENANT, ALLOW_ALL)
            assert calls, question
            for sql, params in calls:
                assert "tenant_id=%s" in sql, (question, sql)
                assert TENANT in params, (question, sql, params)

    def test_other_tenant_id_is_used_verbatim(self, current_month, monkeypatch):
        seen = []

        def recording_query(sql, params, one=False):
            seen.append(params)
            return fake_gap_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("overtime reports", OTHER_TENANT, ALLOW_ALL)
        live.route_live_data("attrition trends", OTHER_TENANT, ALLOW_ALL)
        assert seen and all(OTHER_TENANT in params for params in seen)


# ─── Authorization: existing permission model reused ────────────────────────

class TestAuthorization:
    @pytest.mark.parametrize("question", [
        "overtime reports", "rejected leaves", "lowest paid employees",
        "exits", "attrition trends", "branches",
    ])
    def test_no_permission_denies_without_querying(self, current_month, monkeypatch, question):
        monkeypatch.setattr(
            live, "_query", lambda *a, **k: pytest.fail("query entered without permission"))
        result = live.route_live_data(question, TENANT, NO_PERMS)
        assert result["authorized"] is False, question
        assert "permission" in result["response"].lower()

    def test_reports_read_grants_attendance_and_employee_gaps(self, current_month, gap_db):
        for question in ("attendance by department", "overtime reports",
                         "attendance anomalies", "exits",
                         "active vs inactive employees", "attrition trends"):
            result = live.route_live_data(question, TENANT, REPORTS_ONLY)
            assert result["authorized"] is True, question

    def test_company_gates_require_tenant_settings(self, current_month, gap_db):
        result = live.route_live_data("working hours", TENANT,
                                      lambda p: p == "tenant.settings.read")
        assert result["authorized"] is True


# ─── Gateway routing: operational gaps never reach RAG ──────────────────────

class TestGatewayRouting:
    @pytest.mark.parametrize("message,intent", [
        ("attendance by department", "attendance_by_department"),
        ("attendance comparison", "attendance_comparison"),
        ("wfh reports", "attendance_wfh"),
        ("overtime reports", "attendance_overtime"),
        ("shift reports", "attendance_shift_report"),
        ("attendance anomalies", "attendance_anomalies"),
        ("rejected leaves", "leave_rejected"),
        ("leave analytics", "leave_analytics"),
        ("leave by employee", "leave_ranking"),
        ("long leave employees", "leave_long"),
        ("lowest paid employees", "payroll_top_paid"),
        ("salary disbursement reports", "payroll_paid_report"),
        ("department listings", "employee_departments"),
        ("exits", "employee_exits"),
        ("workforce growth", "employee_headcount_growth"),
        ("active vs inactive employees", "employee_active_vs_inactive"),
        ("rejected resignations", "resignation_rejected"),
        ("resignation analytics", "resignation_analytics"),
        ("attrition trends", "resignation_attrition_trend"),
        ("executive summary", "hr_dashboard"),
        ("critical actions", "hr_alerts"),
        ("operational health", "hr_dashboard"),
        ("branches", "company_profile"),
        ("working hours", "company_profile"),
    ])
    def test_routes_live_and_never_falls_back(self, current_month, gap_db, message, intent):
        with patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query(message, TENANT, ALLOW_ALL)
        assert result["route"] == "live_data", message
        assert result["response_mode"] == "deterministic_live_data", message
        assert result["intent"] == intent, message
        unified.return_value.handle_query.assert_not_called(), message


# ─── Existing behavior preservation (no shadowing) ──────────────────────────

class TestPinnedBehaviorPreserved:
    @pytest.mark.parametrize("question,intent", [
        ("which employee is WFH today?", "attendance_wfh"),
        ("who is working from home today?", "attendance_wfh"),
        ("inactive employees", "employee_inactive"),
        ("active employees", "employee_active"),
        ("employees by department", "employee_departments"),
        ("headcount by department", "employee_departments"),
        ("total salary disbursed", "payroll_paid_report"),
        ("pending salary disbursals", "payroll_pending"),
        ("highest paid employee", "payroll_top_paid"),
        ("who got paid this month", "payroll_paid_employees"),
        ("pending approvals", "pending_approvals"),
        ("pending leave", "leave_pending"),
        ("pending resignations", "resignation_pending"),
        ("approved resignations", "resignation_approved"),
        ("who resigned this month?", "resignation_month"),
        ("company profile", "company_profile"),
        ("about company", "company_profile"),
        ("company information", "company_profile"),
    ])
    def test_adjacent_intents_unchanged(self, current_month, gap_db, question, intent):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        got = result["intent"] if result else None
        assert got == intent, (question, got)

    def test_leave_policy_stays_knowledge_at_gateway(self):
        assert classify_query("leave policy")[0] is False
        unified_svc = MagicMock()
        unified_svc.handle_query.return_value = {
            "success": True, "answer": "Leave accrues monthly.",
            "confidence": 0.9,
            "sources": [{"name": "Policies", "type": "policy", "title": "Leave Policy"}],
            "intent": "SEARCH_POLICY", "intent_confidence": 0.8}
        with patch("services.ai_gateway_service.get_unified_service",
                   return_value=unified_svc):
            result = AIGatewayService().handle_query("leave policy", TENANT, ALLOW_ALL)
        assert result["route"] == "knowledge"
        assert result["source_type"] == "policy"
        unified_svc.handle_query.assert_called_once()

    def test_overtime_policy_hits_policy_intent_not_report(self, current_month, monkeypatch):
        """'overtime policy' classifies operational (pre-existing strong-term
        precedence) and is answered by the pre-existing company_policy intent -
        never by the overtime report handler, never by RAG."""
        monkeypatch.setattr(live, "_query", lambda sql, params, one=False: [])
        with patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query("overtime policy", TENANT, ALLOW_ALL)
        assert result["route"] == "live_data"
        assert result["intent"] == "company_policy"
        assert "No active company policies are currently available." in result["response"]
        unified.return_value.handle_query.assert_not_called()

    def test_lowest_paid_uses_ascending_order(self, current_month, monkeypatch):
        """The lowest-paid query must sort ascending, highest-paid descending."""
        calls = []

        def recording_query(sql, params, one=False):
            calls.append(sql)
            return fake_gap_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("lowest paid employees", TENANT, ALLOW_ALL)
        assert "ORDER BY net_salary ASC" in calls[0]
        calls.clear()
        live.route_live_data("highest paid employees", TENANT, ALLOW_ALL)
        assert "ORDER BY net_salary DESC" in calls[0]


# ─── Endpoint: full gateway path for a fixed gap ────────────────────────────

class TestEndpoint:
    def test_admin_ai_chat_overtime_report(self, current_month):
        from routes.admin_ai import admin_ai_bp
        app = Flask(__name__)

        @app.before_request
        def set_context():
            g.tenant_id = TENANT
            g.user_role = "Admin"
            g.employee_id = 101
            g.permissions = {"*"}

        app.register_blueprint(admin_ai_bp, url_prefix="/api/admin-ai")
        client = app.test_client()
        with patch("services.chatbot_live_data.get_db_connection") as conn, \
                patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            cursor = MagicMock()
            cursor.fetchone.return_value = {"shift_start": "09:00:00", "shift_end": "18:00:00"}
            cursor.fetchall.return_value = [dict(r) for r in PEOPLE_ROWS]
            conn.return_value.cursor.return_value = cursor
            resp = client.post("/api/admin-ai/chat", json={"message": "overtime reports"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert "Overtime report for September 2026" in data["answer"]
        assert "12.5 overtime hours" in data["answer"]
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()
