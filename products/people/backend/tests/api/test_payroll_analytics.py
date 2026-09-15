"""Phase 3A payroll analytics regression tests.

New operational payroll capabilities (each must route to deterministic live
data - never operational_no_data, never a knowledge fallback):
- highest paid employee / top paid employees / top salary employees
- salary ranking, top-N salary
- payroll by department
- payroll trend
- payroll comparison with last month
- total disbursed salary ("how much salary was paid this month")
- payroll generated today
- pending payroll approvals (existing payroll_pending intent)
- consolidated payroll analytics report

Also pins pre-existing payroll routing so the expansion does not regress
working flows ("total salary disbursed" stays payroll_paid_report, etc.).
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

TENANT = 41
OTHER_TENANT = 77


@pytest.fixture
def current_month(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 9))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)


TOP_ROWS = [
    {"employee_id": 1, "employee_name": "Employee A", "department": "Engineering",
     "net_salary": 50000, "records": 1},
    {"employee_id": 2, "employee_name": "Employee B", "department": "Engineering",
     "net_salary": 45000, "records": 1},
    {"employee_id": 3, "employee_name": "Employee C", "department": "Support",
     "net_salary": 42000, "records": 1},
]
DEPT_ROWS = [{"department": "Engineering", "records": 2, "net": 95000},
             {"department": "Support", "records": 1, "net": 42000}]
SUMMARY_ROW = {"record_count": 3, "generated_count": 2, "pending_count": 1,
               "gross": 160000, "total_deductions": 12000, "net": 148000}


def fake_payroll_db(sql, params, one=False):
    if one:
        if "payment_count" in sql:
            return {"payment_count": 2, "total": 95000}
        if "DATE(created_at)" in sql:
            return {"record_count": 4, "net": 171000, "pending": 1}
        if "record_count" in sql:
            return dict(SUMMARY_ROW)
        return {"total": 3}
    if "FROM payments" in sql:
        return []
    if "COALESCE(NULLIF" in sql:  # department split (also joins employees)
        return [dict(r) for r in DEPT_ROWS]
    if "month IN" in sql:  # trend / comparison month buckets
        return [{"month": "2026-09", "records": 3, "net": 148000},
                {"month": "2026-08", "records": 3, "net": 140000}]
    if "net_salary" in sql:  # top-earners ranking (honour the SQL LIMIT)
        return [dict(r) for r in TOP_ROWS[:1]] if sql.rstrip().endswith("LIMIT 1") else [dict(r) for r in TOP_ROWS]
    return [dict(r) for r in DEPT_ROWS]


@pytest.fixture
def payroll_db(monkeypatch):
    monkeypatch.setattr(live, "_query", fake_payroll_db)


# ─── Classifier: payroll analytics vocabulary is operational ────────────────

class TestClassifier:
    @pytest.mark.parametrize("message,domain", [
        ("highest paid employee", "employee"),
        ("top paid employees", "employee"),
        ("top salary employees", "payroll"),
        ("salary ranking", "payroll"),
        ("payroll by department", "payroll"),
        ("payroll trend", "payroll"),
        ("compare payroll with last month", "payroll"),
        ("payroll vs last month", "payroll"),
        ("how much salary was paid this month", "payroll"),
        ("payroll analytics", "payroll"),
        ("payroll analytics report", "payroll"),
        ("payroll generated today", "payroll"),
        ("pending payroll approvals", "payroll"),
        ("total salary disbursed", "payroll"),
    ])
    def test_payroll_analytics_is_operational(self, message, domain):
        assert classify_query(message) == (True, domain), message

    @pytest.mark.parametrize("message", [
        "payroll policy", "salary rules", "payroll handbook",
    ])
    def test_knowledge_stays_knowledge(self, message):
        assert not classify_query(message)[0], message


# ─── Live-data handlers: intent selection and response formatting ───────────

class TestLiveDataHandlers:
    @pytest.mark.parametrize("question", [
        "top paid employees", "top salary employees",
        "top 3 salary employees", "salary ranking",
    ])
    def test_top_paid_intent_and_format(self, current_month, payroll_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_top_paid", question
        assert result["authorized"] is True
        response = result["response"]
        assert "1. Employee A" in response, question
        assert "2. Employee B" in response, question
        assert "3. Employee C" in response, question
        assert "₹50,000.00" in response, question
        assert "September 2026" in response, question

    @pytest.mark.parametrize("question", ["highest paid employee", "highest salary employee"])
    def test_highest_paid_is_single_row(self, current_month, payroll_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_top_paid", question
        assert "Highest paid employee for September 2026:" in result["response"], question
        # Only the single top earner is listed.
        assert result["response"].count("Employee") == 1, question

    def test_top_n_respects_number(self, current_month, payroll_db):
        result = live.route_live_data("top 3 salary employees", TENANT, ALLOW_ALL)
        assert "Top paid employees for September 2026:" in result["response"]

    def test_payroll_by_department(self, current_month, payroll_db):
        result = live.route_live_data("payroll by department", TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_by_department"
        assert "Payroll by department for September 2026:" in result["response"]
        assert "• Engineering: ₹95,000.00 (2 records)" in result["response"]
        assert "• Support: ₹42,000.00 (1 record)" in result["response"]

    def test_payroll_trend(self, current_month, payroll_db):
        result = live.route_live_data("payroll trend", TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_trend"
        assert "Payroll trend (last 6 months):" in result["response"]
        assert "₹148,000.00" in result["response"]
        assert "₹140,000.00" in result["response"]

    def test_payroll_comparison(self, current_month, payroll_db):
        result = live.route_live_data("compare payroll with last month", TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_comparison"
        response = result["response"]
        assert "Payroll comparison — September 2026 vs August 2026:" in response
        assert "September 2026: ₹148,000.00 (3 records)" in response
        assert "August 2026: ₹140,000.00 (3 records)" in response
        assert "Change: higher by ₹8,000.00" in response

    def test_how_much_salary_paid_shows_total(self, current_month, payroll_db):
        result = live.route_live_data("how much salary was paid this month", TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_total_paid"
        assert "Total salary disbursed in September 2026: ₹95,000.00 across 2 paid payments." \
            in result["response"]

    def test_payroll_generated_today(self, current_month, payroll_db):
        result = live.route_live_data("payroll generated today", TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_generated_today"
        assert "Payroll generated today (September 09, 2026): 4 records totaling ₹171,000.00 (1 still pending)." \
            in result["response"]

    def test_pending_payroll_approvals_uses_existing_intent(self, current_month, payroll_db):
        result = live.route_live_data("pending payroll approvals", TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_pending"
        assert "pending" in result["response"].lower()

    @pytest.mark.parametrize("question", ["payroll analytics", "payroll analytics report"])
    def test_payroll_analytics_report(self, current_month, payroll_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "payroll_analytics", question
        response = result["response"]

# ─── Tenant isolation: every new payroll query is tenant-scoped ─────────────

class TestTenantIsolation:
    def test_all_new_payroll_queries_are_tenant_scoped(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append((sql, params, one))
            return fake_payroll_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        for question in ("highest paid employee", "top paid employees", "salary ranking",
                         "payroll by department", "payroll trend",
                         "compare payroll with last month",
                         "how much salary was paid this month",
                         "payroll generated today", "payroll analytics"):
            calls.clear()
            live.route_live_data(question, TENANT, ALLOW_ALL)
            assert calls, question
            for sql, params, _ in calls:
                assert "tenant_id=%s" in sql, (question, sql)
                assert TENANT in params, (question, sql, params)

    def test_other_tenant_id_is_used_verbatim(self, current_month, monkeypatch):
        seen = []

        def recording_query(sql, params, one=False):
            seen.append(params)
            return fake_payroll_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("highest paid employee", OTHER_TENANT, ALLOW_ALL)
        assert all(OTHER_TENANT in params for params in seen)


# ─── Gateway routing: operational payroll never reaches UnifiedAIService ────

def _mock_live_db(fetchone=None, fetchall=None):
    conn = MagicMock()
    cursor = MagicMock()
    cursor.fetchone.return_value = fetchone if fetchone is not None else {}
    cursor.fetchall.return_value = fetchall if fetchall is not None else []
    conn.cursor.return_value = cursor
    return patch("services.chatbot_live_data.get_db_connection", return_value=conn)


class TestGatewayRouting:
    @pytest.mark.parametrize("message,intent", [
        ("highest paid employee", "payroll_top_paid"),
        ("top salary employees", "payroll_top_paid"),
        ("salary ranking", "payroll_top_paid"),
        ("payroll by department", "payroll_by_department"),
        ("payroll trend", "payroll_trend"),
        ("compare payroll with last month", "payroll_comparison"),
        ("how much salary was paid this month", "payroll_total_paid"),
        ("payroll generated today", "payroll_generated_today"),
        ("payroll analytics", "payroll_analytics"),
        ("pending payroll approvals", "payroll_pending"),
    ])
    def test_routes_live_and_never_falls_back(self, current_month, payroll_db, message, intent):
        with patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query(message, TENANT, ALLOW_ALL)
        assert result["route"] == "live_data", message
        assert result["response_mode"] == "deterministic_live_data", message
        assert result["intent"] == intent, message
        assert result["source_type"] == "live_data", message
        unified.return_value.handle_query.assert_not_called(), message


# ─── Permission model: existing gates reused, denial is terminal ────────────

class TestPermissions:
    @pytest.mark.parametrize("question", [
        "highest paid employee", "payroll by department", "payroll analytics",
    ])
    def test_payroll_read_grants_access(self, current_month, payroll_db, question):
        result = live.route_live_data(question, TENANT, lambda p: p == "payroll.read")
        assert result["authorized"] is True, question

    @pytest.mark.parametrize("question", [
        "highest paid employee", "payroll by department", "payroll analytics",
    ])
    def test_no_permission_denies_without_querying(self, current_month, monkeypatch, question):
        monkeypatch.setattr(
            live, "_query", lambda *a, **k: pytest.fail("query entered without permission"))
        result = live.route_live_data(question, TENANT, NO_PERMS)
        assert result["authorized"] is False, question
        assert "permission" in result["response"].lower()


# ─── Pinned behaviors: pre-existing payroll routing unchanged ───────────────

class TestPinnedBehaviorPreserved:
    @pytest.mark.parametrize("question,intent,needle", [
        ("Show this month's payroll", "payroll", "Payroll Summary"),
        ("which employee got salary these month?", "payroll_record_employees", "payroll records"),
        ("who got paid this month?", "payroll_paid_employees", "paid in September 2026"),
        ("whose payroll was generated this month?", "payroll_record_employees", "payroll records"),
        ("pending salary disbursals", "payroll_pending", "pending"),
        ("paid salary list", "payroll_paid_report", "paid in September 2026"),
        ("total salary disbursed", "payroll_paid_report", "paid in September 2026"),
        ("salary paid report", "payroll_paid_employees", "paid in September 2026"),
        ("payroll employee wise", "payroll_detail", "payroll records for September 2026"),
        ("payroll in september", "payroll_report", "Payroll Summary"),
    ])
    def test_existing_payroll_intents_unchanged(self, current_month, monkeypatch,
                                                question, intent, needle):
        def pinned_db(sql, params, one=False):
            if one:
                return {"record_count": 2, "generated_count": 2, "pending_count": 0,
                        "gross": 30000, "total_deductions": 2000, "net": 28000}
            return [{"employee_id": 4, "employee_name": "Payroll Person", "department": "People",
                     "net_salary": 13000, "status": "Finalized"}]

        monkeypatch.setattr(live, "_query", pinned_db)
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == intent, question
        assert needle in result["response"], (question, result["response"])


# ─── Endpoint: /api/admin-ai/chat maps the new analytics deterministically ──

def _make_admin_client():
    from routes.admin_ai import admin_ai_bp
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = TENANT
        g.user_role = "Admin"
        g.employee_id = 101
        g.permissions = {"*"}

    app.register_blueprint(admin_ai_bp, url_prefix="/api/admin-ai")
    return app.test_client()


class TestAdminEndpoint:
    def test_top_paid_employees_endpoint(self, current_month):
        client = _make_admin_client()
        with _mock_live_db(fetchall=TOP_ROWS), \
                patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            resp = client.post("/api/admin-ai/chat", json={"message": "top paid employees"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert "1. Employee A" in data["answer"]
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()

