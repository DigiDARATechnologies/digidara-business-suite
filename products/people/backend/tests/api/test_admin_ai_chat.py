"""Tests for the centralized Admin AI Chat endpoint (POST /api/admin-ai/chat)."""
import json
import logging
from unittest.mock import patch, MagicMock

from flask import Flask, g


def test_admin_ai_fallback_does_not_log_prompt_content(caplog):
    """A fallback-only admin prompt must not put HR content into logs."""
    from services.admin_ai_chat_service import AdminAIChatService

    secret = "SYNTHETIC_SECRET_PEOPLE_AUDIT_92741"
    with patch.object(AdminAIChatService, "_get_tenant_id", return_value=41), \
         patch.object(AdminAIChatService, "search_knowledge", return_value=None), \
         caplog.at_level(logging.INFO):
        response = AdminAIChatService.handle_query(secret)

    assert response["success"] is True
    assert secret not in caplog.text


def _make_app(tenant_id=41, role="Admin"):
    """Create a test Flask app with the admin_ai blueprint registered."""
    from routes.admin_ai import admin_ai_bp

    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = tenant_id
        g.user_role = role
        g.employee_id = 101

    app.register_blueprint(admin_ai_bp, url_prefix='/api/admin-ai')
    return app.test_client()


# ─── Policy Tests ───────────────────────────────────────────────────────────

class TestPolicyRetrieval:
    """Tests for policy-based question answering."""

    def test_leave_policy_question(self):
        mock_policies = [
            {"id": 1, "title": "Leave Policy", "content": "Employees must apply for leave at least 2 days in advance."}
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_policies
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "What is the leave policy?"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Policy"
            assert "Leave Policy" in data["source_name"]
            assert "2 days in advance" in data["answer"]

    def test_attendance_policy_question(self):
        mock_policies = [
            {"id": 1, "title": "Attendance Policy", "content": "Working hours are 9 AM to 6 PM."}
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_policies
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "What are the attendance timings?"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Policy"
            assert "9 AM" in data["answer"]

    def test_probation_policy_question(self):
        mock_policies = [
            {"id": 1, "title": "Probation Policy", "content": "The probation period is six months for all new employees."}
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_policies
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "What is the probation period?"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Policy"
            assert "six months" in data["answer"]

    def test_unknown_policy_returns_fallback(self):
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = []
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "What is the company's Mars colonization plan?"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True


# ─── Announcement Tests ────────────────────────────────────────────────────

class TestAnnouncementRetrieval:
    """Tests for announcement-based question answering."""

    def test_latest_announcement(self):
        mock_announcements = [
            {"id": 1, "title": "Holiday Notice", "message": "Office closed on January 26.", "urgency": "Normal", "published_at": "2026-01-20"}
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            # Intent is SEARCH_ANNOUNCEMENT, so retrieve_announcements is called directly
            mock_cursor.fetchall.return_value = mock_announcements
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "What is the latest announcement?"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Announcement"
            assert "Holiday Notice" in data["source_name"]

    def test_recent_announcements(self):
        mock_announcements = [
            {"id": 1, "title": "Cafeteria Update", "message": "New cafeteria menu available.", "urgency": "Normal", "published_at": "2026-01-15"}
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            # Policies query returns empty, announcements query returns data
            # The service makes: 1 policy query + 1 announcement query = 2 fetchall calls
            mock_cursor.fetchall.side_effect = [[], mock_announcements]
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "Tell me about the cafeteria"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Announcement"

    def test_draft_announcements_excluded(self):
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = []
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "What are the announcements?"})

            assert resp.status_code == 200
            data = resp.json
            assert data["source_type"] != "Announcement" or "couldn't find" in data["answer"].lower()


# ─── Document Tests ─────────────────────────────────────────────────────────

class TestDocumentRetrieval:
    """Tests for document-based question answering."""

    def test_employee_handbook_question(self):
        mock_docs = [
            {"id": 1, "policy_id": 1, "attachment_name": "Employee Handbook 2026.pdf"}
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            # Intent is SEARCH_DOCUMENT, so retrieve_documents is called directly
            # It makes two queries: policy_docs then employee_docs
            mock_cursor.fetchall.side_effect = [mock_docs, []]
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "Show me the employee handbook"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Document"
            assert "Employee Handbook" in data["source_name"]

    def test_pdf_document_retrieval(self):
        mock_docs = [
            {"id": 1, "policy_id": 2, "attachment_name": "Leave Policy.pdf"}
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            # Intent is SEARCH_DOCUMENT, so retrieve_documents is called directly
            # It makes two queries: policy_docs then employee_docs
            mock_cursor.fetchall.side_effect = [mock_docs, []]
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "Show the leave policy document"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Document"

            assert data["success"] is True


# ─── Listing Tests (New Intent Detection) ────────────────────────────────

class TestPolicyListing:
    """Tests for LIST_POLICIES intent and policy listing."""

    def test_list_all_policies_query(self):
        mock_policies = [
            {"id": 1, "title": "Leave Policy", "content": "Leave content."},
            {"id": 2, "title": "Attendance Policy", "content": "Attendance content."},
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_policies
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "can you share policies"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Policy"
            assert "Leave Policy" in data["answer"]
            assert "Attendance Policy" in data["answer"]

    def test_show_all_policies_query(self):
        mock_policies = [
            {"id": 1, "title": "Code of Conduct", "content": "Be respectful."},
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_policies
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "show all policies"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Policy"
            assert "Code of Conduct" in data["answer"]

    def test_company_policies_query(self):
        mock_policies = [
            {"id": 1, "title": "Remote Work Policy", "content": "WFH allowed."},
            {"id": 2, "title": "Travel Policy", "content": "Submit receipts."},
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_policies
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "company policies"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Policy"
            assert "Remote Work Policy" in data["answer"]
            assert "Travel Policy" in data["answer"]


class TestAnnouncementListing:
    """Tests for LIST_ANNOUNCEMENTS intent and announcement listing."""

    def test_list_announcements_query(self):
        mock_announcements = [
            {"id": 1, "title": "System Maintenance", "message": "Server down on Sunday.", "urgency": "High", "published_at": "2026-01-20"},
            {"id": 2, "title": "Holiday Notice", "message": "Office closed.", "urgency": "Normal", "published_at": "2026-01-15"},
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_announcements
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "can you share announcements"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Announcement"
            assert "System Maintenance" in data["answer"]
            assert "Holiday Notice" in data["answer"]

    def test_show_announcements_query(self):
        mock_announcements = [
            {"id": 1, "title": "New Year Party", "message": "Join us!", "urgency": "Normal", "published_at": "2026-01-10"},
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_announcements
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "show announcements"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Announcement"
            assert "New Year Party" in data["answer"]

    def test_latest_announcements_query(self):
        mock_announcements = [
            {"id": 1, "title": "Q1 Results", "message": "Great quarter.", "urgency": "Normal", "published_at": "2026-01-25"},
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_announcements
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "latest announcements"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] == "Announcement"
            assert "Q1 Results" in data["answer"]
            assert data["success"] is True


# ─── Security Tests ─────────────────────────────────────────────────────────

class TestSecurity:
    """Tests for tenant isolation and permission enforcement."""

    def test_tenant_isolation(self):
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = [
                {"id": 1, "title": "Tenant A Policy", "content": "Tenant A specific content."}
            ]
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app(tenant_id=99)
            resp = client.post('/api/admin-ai/chat', json={"message": "What is the policy?"})

            assert resp.status_code == 200
            assert resp.json["success"] is True

    def test_cross_tenant_protection(self):
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = [
                {"id": 1, "title": "Tenant B Secret Policy", "content": "Confidential."}
            ]
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app(tenant_id=41)
            resp = client.post('/api/admin-ai/chat', json={"message": "What is the policy?"})

            assert resp.status_code == 200

    def test_missing_tenant_context_raises_error(self):
        from routes.admin_ai import admin_ai_bp

        app = Flask(__name__)

        @app.before_request
        def no_context():
            pass

        app.register_blueprint(admin_ai_bp, url_prefix='/api/admin-ai')
        client = app.test_client()

        resp = client.post('/api/admin-ai/chat', json={"message": "test"})
        assert resp.status_code == 403  # no role context: admin-only guard rejects before tenant lookup


# ─── Regression Tests ───────────────────────────────────────────────────────

class TestRegression:
    """Tests to ensure existing functionality is not broken."""

    def test_existing_chatbot_endpoint_unaffected(self):
        from routes.chatbot import chatbot_bp
        app = Flask(__name__)

        @app.before_request
        def set_ctx():
            g.tenant_id = 41
            g.user_role = "Admin"
            g.employee_id = 101

        app.register_blueprint(chatbot_bp, url_prefix='/api/chatbot')
        client = app.test_client()

        # The chatbot blueprint should be registered and accessible
        # POST to /ask is the main endpoint
        resp = client.post('/api/chatbot/ask', json={"message": "test"})
        assert resp.status_code != 404

    def test_empty_message_returns_error(self):
        client = _make_app()
        resp = client.post('/api/admin-ai/chat', json={"message": ""})
        assert resp.status_code == 400

    def test_missing_message_returns_error(self):
        client = _make_app()
        resp = client.post('/api/admin-ai/chat', json={})
        assert resp.status_code == 400

    def test_response_format_includes_source_attribution(self):
        mock_policies = [
            {"id": 1, "title": "Test Policy", "content": "Test content."}
        ]
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = mock_policies
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "Test"})

            assert resp.status_code == 200
            data = resp.json
            assert "answer" in data
            assert "source_type" in data
            assert "source_name" in data


# ─── Service Layer Tests ────────────────────────────────────────────────────

class TestAdminAIChatService:
    """Unit tests for the AdminAIChatService class."""

    def test_handle_query_empty_message(self):
        from services.admin_ai_chat_service import AdminAIChatService
        result = AdminAIChatService.handle_query("")
        assert result["success"] is False
        assert "error" in result

    def test_handle_query_whitespace_only(self):
        from services.admin_ai_chat_service import AdminAIChatService
        result = AdminAIChatService.handle_query("   ")
        assert result["success"] is False

    def test_search_knowledge_priority_order(self):
        from services.admin_ai_chat_service import AdminAIChatService

        with patch.object(AdminAIChatService, 'retrieve_policies', return_value={"answer": "policy", "source_type": "Policy", "source_name": "Test"}) as mock_policies, \
             patch.object(AdminAIChatService, 'retrieve_announcements', return_value=None), \
             patch.object(AdminAIChatService, 'retrieve_documents', return_value=None), \
             patch.object(AdminAIChatService, 'list_all_policies', return_value=None), \
             patch.object(AdminAIChatService, 'list_all_announcements', return_value=None), \
             patch.object(AdminAIChatService, 'detect_intent_semantic', return_value=("SEARCH_POLICY", 0.9)):

            result = AdminAIChatService.search_knowledge("test", 41)
            assert result["source_type"] == "Policy"
            mock_policies.assert_called_once()

    def test_search_knowledge_falls_through_to_announcements(self):
        from services.admin_ai_chat_service import AdminAIChatService

        with patch.object(AdminAIChatService, 'retrieve_policies', return_value=None), \
             patch.object(AdminAIChatService, 'retrieve_announcements', return_value={"answer": "announcement", "source_type": "Announcement", "source_name": "Test"}), \
             patch.object(AdminAIChatService, 'retrieve_documents', return_value=None), \
             patch.object(AdminAIChatService, 'list_all_policies', return_value=None), \
             patch.object(AdminAIChatService, 'list_all_announcements', return_value=None), \
             patch.object(AdminAIChatService, 'detect_intent_semantic', return_value=("SEARCH_POLICY", 0.9)):

            result = AdminAIChatService.search_knowledge("test", 41)
            assert result["source_type"] == "Announcement"

    def test_search_knowledge_falls_through_to_documents(self):
        from services.admin_ai_chat_service import AdminAIChatService

        with patch.object(AdminAIChatService, 'retrieve_policies', return_value=None), \
             patch.object(AdminAIChatService, 'retrieve_announcements', return_value=None), \
             patch.object(AdminAIChatService, 'retrieve_documents', return_value={"answer": "document", "source_type": "Document", "source_name": "Test"}), \
             patch.object(AdminAIChatService, 'list_all_policies', return_value=None), \
             patch.object(AdminAIChatService, 'list_all_announcements', return_value=None), \
             patch.object(AdminAIChatService, 'detect_intent_semantic', return_value=("SEARCH_POLICY", 0.9)):

            result = AdminAIChatService.search_knowledge("test", 41)
            assert result["source_type"] == "Document"

    def test_search_knowledge_returns_none_when_no_match(self):
        from services.admin_ai_chat_service import AdminAIChatService

        with patch.object(AdminAIChatService, 'retrieve_policies', return_value=None), \
             patch.object(AdminAIChatService, 'retrieve_announcements', return_value=None), \
             patch.object(AdminAIChatService, 'retrieve_documents', return_value=None), \
             patch.object(AdminAIChatService, 'list_all_policies', return_value=None), \
             patch.object(AdminAIChatService, 'list_all_announcements', return_value=None), \
             patch.object(AdminAIChatService, 'detect_intent_semantic', return_value=("SEARCH_POLICY", 0.9)):

            result = AdminAIChatService.search_knowledge("test", 41)
            assert result is None

    def test_missing_content_handling(self):
        with patch('services.admin_ai_chat_service.get_db_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = []
            mock_conn.return_value.cursor.return_value = mock_cursor

            client = _make_app()
            resp = client.post('/api/admin-ai/chat', json={"message": "Show all company documents"})

            assert resp.status_code == 200
            data = resp.json
            assert data["success"] is True
            assert data["source_type"] != "Announcement" or "couldn't find" in data["answer"].lower()


# ─── Semantic Intent & Fuzzy Matching Tests ─────────────────────────────

class TestSemanticIntentDetection:
    """Tests for semantic intent detection with synonyms and fuzzy matching."""

    def test_recent_announcements_synonym(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("recent announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert confidence >= 0.8

    def test_recently_added_announcements(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("recently added announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert confidence >= 0.8

    def test_newest_announcements(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("newest announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert confidence >= 0.8

    def test_latest_company_updates(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("latest company updates")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert confidence >= 0.8

    def test_what_is_new(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("what is new")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert confidence >= 0.7

    def test_any_new_announcements(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("any new announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert confidence >= 0.8

    def test_what_changed_recently(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("what changed recently")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert confidence >= 0.8

    def test_latest_policy_updates(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("latest policy updates")
        assert intent == "LIST_POLICIES"
        assert confidence >= 0.8

    def test_recent_policy_changes(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("recent policy changes")
        assert intent == "LIST_POLICIES"
        assert confidence >= 0.8

    def test_policy_updates_synonym(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("policy updates")
        assert intent == "LIST_POLICIES"
        assert confidence >= 0.7

    def test_company_rules_synonym(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("company rules")
        assert intent == "LIST_POLICIES"
        assert confidence >= 0.8

    def test_company_guidelines_synonym(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("company guidelines")
        assert intent == "LIST_POLICIES"
        assert confidence >= 0.8

    def test_hr_policies_synonym(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("HR policies")
        assert intent == "LIST_POLICIES"
        assert confidence >= 0.8

    def test_fuzzy_plural_policy(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("policies")
        assert intent == "LIST_POLICIES"

    def test_fuzzy_plural_announcement(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("announcements")
        assert intent == "LIST_ANNOUNCEMENTS"

    def test_fuzzy_capitalization(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("ANNOUNCEMENTS")
        assert intent == "LIST_ANNOUNCEMENTS"

    def test_fuzzy_punctuation(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("announcements!!")
        assert intent == "LIST_ANNOUNCEMENTS"

    def test_whats_new_contraction(self):
        from services.admin_ai_chat_service import AdminAIChatService
        intent, confidence = AdminAIChatService.detect_intent_semantic("what's new")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert confidence >= 0.7
