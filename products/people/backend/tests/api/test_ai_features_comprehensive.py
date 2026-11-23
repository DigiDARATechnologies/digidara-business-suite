import io
import json
from unittest.mock import MagicMock, patch
import pytest
from flask import Flask, g

from routes.ai_features import ai_features_bp
from authorization import ROLE_PERMISSIONS


def create_test_client(role="COMPANY_ADMIN", permissions=None, employee_id=1, tenant_id=1):
    """Factory creating an isolated Flask test client with injected security context."""
    app = Flask(__name__)
    app.config["TESTING"] = True

    @app.before_request
    def set_auth():
        g.tenant_id = tenant_id
        g.user_id = 99
        g.user_role = role
        g.employee_id = employee_id
        if permissions is not None:
            g.permissions = set(permissions)
        else:
            g.permissions = set(ROLE_PERMISSIONS.get(role, set()))

    app.register_blueprint(ai_features_bp, url_prefix="/api/ai")
    return app.test_client()


# ==============================================================================
# FEATURE 1: MORNING EXECUTIVE BRIEFING TESTS
# ==============================================================================

class TestMorningExecutiveBriefing:
    @patch("routes.ai_features.generate_executive_briefing")
    def test_get_today_briefing_success(self, mock_gen):
        mock_gen.return_value = {
            "briefing_date": "2026-11-19",
            "headline": "Morning Executive Briefing — 19 Nov 2026",
            "ai_narrative": "Workforce operations are normal today with 92% attendance.",
            "attendance_summary": {"total_employees": 25, "present": 23, "absent": 2, "late": 1, "wfh": 3, "attendance_rate_pct": 92.0},
            "leave_summary": {"pending_approvals": 2, "active_on_leave_today": 1},
            "payroll_summary": {"pending_count": 0, "is_cutoff_window": False},
            "workforce_summary": {"headcount": 25, "pending_resignations": 0},
            "recommendations": ["Review 2 pending leave requests before 2 PM."]
        }
        client = create_test_client(role="COMPANY_ADMIN")
        res = client.get("/api/ai/briefing/today")
        assert res.status_code == 200
        data = res.get_json()
        assert data["success"] is True
        assert data["data"]["attendance_summary"]["attendance_rate_pct"] == 92.0
        assert "92% attendance" in data["data"]["ai_narrative"]

    def test_get_today_briefing_forbidden_for_employee(self):
        client = create_test_client(role="EMPLOYEE")
        res = client.get("/api/ai/briefing/today")
        assert res.status_code == 403
        data = res.get_json()
        assert data["success"] is False

    @patch("routes.ai_features.generate_executive_briefing")
    def test_regenerate_briefing_on_demand(self, mock_gen):
        mock_gen.return_value = {
            "briefing_date": "2026-11-19",
            "headline": "Fresh Briefing",
            "ai_narrative": "Refreshed live data.",
            "attendance_summary": {"total_employees": 25, "present": 24, "absent": 1, "late": 0, "wfh": 2, "attendance_rate_pct": 96.0},
            "recommendations": []
        }
        client = create_test_client(role="COMPANY_ADMIN")
        res = client.post("/api/ai/briefing/generate")
        assert res.status_code == 200
        mock_gen.assert_called_once_with(1, force_refresh=True)

    @patch("routes.ai_features.get_briefing_history")
    def test_get_briefing_history(self, mock_hist):
        mock_hist.return_value = [{"briefing_date": "2026-11-18", "headline": "Yesterday Briefing"}]
        client = create_test_client(role="COMPANY_ADMIN")
        res = client.get("/api/ai/briefing/history?limit=5")
        assert res.status_code == 200
        data = res.get_json()
        assert len(data["data"]) == 1


# ==============================================================================
# FEATURE 2: AI RESUME PARSER AND SKILL MATCHING TESTS
# ==============================================================================

class TestResumeParserAndSkillMatch:
    @patch("routes.ai_features.parse_and_match_resume")
    def test_parse_and_match_success(self, mock_parse):
        mock_parse.return_value = {
            "candidate_name": "Aarav Sharma",
            "email": "aarav@example.com",
            "phone": "+91 9876543210",
            "match_score": 85,
            "matched_skills": ["Python", "Flask", "SQL"],
            "missing_skills": ["Kubernetes"],
            "recommendation": "STRONG_MATCH",
            "justification": "Candidate has 5+ years of relevant backend experience."
        }
        client = create_test_client(role="COMPANY_ADMIN")
        data = {
            "job_title": "Senior Backend Developer",
            "job_description": "Must have strong experience in Python, Flask, and SQL databases.",
            "resume": (io.BytesIO(b"%PDF-1.4 sample resume content"), "resume.pdf")
        }
        res = client.post("/api/ai/recruitment/parse-and-match", data=data, content_type="multipart/form-data")
        assert res.status_code in (200, 201)
        body = res.get_json()
        assert body["success"] is True
        assert body["data"]["match_score"] == 85
        assert body["data"]["recommendation"] == "STRONG_MATCH"

    def test_parse_and_match_missing_fields(self):
        client = create_test_client(role="COMPANY_ADMIN")
        # Missing resume
        res = client.post("/api/ai/recruitment/parse-and-match", data={"job_title": "Dev"}, content_type="multipart/form-data")
        assert res.status_code == 400

    def test_parse_and_match_invalid_extension(self):
        client = create_test_client(role="COMPANY_ADMIN")
        data = {
            "job_title": "Senior Backend Developer",
            "job_description": "Python, Flask",
            "resume": (io.BytesIO(b"malicious script"), "script.exe")
        }
        res = client.post("/api/ai/recruitment/parse-and-match", data=data, content_type="multipart/form-data")
        assert res.status_code == 400
        assert "Allowed formats" in res.get_json()["message"]


# ==============================================================================
# FEATURE 3: AI SALARY & PAYSLIP EXPLAINER TESTS
# ==============================================================================

class TestPayslipExplainer:
    @patch("routes.ai_features.explain_employee_payslip")
    def test_explain_payslip_own_record_success(self, mock_explain):
        mock_explain.return_value = {
            "success": True,
            "employee_id": 1,
            "month": "2026-10",
            "gross_salary": 85000.0,
            "net_salary": 72000.0,
            "total_deductions": 13000.0,
            "deductions_breakdown": {"pf": 4000.0, "tds": 8000.0, "other": 1000.0},
            "ai_explanation": "Your take-home salary for October 2026 is ₹72,000 after ₹13,000 in deductions."
        }
        # Employee #1 requests their own payslip
        client = create_test_client(role="EMPLOYEE", employee_id=1)
        res = client.post("/api/ai/payroll/explain", json={"month": "2026-10", "employee_id": 1})
        assert res.status_code == 200
        body = res.get_json()
        assert body["success"] is True
        assert body["data"]["net_salary"] == 72000.0

    def test_explain_payslip_cross_employee_forbidden(self):
        # Employee #1 tries to inspect Employee #2's payslip
        client = create_test_client(role="EMPLOYEE", employee_id=1)
        res = client.post("/api/ai/payroll/explain", json={"month": "2026-10", "employee_id": 2})
        assert res.status_code == 403
        body = res.get_json()
        assert body["success"] is False
        assert "Access denied" in body["message"]

    def test_explain_payslip_missing_month(self):
        client = create_test_client(role="COMPANY_ADMIN")
        res = client.post("/api/ai/payroll/explain", json={"employee_id": 1})
        assert res.status_code == 400


# ==============================================================================
# FEATURE 4: AI POLICY SIMPLIFIER & MULTILINGUAL SUPPORT TESTS
# ==============================================================================

class TestPolicySimplifier:
    @patch("routes.ai_features.simplify_company_policy")
    def test_simplify_policy_english(self, mock_simplify):
        mock_simplify.return_value = {
            "success": True,
            "policy_title": "Remote Work Policy",
            "language": "en",
            "plain_language_summary": "Employees can work remotely up to 2 days per week with manager approval.",
            "key_takeaways": ["2 days remote per week", "Manager approval required", "Core hours 10 AM - 5 PM"],
            "employee_action_items": ["Submit WFH request in portal 24 hours prior."],
            "frequently_asked_questions": [{"question": "Can I work remotely on Mondays?", "answer": "Yes, if agreed with team."}]
        }
        client = create_test_client(role="EMPLOYEE")
        res = client.post("/api/ai/policies/simplify", json={
            "policy_title": "Remote Work Policy",
            "policy_content": "Eligible employees may work remotely for a maximum of 2 days each calendar week.",
            "language": "en"
        })
        assert res.status_code == 200
        body = res.get_json()
        assert body["success"] is True
        assert body["data"]["language"] == "en"
        assert len(body["data"]["key_takeaways"]) == 3

    @patch("routes.ai_features.simplify_company_policy")
    def test_simplify_policy_hindi_multilingual(self, mock_simplify):
        mock_simplify.return_value = {
            "success": True,
            "policy_title": "Leave Policy",
            "language": "hi",
            "plain_language_summary": "कर्मचारी प्रति वर्ष 18 सवेतन अवकाश के हकदार हैं।",
            "key_takeaways": ["18 सवेतन अवकाश", "2 दिन पहले आवेदन करें"],
            "employee_action_items": ["पोर्टल पर छुट्टी के लिए आवेदन करें"],
            "frequently_asked_questions": []
        }
        client = create_test_client(role="EMPLOYEE")
        res = client.post("/api/ai/policies/simplify", json={
            "policy_title": "Leave Policy",
            "policy_content": "All employees are entitled to 18 paid leaves per calendar year.",
            "language": "hi"
        })
        assert res.status_code == 200
        body = res.get_json()
        assert body["data"]["language"] == "hi"

    def test_simplify_policy_missing_text(self):
        client = create_test_client(role="EMPLOYEE")
        res = client.post("/api/ai/policies/simplify", json={"language": "en"})
        assert res.status_code == 400


# ==============================================================================
# FEATURE 5: AI PERFORMANCE REVIEW & APPRAISAL DRAFT GENERATOR TESTS
# ==============================================================================

class TestPerformanceReviewDraft:
    @patch("routes.ai_features.generate_performance_appraisal_draft")
    def test_generate_performance_draft_success(self, mock_perf):
        mock_perf.return_value = {
            "success": True,
            "employee_id": 5,
            "period": "Q3 2026",
            "draft_review": {
                "achievements": "Completed all Q3 deliverables ahead of schedule with 98% attendance.",
                "strengths": ["Consistent punctuality", "High project delivery rate"],
                "areas_for_improvement": ["Cross-functional communication"],
                "recommended_rating": 4.5,
                "human_review_required": True,
                "review_disclaimer": "This is an AI-generated synthesis intended to assist the reviewer. Final evaluation rests with human management."
            }
        }
        client = create_test_client(role="COMPANY_ADMIN")
        res = client.post("/api/ai/performance/generate-draft", json={"employee_id": 5, "period_days": 90})
        assert res.status_code == 200
        body = res.get_json()
        assert body["success"] is True
        assert body["data"]["draft_review"]["human_review_required"] is True
        assert body["data"]["draft_review"]["recommended_rating"] == 4.5

    def test_generate_performance_draft_forbidden_for_regular_employee(self):
        client = create_test_client(role="EMPLOYEE")
        res = client.post("/api/ai/performance/generate-draft", json={"employee_id": 5})
        assert res.status_code == 403


# ==============================================================================
# FEATURE 6: PREDICTIVE FLIGHT RISK / RETENTION ANALYSIS TESTS
# ==============================================================================

class TestFlightRiskRetention:
    @patch("routes.ai_features.evaluate_employee_flight_risk")
    def test_evaluate_flight_risk_success(self, mock_risk):
        mock_risk.return_value = {
            "success": True,
            "employee_id": 7,
            "employee_name": "Priya Patel",
            "department": "Engineering",
            "flight_risk_level": "LOW",
            "risk_score": 15,
            "risk_factors": ["Normal tenure", "High attendance rate"],
            "positive_indicators": ["Recent positive appraisal", "Zero unresolved grievances"],
            "recommended_interventions": ["Schedule routine quarterly career catchup."]
        }
        client = create_test_client(role="COMPANY_ADMIN")
        res = client.get("/api/ai/attrition/employee/7")
        assert res.status_code == 200
        body = res.get_json()
        assert body["success"] is True
        assert body["data"]["flight_risk_level"] == "LOW"

    @patch("routes.ai_features.get_department_retention_overview")
    def test_department_retention_overview(self, mock_overview):
        mock_overview.return_value = {
            "Engineering": {"total": 12, "high_risk": 1, "medium_risk": 2, "low_risk": 9},
            "Marketing": {"total": 5, "high_risk": 0, "medium_risk": 1, "low_risk": 4}
        }
        client = create_test_client(role="COMPANY_ADMIN")
        res = client.get("/api/ai/attrition/insights")
        assert res.status_code == 200
        body = res.get_json()
        assert body["success"] is True
        assert "Engineering" in body["data"]

    def test_evaluate_flight_risk_forbidden_for_regular_employee(self):
        client = create_test_client(role="EMPLOYEE")
        res = client.get("/api/ai/attrition/employee/7")
        assert res.status_code == 403


# ==============================================================================
# FEATURE 7: ATTENDANCE ANOMALY EXPLAINER TESTS
# ==============================================================================

class TestAttendanceAnomalyExplainer:
    @patch("routes.ai_features.explain_attendance_anomalies")
    def test_explain_attendance_anomalies_success(self, mock_anomaly):
        mock_anomaly.return_value = {
            "month": "2026-11",
            "total_anomalies_detected": 3,
            "ai_narrative_explanation": "Three attendance anomalies detected in November: 2 consecutive late check-ins and 1 missing checkout.",
            "primary_patterns": ["Late check-in trend on Mondays"],
            "actionable_recommendations": ["Check transportation or shift schedule for Monday morning team."]
        }
        client = create_test_client(role="COMPANY_ADMIN")
        res = client.get("/api/ai/attendance/anomaly-explanation")
        assert res.status_code == 200
        body = res.get_json()
        assert body["success"] is True
        assert body["data"]["total_anomalies_detected"] == 3
        assert len(body["data"]["actionable_recommendations"]) == 1

    def test_explain_attendance_anomalies_forbidden_for_employee(self):
        client = create_test_client(role="EMPLOYEE")
        res = client.get("/api/ai/attendance/anomaly-explanation")
        assert res.status_code == 403
