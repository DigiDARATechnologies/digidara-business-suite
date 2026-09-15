"""Phase 3C HR dashboard regression tests.

The consolidated executive dashboard intent ("hr_dashboard") must serve:
- "show hr dashboard", "workforce dashboard", "management dashboard",
  "organization summary", "daily hr report"
with a single deterministic, tenant-scoped, permission-aware response:

HR Dashboard

Total Employees: X
Present: X
Absent: X
On Leave: X
Late: X

Pending Leave Requests: X
Pending Approvals: X
Pending Resignations: X

Payroll Generated: X
Payroll Pending: X

New Joiners This Month: X

The pre-existing "workforce summary" composite keeps its historical behavior.
"""
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask, g

import services.chatbot_live_data as live
from services.ai_gateway_service import AIGatewayService
from services.query_classifier import classify_query, is_knowledge_query

ALLOW_ALL = lambda perm: True  # noqa: E731
NO_PERMS = lambda perm: False  # noqa: E731
REPORTS_ONLY = lambda perm: perm == "reports.read"  # noqa: E731

TENANT = 41
OTHER_TENANT = 77

DASHBOARD_QUERIES = [
    "show hr dashboard", "workforce dashboard", "management dashboard",
    "organization summary", "daily hr report", "HR dashboard",
]


@pytest.fixture
def current_month(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 9))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)


def fake_dashboard_db(sql, params, one=False):
    if one:
        if "on_leave" in sql:  # today's attendance snapshot / summary
            return {"total": 25, "present": 18, "absent": 4, "late": 2, "on_leave": 3}
        if "FROM leave_requests" in sql:
            return {"total": 7}
        if "FROM resignation_requests" in sql:
            return {"total": 5}
        if "FROM payroll" in sql:
            if "record_count" in sql:  # legacy workforce_summary payroll block
                return {"record_count": 12, "generated_count": 9, "pending_count": 4,
                        "gross": 30000, "total_deductions": 2000, "net": 28000}
            return {"generated_count": 9, "pending_count": 4}
        if "joining_date" in sql:
            return {"total": 6}
        return {"total": 25}  # employees count
    return []


@pytest.fixture
def dashboard_db(monkeypatch):
    monkeypatch.setattr(live, "_query", fake_dashboard_db)


# ─── Classifier: dashboard phrasings are operational ────────────────────────

class TestClassifier:
    @pytest.mark.parametrize("message,domain", [
        ("show hr dashboard", "operational"),
        ("workforce dashboard", "employee"),
        ("management dashboard", "operational"),
        ("organization summary", "operational"),
        ("daily hr report", "attendance"),
        ("workforce summary", "employee"),
    ])
    def test_dashboard_queries_are_operational(self, message, domain):
        assert classify_query(message) == (True, domain), message

    @pytest.mark.parametrize("message", [
        "leave policy", "company dashboard policy", "employee handbook",
    ])
    def test_knowledge_stays_knowledge(self, message):
        assert is_knowledge_query(message), message


# ─── Intent routing and response formatting ─────────────────────────────────

EXPECTED_LINES = [
    "HR Dashboard",
    "Total Employees: 25",
    "Present: 18",
    "Absent: 4",
    "On Leave: 3",
    "Late: 2",
    "Pending Leave Requests: 7",
    "Pending Approvals: 7",
    "Pending Resignations: 5",
    "Payroll Generated: 9",
    "Payroll Pending: 4",
    "New Joiners This Month: 6",
]


class TestIntentRouting:
    @pytest.mark.parametrize("question", DASHBOARD_QUERIES)
    def test_dashboard_queries_route_to_hr_dashboard(self, current_month, dashboard_db,
                                                     question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "hr_dashboard", question
        assert result["authorized"] is True

    def test_workforce_summary_keeps_existing_intent(self, current_month, monkeypatch):
        """Pin: the pre-existing composite intent is not shadowed."""
        monkeypatch.setattr(live, "_query", fake_dashboard_db)
        result = live.route_live_data("workforce summary", TENANT, ALLOW_ALL)
        assert result["intent"] == "workforce_summary"
        assert result["intent"] != "hr_dashboard"


class TestResponseFormatting:
    @pytest.mark.parametrize("question", DASHBOARD_QUERIES)
    def test_full_dashboard_layout(self, current_month, dashboard_db, question):
        response = live.route_live_data(question, TENANT, ALLOW_ALL)["response"]
        for line in EXPECTED_LINES:
            assert line in response, (question, line, response)

    def test_section_ordering(self, current_month, dashboard_db):
        response = live.route_live_data("show hr dashboard", TENANT, ALLOW_ALL)["response"]
        positions = [response.find(marker) for marker in
                     ("HR Dashboard", "Total Employees:", "Pending Leave Requests:",
                      "Pending Resignations:", "Payroll Generated:", "New Joiners This Month:")]
        assert all(p >= 0 for p in positions)
        assert positions == sorted(positions)

    def test_snapshot_uses_today_semantics(self, current_month, dashboard_db):
        """The snapshot block mirrors the existing attendance summary contract."""
        response = live.route_live_data("show hr dashboard", TENANT, ALLOW_ALL)["response"]
        workforce_block = response.split("HR Dashboard", 1)[1].split("Pending", 1)[0]
        assert "Total Employees: 25" in workforce_block
        assert "Present: 18" in workforce_block
        assert "On Leave: 3" in workforce_block


# ─── Tenant isolation ───────────────────────────────────────────────────────

class TestTenantIsolation:
    def test_every_dashboard_query_is_tenant_scoped(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append((sql, params))
            return fake_dashboard_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("show hr dashboard", TENANT, ALLOW_ALL)
        assert calls
        for sql, params in calls:
            assert "tenant_id=%s" in sql, sql
            assert TENANT in params, (sql, params)

    def test_other_tenant_id_is_used_verbatim(self, current_month, monkeypatch):
        seen = []

        def recording_query(sql, params, one=False):
            seen.append(params)
            return fake_dashboard_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("show hr dashboard", OTHER_TENANT, ALLOW_ALL)
        assert seen and all(OTHER_TENANT in params for params in seen)


# ─── Permission model (workforce_summary pattern) ───────────────────────────

class TestPermissions:
    def test_no_permission_denies_without_querying(self, current_month, monkeypatch):
        monkeypatch.setattr(
            live, "_query", lambda *a, **k: pytest.fail("query entered without permission"))
        result = live.route_live_data("show hr dashboard", TENANT, NO_PERMS)
        assert result["authorized"] is False
        assert "permission" in result["response"].lower()

    def test_reports_read_alone_sees_full_dashboard(self, current_month, dashboard_db):
        response = live.route_live_data("show hr dashboard", TENANT, REPORTS_ONLY)["response"]
        for line in EXPECTED_LINES:
            assert line in response, line


# ─── Gateway routing: never knowledge, never fallback ───────────────────────

class TestGatewayRouting:
    @pytest.mark.parametrize("message", DASHBOARD_QUERIES)
    def test_routes_live_and_never_falls_back(self, current_month, dashboard_db, message):
        with patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query(message, TENANT, ALLOW_ALL)
        assert result["route"] == "live_data", message
        assert result["response_mode"] == "deterministic_live_data", message
        assert result["intent"] == "hr_dashboard", message
        assert result["source_type"] == "live_data", message
        unified.return_value.handle_query.assert_not_called(), message


# ─── Endpoint contracts (no endpoint changes: existing URLs only) ───────────

def _make_app(bp, url_prefix):
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = TENANT
        g.user_role = "Admin"
        g.employee_id = 101
        g.permissions = {"*"}

    app.register_blueprint(bp, url_prefix=url_prefix)
    return app.test_client()


def _dashboard_cursor():
    cursor = MagicMock()
    cursor.fetchone.return_value = {"total": 25, "present": 18, "absent": 4,
                                    "late": 2, "on_leave": 3, "generated_count": 9,
                                    "pending_count": 4}
    cursor.fetchall.return_value = []
    return cursor


class TestEndpoints:
    def test_chatbot_ask_serves_dashboard(self, current_month):
        from routes.chatbot import chatbot_bp
        client = _make_app(chatbot_bp, "/api/chatbot")
        with patch("services.chatbot_live_data.get_db_connection") as conn, \
                patch("routes.chatbot._unified_service") as unified, \
                patch("routes.chatbot.AIWebsiteAssistant") as assistant:
            conn.return_value.cursor.return_value = _dashboard_cursor()
            resp = client.post("/api/chatbot/ask", json={"message": "show hr dashboard"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert data["intent"] == "hr_dashboard"
        assert data["authorized"] is True
        assert "HR Dashboard" in data["response"]
        assert "Total Employees: 25" in data["response"]
        unified.handle_query.assert_not_called()
        assistant.handle.assert_not_called()

    def test_admin_ai_chat_serves_dashboard(self, current_month):
        from routes.admin_ai import admin_ai_bp
        client = _make_app(admin_ai_bp, "/api/admin-ai")
        with patch("services.chatbot_live_data.get_db_connection") as conn, \
                patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            conn.return_value.cursor.return_value = _dashboard_cursor()
            resp = client.post("/api/admin-ai/chat", json={"message": "workforce dashboard"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert "Payroll Pending: 4" in data["answer"]
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()


# ─── Pins: adjacent behavior unchanged ──────────────────────────────────────

class TestPinnedBehaviorPreserved:
    def test_how_questions_still_go_to_workflow(self):
        assert live.route_live_data("how do I use reports?", TENANT, ALLOW_ALL) is None
        assert live.route_workflow_guidance("how do I use reports?")["intent"] \
            == "WORKFLOW_GUIDANCE"

    def test_workforce_summary_content_contract_unchanged(self, current_month, monkeypatch):
        monkeypatch.setattr(live, "_query", fake_dashboard_db)
        response = live.route_live_data("workforce summary", TENANT, ALLOW_ALL)["response"]
        assert "Attendance Summary" in response
        assert "active/non-terminated employees" in response
        assert "Payroll Summary" in response
