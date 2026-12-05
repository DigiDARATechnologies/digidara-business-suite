"""The AI chatbot endpoints are restricted to admin roles."""
import pytest
from flask import Flask, g

import services.chatbot_live_data as live


def _client(role):
    from routes.admin_ai import admin_ai_bp
    from routes.chatbot import chatbot_bp
    app = Flask(__name__)

    @app.before_request
    def ctx():
        g.tenant_id = 41
        g.user_role = role
        g.permissions = frozenset()

    app.register_blueprint(admin_ai_bp, url_prefix='/api/admin-ai')
    app.register_blueprint(chatbot_bp, url_prefix='/api/chatbot')
    return app.test_client()


@pytest.mark.parametrize("role", ["EMPLOYEE", "Employee", ""])
@pytest.mark.parametrize("path", ["/api/admin-ai/chat", "/api/chatbot/ask"])
def test_non_admin_forbidden(role, path):
    assert _client(role).post(path, json={"message": "hi"}).status_code == 403


@pytest.mark.parametrize("text,intent", [
    ("could you give me the attendance details of janani from the date of joining", "employee_attendance_detail"),
    ("janani roy attendance this month", "employee_attendance_detail"),
    ("leave history of Priya Kumar", "employee_leave_detail"),
    ("Priya's leaves this month", "employee_leave_detail"),
    ("show approved leave requests this month", "leave_requests_detail"),
    ("permission requests today", "leave_requests_detail"),
    ("show leave requests", "leave_requests"),
    ("show today's attendance", "attendance_detailed"),
])
def test_admin_queries_route_to_expected_intent(text, intent):
    first = next(i.name for i in live.LIVE_DATA_INTENTS if i.matcher(text))
    assert first == intent
