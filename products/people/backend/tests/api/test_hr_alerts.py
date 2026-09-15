"""Phase 3D executive alerts regression tests.

The consolidated alerts intent ("hr_alerts") must serve:
- "what needs attention today", "workforce alerts", "hr alerts",
  "critical issues", "workforce risks"
with a deterministic, tenant-scoped, permission-aware digest:

HR Alerts

• Pending resignations: X
• Pending leave approvals: X
• Employees absent multiple days: X
• Payroll pending: X

Adjacent pending-* intents (pending approvals / pending leave / pending
resignations / pending payroll approvals) must keep their existing handlers.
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
LEAVE_ONLY = lambda perm: perm == "leave.approve"  # noqa: E731

TENANT = 41
OTHER_TENANT = 77

ALERT_QUERIES = [
    "what needs attention today", "workforce alerts", "hr alerts",
    "critical issues", "workforce risks",
]


@pytest.fixture
def current_month(monkeypatch):
    monkeypatch.setattr(live, "today_local", lambda: date(2026, 9, 9))
    monkeypatch.setattr(live, "get_company_holiday", lambda value: None)


def fake_alerts_db(sql, params, one=False):
    if one:
        if "FROM resignation_requests" in sql:
            return {"total": 5}
        if "FROM leave_requests" in sql:
            return {"total": 7}
        if "repeated_absences" in sql:
            return {"total": 3}
        if "FROM payroll" in sql:
            return {"total": 4}
    return []


@pytest.fixture
def alerts_db(monkeypatch):
    monkeypatch.setattr(live, "_query", fake_alerts_db)


# ─── Classifier: alert phrasings are operational ────────────────────────────

class TestClassifier:
    @pytest.mark.parametrize("message", ALERT_QUERIES)
    def test_alert_queries_are_operational(self, message):
        assert classify_query(message)[0] is True, message

    @pytest.mark.parametrize("message,domain", [
        ("workforce alerts", "employee"),
        ("workforce risks", "employee"),
    ])
    def test_alert_domain_resolution(self, message, domain):
        assert classify_query(message) == (True, domain), message

    @pytest.mark.parametrize("message", [
        "leave policy", "escalation policy", "employee handbook",
    ])
    def test_knowledge_stays_knowledge(self, message):
        assert is_knowledge_query(message), message


# ─── Intent routing and response formatting ─────────────────────────────────

class TestIntentRouting:
    @pytest.mark.parametrize("question", ALERT_QUERIES)
    def test_alert_queries_route_to_hr_alerts(self, current_month, alerts_db, question):
        result = live.route_live_data(question, TENANT, ALLOW_ALL)
        assert result["intent"] == "hr_alerts", question
        assert result["authorized"] is True


class TestResponseFormatting:
    EXPECTED_BULLETS = [
        "HR Alerts",
        "• Pending resignations: 5",
        "• Pending leave approvals: 7",
        "• Employees absent multiple days: 3",
        "• Payroll pending: 4",
    ]

    @pytest.mark.parametrize("question", ALERT_QUERIES)
    def test_full_alert_digest(self, current_month, alerts_db, question):
        response = live.route_live_data(question, TENANT, ALLOW_ALL)["response"]
        for line in self.EXPECTED_BULLETS:
            assert line in response, (question, line, response)

    def test_bullet_ordering(self, current_month, alerts_db):
        response = live.route_live_data("what needs attention today", TENANT, ALLOW_ALL)["response"]
        positions = [response.find(marker) for marker in
                     ("Pending resignations:", "Pending leave approvals:",
                      "Employees absent multiple days:", "Payroll pending:")]
        assert all(p >= 0 for p in positions)
        assert positions == sorted(positions)


# ─── Tenant isolation ───────────────────────────────────────────────────────

class TestTenantIsolation:
    def test_every_alerts_query_is_tenant_scoped(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append((sql, params))
            return fake_alerts_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("what needs attention today", TENANT, ALLOW_ALL)
        assert calls
        for sql, params in calls:
            assert "tenant_id=%s" in sql, sql
            assert TENANT in params, (sql, params)

    def test_other_tenant_id_is_used_verbatim(self, current_month, monkeypatch):
        seen = []

        def recording_query(sql, params, one=False):
            seen.append(params)
            return fake_alerts_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.route_live_data("hr alerts", OTHER_TENANT, ALLOW_ALL)
        assert seen and all(OTHER_TENANT in params for params in seen)


# ─── Permission model (workforce_summary pattern) ───────────────────────────

class TestPermissions:
    def test_no_permission_denies_without_querying(self, current_month, monkeypatch):
        monkeypatch.setattr(
            live, "_query", lambda *a, **k: pytest.fail("query entered without permission"))
        result = live.route_live_data("hr alerts", TENANT, NO_PERMS)
        assert result["authorized"] is False
        assert "permission" in result["response"].lower()

    def test_reports_read_alone_sees_all_bullets(self, current_month, alerts_db):
        response = live.route_live_data("hr alerts", TENANT, REPORTS_ONLY)["response"]
        assert "• Pending resignations: 5" in response
        assert "• Pending leave approvals: 7" in response
        assert "• Employees absent multiple days: 3" in response
        assert "• Payroll pending: 4" in response

    def test_sections_follow_permissions_without_reports_read(self, current_month, monkeypatch):
        """Defense in depth: sections are individually permission-gated."""
        monkeypatch.setattr(live, "_query", fake_alerts_db)
        response = live.hr_alerts_report(TENANT, LEAVE_ONLY)
        assert "• Pending leave approvals: 7" in response
        assert "Pending resignations" not in response
        assert "Payroll pending" not in response

    def test_absentee_bullet_uses_month_window(self, current_month, monkeypatch):
        calls = []

        def recording_query(sql, params, one=False):
            calls.append((sql, params))
            return fake_alerts_db(sql, params, one)

        monkeypatch.setattr(live, "_query", recording_query)
        live.hr_alerts_report(TENANT, REPORTS_ONLY)
        absent_sql = next(sql for sql, _ in calls if "repeated_absences" in sql)
        absent_params = next(params for sql, params in calls if "repeated_absences" in sql)
        assert "LOWER(TRIM(a.status))='absent'" in absent_sql
        assert "HAVING COUNT(*) >= 2" in absent_sql
        assert absent_params == (TENANT, date(2026, 9, 1), date(2026, 9, 9))


# ─── Gateway routing: never knowledge, never fallback ───────────────────────

class TestGatewayRouting:
    @pytest.mark.parametrize("message", ALERT_QUERIES)
    def test_routes_live_and_never_falls_back(self, current_month, alerts_db, message):
        with patch("services.ai_gateway_service.get_unified_service") as unified:
            result = AIGatewayService().handle_query(message, TENANT, ALLOW_ALL)
        assert result["route"] == "live_data", message
        assert result["response_mode"] == "deterministic_live_data", message
        assert result["intent"] == "hr_alerts", message
        assert result["source_type"] == "live_data", message
        unified.return_value.handle_query.assert_not_called(), message


# ─── Endpoint contract ──────────────────────────────────────────────────────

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
    def test_alerts_endpoint(self, current_month):
        client = _make_admin_client()
        with patch("services.chatbot_live_data.get_db_connection") as conn, \
                patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            cursor = MagicMock()
            cursor.fetchone.side_effect = [
                {"total": 5}, {"total": 7}, {"total": 3}, {"total": 4}]
            cursor.fetchall.return_value = []
            conn.return_value.cursor.return_value = cursor
            resp = client.post("/api/admin-ai/chat",
                               json={"message": "what needs attention today"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert "HR Alerts" in data["answer"]
        assert "• Pending resignations: 5" in data["answer"]
        assert "• Payroll pending: 4" in data["answer"]
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()


# ─── Pins: adjacent pending-* intents unchanged ─────────────────────────────

class TestPinnedBehaviorPreserved:
    def test_pending_intents_not_shadowed_by_alerts(self, current_month, monkeypatch):
        monkeypatch.setattr(live, "_query", fake_alerts_db)
        assert live.route_live_data("pending approvals", TENANT, ALLOW_ALL)["intent"] \
            == "pending_approvals"
        assert live.route_live_data("pending leave", TENANT, ALLOW_ALL)["intent"] \
            == "leave_pending"
        assert live.route_live_data("pending resignations", TENANT, ALLOW_ALL)["intent"] \
            == "resignation_pending"
        assert live.route_live_data("pending payroll approvals", TENANT, ALLOW_ALL)["intent"] \
            == "payroll_pending"

    def test_alert_queries_are_not_workflow(self):
        for question in ALERT_QUERIES:
            assert live.route_workflow_guidance(question) is None, question