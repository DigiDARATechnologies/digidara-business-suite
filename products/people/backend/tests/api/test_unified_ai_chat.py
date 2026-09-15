"""Tests for the Unified AI Gateway endpoint (POST /api/ai/chat).

Covers:
- Policy retrieval
- Announcement retrieval
- Leave questions
- Attendance questions
- Payroll questions
- Document questions
- Multi-source retrieval
- Source attribution
- Confidence scoring
- Intent detection (semantic + fuzzy matching)
"""
import pytest
from unittest.mock import patch, MagicMock

from flask import Flask, g

from services.ai import UnifiedAIService
from services.ai.providers import BaseProvider


# ─── Helpers ────────────────────────────────────────────────────────────────

def _make_app():
    from routes.ai import ai_bp
    app = Flask(__name__)

    @app.before_request
    def set_context():
        g.tenant_id = 41
        g.user_role = "Admin"
        g.employee_id = 101

    app.register_blueprint(ai_bp, url_prefix="/api/ai")
    return app


def _make_policy_mock(policies):
    provider = MagicMock(spec=BaseProvider)
    provider.source_name = "Policies"
    provider.source_type = "policy"
    provider.retrieve.return_value = {
        "chunks": [{
            "text": f"{p['title']}\n\n{p['content']}",
            "metadata": {"id": p["id"], "title": p["title"]},
            "score": 0.9,
            "source": "Policies",
            "source_type": "policy",
        } for p in policies],
        "source": "Policies",
        "source_type": "policy",
    }
    return provider


def _make_announcement_mock(announcements):
    provider = MagicMock(spec=BaseProvider)
    provider.source_name = "Announcements"
    provider.source_type = "announcement"
    provider.retrieve.return_value = {
        "chunks": [{
            "text": f"{a['title']}\n\n{a['message']}",
            "metadata": {"id": a["id"], "title": a["title"]},
            "score": 0.85,
            "source": "Announcements",
            "source_type": "announcement",
        } for a in announcements],
        "source": "Announcements",
        "source_type": "announcement",
    }
    return provider


def _make_leave_mock(leave_data):
    provider = MagicMock(spec=BaseProvider)
    provider.source_name = "Leave"
    provider.source_type = "leave"
    provider.retrieve.return_value = {
        "chunks": [{
            "text": f"Leave Type: {ld['leave_type']}\nDefault Days: {ld['default_days']}\nDescription: {ld['description']}",
            "metadata": {"id": ld.get("id"), "leave_type": ld["leave_type"]},
            "score": 0.8,
            "source": "Leave",
            "source_type": "leave",
        } for ld in leave_data],
        "source": "Leave",
        "source_type": "leave",
    }
    return provider


def _make_attendance_mock(att_data):
    provider = MagicMock(spec=BaseProvider)
    provider.source_name = "Attendance"
    provider.source_type = "attendance"
    provider.retrieve.return_value = {
        "chunks": [{
            "text": f"{d['title']}\n\n{d['content']}",
            "metadata": {"id": d.get("id"), "title": d["title"]},
            "score": 0.75,
            "source": "Attendance",
            "source_type": "attendance",
        } for d in att_data],
        "source": "Attendance",
        "source_type": "attendance",
    }
    return provider


def _make_payroll_mock(pay_data):
    provider = MagicMock(spec=BaseProvider)
    provider.source_name = "Payroll"
    provider.source_type = "payroll"
    provider.retrieve.return_value = {
        "chunks": [{
            "text": f"{d['title']}\n\n{d['content']}",
            "metadata": {"id": d.get("id"), "title": d["title"]},
            "score": 0.78,
            "source": "Payroll",
            "source_type": "payroll",
        } for d in pay_data],
        "source": "Payroll",
        "source_type": "payroll",
    }
    return provider


def _make_document_mock(doc_data):
    provider = MagicMock(spec=BaseProvider)
    provider.source_name = "Documents"
    provider.source_type = "document"
    provider.retrieve.return_value = {
        "chunks": [{
            "text": f"{d['name']}\n\n{d['snippet']}",
            "metadata": {"id": d.get("id"), "name": d["name"]},
            "score": 0.7,
            "source": "Documents",
            "source_type": "document",
        } for d in doc_data],
        "source": "Documents",
        "source_type": "document",
    }
    return provider


def _inject_providers(svc, intent, providers_dict):
    def fake_get_relevant(intent_arg):
        return providers_dict.get(intent_arg, [])
    return patch.object(svc, "_get_relevant_providers", side_effect=fake_get_relevant)


# ─── Intent Detection Tests ────────────────────────────────────────────────

class TestIntentDetection:
    def test_list_policies_basic(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("can you share policies")
        assert intent == "LIST_POLICIES"
        assert conf >= 0.7

    def test_list_policies_show_all(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("show all policies")
        assert intent == "LIST_POLICIES"
        assert conf >= 0.8

    def test_list_policies_company(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("company policies")
        assert intent == "LIST_POLICIES"
        assert conf >= 0.7

    def test_list_announcements_basic(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("can you share announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.7

    def test_list_announcements_show(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("show announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.8

    def test_list_announcements_latest(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("latest announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.8

    def test_recent_announcements_synonym(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("recent announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.8

    def test_newest_announcements_synonym(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("newest announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.8

    def test_recently_added_announcements(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("recently added announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.8

    def test_latest_company_updates(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("latest company updates")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.8

    def test_what_is_new(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("what is new")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.7

    def test_whats_new_contraction(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("what's new")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.7

    def test_any_new_announcements(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("any new announcements")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.8

    def test_what_changed_recently(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("what changed recently")
        assert intent == "LIST_ANNOUNCEMENTS"
        assert conf >= 0.8

    def test_latest_policy_updates(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("latest policy updates")
        assert intent == "LIST_POLICIES"
        assert conf >= 0.8

    def test_recent_policy_changes(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("recent policy changes")
        assert intent == "LIST_POLICIES"
        assert conf >= 0.8

    def test_company_rules_synonym(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("company rules")
        assert intent == "LIST_POLICIES"
        assert conf >= 0.8

    def test_company_guidelines_synonym(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("company guidelines")
        assert intent == "LIST_POLICIES"
        assert conf >= 0.8

    def test_hr_policies_synonym(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("HR policies")
        assert intent == "LIST_POLICIES"
        assert conf >= 0.8

    def test_fuzzy_capitalization(self):
        svc = UnifiedAIService()
        intent, _ = svc.detect_intent_semantic("ANNOUNCEMENTS")
        assert intent == "LIST_ANNOUNCEMENTS"

    def test_fuzzy_punctuation(self):
        svc = UnifiedAIService()
        intent, _ = svc.detect_intent_semantic("announcements!!")
        assert intent == "LIST_ANNOUNCEMENTS"

    def test_search_leave_intent(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("what is my leave balance")
        assert intent == "SEARCH_LEAVE"
        assert conf >= 0.7

    def test_search_attendance_intent(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("what are the attendance timings")
        assert intent == "SEARCH_ATTENDANCE"
        assert conf >= 0.7

    def test_search_payroll_intent(self):
        svc = UnifiedAIService()
        intent, conf = svc.detect_intent_semantic("my salary details")
        assert intent == "SEARCH_PAYROLL"
        assert conf >= 0.7

    


# ─── Policy Retrieval Tests ────────────────────────────────────────────────

class TestPolicyRetrieval:
    def test_leave_policy_question(self):
        svc = UnifiedAIService()
        policies = [{"id": 1, "title": "Leave Policy",
                     "content": "Employees must apply for leave at least 2 days in advance."}]
        providers = {"SEARCH_LEAVE": [_make_policy_mock(policies)]}
        with _inject_providers(svc, "SEARCH_LEAVE", providers):
            result = svc.handle_query("What is the leave policy?", 1)
        assert result["success"] is True
        assert "Leave Policy" in result["answer"]
        assert "2 days in advance" in result["answer"]
        assert result["confidence"] > 0
        assert any(s["name"] == "Policies" for s in result["sources"])

    def test_attendance_policy_question(self):
        svc = UnifiedAIService()
        policies = [{"id": 2, "title": "Attendance Policy",
                     "content": "Working hours are 9 AM to 6 PM."}]
        providers = {"SEARCH_ATTENDANCE": [_make_policy_mock(policies)]}
        with _inject_providers(svc, "SEARCH_ATTENDANCE", providers):
            result = svc.handle_query("What are the attendance timings?", 1)
        assert result["success"] is True
        assert "Attendance Policy" in result["answer"]
        assert "9 AM" in result["answer"]
        assert any(s["name"] == "Policies" for s in result["sources"])

    def test_probation_policy_question(self):
        svc = UnifiedAIService()
        policies = [{"id": 3, "title": "Probation Policy",
                     "content": "The probation period is six months for all new employees."}]
        providers = {"SEARCH_POLICY": [_make_policy_mock(policies)]}
        with _inject_providers(svc, "SEARCH_POLICY", providers):
            result = svc.handle_query("What is the probation period?", 1)
        assert result["success"] is True
        assert "Probation Policy" in result["answer"]
        assert "six months" in result["answer"]
        assert any(s["name"] == "Policies" for s in result["sources"])

    def test_list_policies_returns_all(self):
        svc = UnifiedAIService()
        policies = [
            {"id": 1, "title": "Leave Policy", "content": "Leave policy details."},
            {"id": 2, "title": "Attendance Policy", "content": "Attendance policy details."},
        ]
        providers = {"LIST_POLICIES": [_make_policy_mock(policies)]}
        with _inject_providers(svc, "LIST_POLICIES", providers):
            result = svc.handle_query("can you share policies", 1)
        assert result["success"] is True
        assert result["intent"] == "LIST_POLICIES"
        assert "Leave Policy" in result["answer"]
        assert "Attendance Policy" in result["answer"]