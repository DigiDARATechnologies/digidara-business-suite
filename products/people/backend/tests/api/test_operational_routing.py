"""Regression tests: operational queries must never reach the knowledge gateway.

Covers the reported regression where "Show today's attendance summary",
"Who is absent today?", "Who is late today?", "Show leave requests" and
"Show pending approvals" were intercepted by UnifiedAIService and answered
with the knowledge-base fallback message. Operational domains (attendance,
leave, payroll, tasks, employee, approvals) must be served by the existing
live handlers; only knowledge questions go to UnifiedAIService.
"""
from unittest.mock import patch, MagicMock

from flask import Flask, g

from services.query_classifier import classify_query, is_knowledge_query, is_operational_query

ALLOW_ALL = lambda perm: True  # noqa: E731
FORBID_ALL = lambda perm: False  # noqa: E731

KB_FALLBACK = "couldn't find specific information"


def _client():
    from routes.chatbot import chatbot_bp
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 41
        g.user_role = "Admin"
        g.employee_id = 101
        g.permissions = {"*"}

    app.register_blueprint(chatbot_bp, url_prefix="/api/chatbot")
    return app.test_client()


def _mock_live_db(fetchone=None, fetchall=None):
    """Patch get_db_connection inside the live-data module namespace."""
    conn = MagicMock()
    cursor = MagicMock()
    cursor.fetchone.return_value = fetchone if fetchone is not None else {}
    cursor.fetchall.return_value = fetchall if fetchall is not None else []
    conn.cursor.return_value = cursor
    return patch("services.chatbot_live_data.get_db_connection", return_value=conn)


# ─── Query classification ───────────────────────────────────────────────────

class TestQueryClassification:
    def test_reported_attendance_queries_are_operational(self):
        for message, domain in (("Show today's attendance summary", "attendance"),
                                ("Who is absent today?", "attendance"),
                                ("Who is late today?", "attendance")):
            assert classify_query(message) == (True, domain), message

    def test_leave_and_approval_queries_are_operational(self):
        assert classify_query("Show leave requests") == (True, "leave")
        assert classify_query("Show pending approvals") == (True, "approvals")

    def test_knowledge_queries_stay_knowledge(self):
        for message in ("leave policy", "What is the leave policy?",
                        "What is the probation period?", "latest announcements",
                        "can you share policies", "attendance policy",
                        "Show me the employee handbook",
                        "Where can I find the employee handbook?",
                        "policies on employee attendance"):
            assert is_knowledge_query(message), message

    def test_domain_with_action_word_is_operational(self):
        assert is_operational_query("What is my leave balance?")
        assert is_operational_query("my salary details")
        assert is_operational_query("show pending leave requests")

    def test_routing_order_attendance_before_leave(self):
        assert classify_query("Show today's attendance summary and leave requests")[1] == "attendance"

    def test_strong_terms_do_not_catch_latest(self):
        assert not is_operational_query("latest announcements")


# ─── /api/chatbot/ask: operational queries must hit live handlers ───────────

class TestChatbotOperationalRouting:
    def test_attendance_summary_returns_operational_data(self):
        client = _client()
        with _mock_live_db(fetchone={"total": 10, "present": 7, "absent": 2,
                                     "late": 1, "on_leave": 1}), \
                patch("routes.chatbot._unified_service") as gateway, \
                patch("routes.chatbot.AIWebsiteAssistant") as assistant:
            resp = client.post("/api/chatbot/ask", json={"message": "Show today's attendance summary"})
        data = resp.json
        assert resp.status_code == 200
        assert data["success"] is True
        assert data["response_mode"] == "deterministic_live_data"
        # "…attendance summary" now reaches the summary handler; the detailed
        # matcher used to swallow it. The regression this test guards is that
        # the phrasing is served by live data and never the KB fallback.
        assert data["intent"] == "attendance_summary"
        assert "Attendance Summary" in data["response"]
        gateway.handle_query.assert_not_called()
        assistant.handle.assert_not_called()

    def test_who_is_absent_today_never_returns_kb_fallback(self):
        client = _client()
        rows = [{"employee_name": "Asha Rao", "department": "Engineering"}]
        with _mock_live_db(fetchall=rows), \
                patch("routes.chatbot._unified_service") as gateway, \
                patch("routes.chatbot.AIWebsiteAssistant") as assistant:
            resp = client.post("/api/chatbot/ask", json={"message": "Who is absent today?"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert KB_FALLBACK not in data["response"]
        assert "Asha Rao" in data["response"]
        gateway.handle_query.assert_not_called()

    def test_who_is_late_today_is_operational(self):
        client = _client()
        with _mock_live_db(fetchall=[{"employee_name": "Vikram Das", "department": "Sales"}]), \
                patch("routes.chatbot._unified_service") as gateway:
            resp = client.post("/api/chatbot/ask", json={"message": "Who is late today?"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert KB_FALLBACK not in data["response"]
        assert "Vikram Das" in data["response"]
        gateway.handle_query.assert_not_called()

    def test_show_leave_requests_is_operational(self):
        client = _client()
        rows = [{"employee_name": "Meera Nair", "employee_id": 12,
                 "leave_type": "Casual Leave", "start_date": "2026-09-10",
                 "end_date": "2026-09-11", "status": "pending"}]
        with _mock_live_db(fetchall=rows), \
                patch("routes.chatbot._unified_service") as gateway:
            resp = client.post("/api/chatbot/ask", json={"message": "Show leave requests"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert KB_FALLBACK not in data["response"]
        assert "Meera Nair" in data["response"]
        gateway.handle_query.assert_not_called()

    def test_show_pending_approvals_is_operational(self):
        client = _client()
        with _mock_live_db(fetchall=[]), \
                patch("routes.chatbot._unified_service") as gateway:
            resp = client.post("/api/chatbot/ask", json={"message": "Show pending approvals"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "deterministic_live_data"
        assert KB_FALLBACK not in data["response"]
        gateway.handle_query.assert_not_called()

    def test_no_permission_falls_back_past_gateway(self):
        """Without leave.approve the request must not leak into the gateway."""
        client = _client()
        with patch("routes.chatbot.has_permission", FORBID_ALL), \
                patch("routes.chatbot._unified_service") as gateway, \
                patch("routes.chatbot.AIWebsiteAssistant") as assistant:
            assistant.handle.return_value = {"response": "local answer",
                                             "intent": "UNKNOWN", "response_mode": "local_fallback"}
            resp = client.post("/api/chatbot/ask", json={"message": "Show leave requests"})
        data = resp.json
        assert resp.status_code == 200
        assert KB_FALLBACK not in data["response"]
        gateway.handle_query.assert_not_called()

    def test_knowledge_query_still_uses_gateway(self):
        client = _client()
        unified = {"success": True, "answer": "The probation period is six months.",
                   "confidence": 0.9, "intent": "SEARCH_POLICY", "intent_confidence": 0.8,
                   "sources": [{"name": "Policies", "type": "policy", "title": "Probation Policy"}]}
        with patch("routes.chatbot.route_live_data", return_value=None), \
                patch("routes.chatbot.route_workflow_guidance", return_value=None), \
                patch("routes.chatbot._unified_service") as gateway:
            gateway.handle_query.return_value = unified
            resp = client.post("/api/chatbot/ask", json={"message": "What is the probation period?"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "unified_rag"
        assert data["sources"][0]["title"] == "Probation Policy"


# ─── /api/admin-ai/chat: operational queries route to live data handlers ────

class TestAdminAiOperationalRouting:
    def _client(self):
        from routes.admin_ai import admin_ai_bp
        app = Flask(__name__)

        @app.before_request
        def set_context():
            g.tenant_id = 41
            g.user_role = "Admin"
            g.employee_id = 101
            g.permissions = {"*"}

        app.register_blueprint(admin_ai_bp, url_prefix="/api/admin-ai")
        return app.test_client()

    def test_attendance_summary_routes_to_live_data(self):
        """Operational query → live data handler; never gateway or KB search."""
        client = self._client()
        with patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy, \
                patch("routes.admin_ai.route_live_data") as live:
            live.return_value = {"response": "Attendance summary for today: 10 employees, "
                                 "7 present, 2 absent, 1 on leave.",
                                 "intent": "attendance_detailed", "authorized": True}
            resp = client.post("/api/admin-ai/chat", json={"message": "Show today's attendance summary"})
        data = resp.json
        assert resp.status_code == 200
        assert data["source_type"] == "live_data"
        assert data["source_name"] == "attendance_detailed"
        assert data["response_mode"] == "deterministic_live_data"
        assert data["authorized"] is True
        assert KB_FALLBACK not in data["answer"]
        live.assert_called_once()
        gateway.handle_query.assert_not_called()
        legacy.assert_not_called()

    def test_all_five_reported_queries_never_search_knowledge(self):
        client = self._client()
        for message in ("Show today's attendance summary", "Who is absent today?",
                        "Who is late today?", "Show leave requests", "Show pending approvals"):
            with patch("routes.admin_ai._ai_service") as gateway, \
                    patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy, \
                    patch("routes.admin_ai.route_live_data") as live:
                live.return_value = {"response": f"live data for {message!r}",
                                     "intent": "operational_handler", "authorized": True}
                resp = client.post("/api/admin-ai/chat", json={"message": message})
            data = resp.json
            assert resp.status_code == 200, message
            assert data["response_mode"] == "deterministic_live_data", message
            assert KB_FALLBACK not in data["answer"], message
            live.assert_called_once(), message
            gateway.handle_query.assert_not_called(), message
            legacy.assert_not_called(), message

    def test_operational_handler_miss_returns_operational_miss(self):
        """Handler miss → operational-miss message, never the KB fallback, and
        the knowledge-only service is never consulted (requirement 6)."""
        client = self._client()
        with patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy, \
                patch("routes.admin_ai.route_live_data") as live:
            live.return_value = None
            resp = client.post("/api/admin-ai/chat", json={"message": "Who is absent today?"})
        data = resp.json
        assert resp.status_code == 200
        assert data["response_mode"] == "operational_no_data"
        assert KB_FALLBACK not in data["answer"]
        legacy.assert_not_called()
        gateway.handle_query.assert_not_called()

    def test_knowledge_query_still_delegates(self):
        client = self._client()
        unified = {"success": True, "answer": "Six months.", "confidence": 0.9,
                   "sources": [{"name": "Policies", "type": "policy", "title": "Probation Policy"}],
                   "intent": "SEARCH_POLICY", "intent_confidence": 0.8}
        with patch("routes.admin_ai._ai_service") as gateway, \
                patch("routes.admin_ai.AdminAIChatService.handle_query") as legacy:
            gateway.handle_query.return_value = unified
            resp = client.post("/api/admin-ai/chat", json={"message": "What is the probation period?"})
        data = resp.json
        assert resp.status_code == 200
        assert data["source_type"] == "Policy"
        legacy.assert_not_called()