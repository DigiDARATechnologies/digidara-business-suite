import os
from flask import Blueprint, jsonify, request, g
from werkzeug.utils import secure_filename

from authorization import require_permission, has_permission, can_access_employee
from rate_limits import limiter as _limiter
from services.ai_briefing_service import generate_executive_briefing, get_briefing_history
from services.ai_recruitment_service import parse_and_match_resume, list_candidate_evaluations
from services.ai_payroll_service import explain_employee_payslip
from services.ai_policy_service import simplify_company_policy
from services.ai_performance_service import generate_performance_appraisal_draft
from services.ai_attrition_service import evaluate_employee_flight_risk, get_department_retention_overview
from services.ai_anomaly_service import explain_attendance_anomalies

ai_features_bp = Blueprint("ai_features", __name__)


# ─── Feature 1: Morning Executive Briefing ───────────────────────────────────

@ai_features_bp.route("/briefing/today", methods=["GET"])
@require_permission("reports.read")
def get_today_briefing():
    """Retrieve today's AI-generated executive morning briefing."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    briefing = generate_executive_briefing(g.tenant_id, force_refresh=False)
    return jsonify({"success": True, "data": briefing}), 200


@ai_features_bp.route("/briefing/history", methods=["GET"])
@require_permission("reports.read")
def get_historical_briefings():
    """Retrieve past executive briefings for trend comparison."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    limit = min(30, max(1, int(request.args.get("limit", 7))))
    history = get_briefing_history(g.tenant_id, limit=limit)
    return jsonify({"success": True, "data": history}), 200


@ai_features_bp.route("/briefing/generate", methods=["POST"])
@require_permission("reports.read")
@_limiter.limit("5 per minute")
def regenerate_briefing():
    """Manually regenerate today's executive briefing with the latest operational metrics."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    briefing = generate_executive_briefing(g.tenant_id, force_refresh=True)
    return jsonify({"success": True, "data": briefing, "message": "Executive briefing generated successfully"}), 200


# ─── Feature 2: AI Resume Parser & Skill-Match Scoring ────────────────────────

ALLOWED_RESUME_EXTENSIONS = {"pdf", "docx", "doc"}


@ai_features_bp.route("/recruitment/parse-and-match", methods=["POST"])
@require_permission("employee.create")
@_limiter.limit("10 per minute")
def upload_and_match_resume():
    """Uploads candidate resume (PDF/DOCX), parses candidate skills, and compares against Job Description."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    resume_file = request.files.get("resume")
    job_title = str(request.form.get("job_title", "")).strip()
    job_description = str(request.form.get("job_description", "")).strip()

    if not resume_file or not resume_file.filename:
        return jsonify({"success": False, "message": "Resume file is required"}), 400

    if not job_title or not job_description:
        return jsonify({"success": False, "message": "Job title and Job Description are required"}), 400

    safe_name = secure_filename(resume_file.filename)
    ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    if ext not in ALLOWED_RESUME_EXTENSIONS:
        return jsonify({"success": False, "message": "Allowed formats: PDF, DOCX, DOC"}), 400

    file_bytes = resume_file.read()
    if len(file_bytes) > (10 * 1024 * 1024):  # 10 MB limit
        return jsonify({"success": False, "message": "File exceeds 10 MB limit"}), 413

    try:
        user_id = getattr(g, "user_id", 0)
        evaluation = parse_and_match_resume(
            tenant_id=g.tenant_id,
            user_id=user_id,
            file_bytes=file_bytes,
            filename=safe_name,
            job_title=job_title,
            job_description=job_description
        )
        return jsonify({"success": True, "data": evaluation}), 201
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 400


@ai_features_bp.route("/recruitment/evaluations", methods=["GET"])
@require_permission("employee.read")
def get_recruitment_evaluations():
    """Retrieve saved candidate evaluations."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    limit = min(100, max(1, int(request.args.get("limit", 25))))
    evaluations = list_candidate_evaluations(g.tenant_id, limit=limit)
    return jsonify({"success": True, "data": evaluations}), 200


# ─── Feature 3: AI Salary & Payslip Explainer ────────────────────────────────

@ai_features_bp.route("/payroll/explain", methods=["POST"])
@_limiter.limit("20 per minute")
def explain_payslip():
    """Plain-language conversational explanation of an employee's payslip."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    data = request.get_json(silent=True) or {}
    month = str(data.get("month", "")).strip()
    target_emp_id = data.get("employee_id")
    question = str(data.get("question", "")).strip()

    if not month:
        return jsonify({"success": False, "message": "Month is required (format: YYYY-MM)"}), 400

    emp_id = int(target_emp_id) if target_emp_id else getattr(g, "employee_id", None)
    if not emp_id:
        return jsonify({"success": False, "message": "Employee ID required"}), 400

    # Privacy verification: employee can only explain their own payslip unless authorized payroll manager
    can_manage = getattr(g, "user_role", "") in ("PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "PAYROLL_MANAGER") or has_permission("payroll.read")
    if not can_manage and emp_id != getattr(g, "employee_id", None):
        return jsonify({"success": False, "message": "Access denied"}), 403

    result = explain_employee_payslip(
        tenant_id=g.tenant_id,
        employee_id=emp_id,
        month=month,
        user_question=question
    )
    if result.get("success"):
        return jsonify({"success": True, "data": result}), 200
    return jsonify(result), 404


# ─── Feature 4: AI Policy Simplifier & Multilingual Support ──────────────────

@ai_features_bp.route("/policies/simplify", methods=["POST"])
@_limiter.limit("20 per minute")
def simplify_policy():
    """Generates simplified policy takeaways in English, Hindi, Tamil, or Telugu."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    data = request.get_json(silent=True) or {}
    policy_id = data.get("policy_id")
    policy_title = data.get("policy_title")
    policy_content = data.get("policy_content") or data.get("policy_text") or data.get("content")
    target_lang = str(data.get("language", "en")).strip().lower()

    if not policy_id and not policy_title and not policy_content:
        return jsonify({"success": False, "message": "policy_id, policy_title, or policy_content is required"}), 400

    res = simplify_company_policy(
        tenant_id=g.tenant_id,
        policy_id=int(policy_id) if policy_id else None,
        policy_title=str(policy_title) if policy_title else None,
        policy_content=str(policy_content) if policy_content else None,
        target_language=target_lang
    )
    if res.get("success"):
        return jsonify({"success": True, "data": res}), 200
    return jsonify(res), 404


# ─── Feature 5: AI Performance Review & Appraisal Drafts ─────────────────────

@ai_features_bp.route("/performance/generate-draft", methods=["POST"])
@require_permission("employee.update")
@_limiter.limit("10 per minute")
def generate_performance_draft():
    """Generates an objective 90-day performance appraisal draft for manager review."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    data = request.get_json(silent=True) or {}
    employee_id = data.get("employee_id")
    period_days = int(data.get("period_days", 90))

    if not employee_id:
        return jsonify({"success": False, "message": "employee_id is required"}), 400

    user_id = getattr(g, "user_id", 0)
    draft = generate_performance_appraisal_draft(
        tenant_id=g.tenant_id,
        employee_id=int(employee_id),
        user_id=user_id,
        period_days=period_days
    )
    if draft.get("success"):
        return jsonify({"success": True, "data": draft}), 200
    return jsonify(draft), 400


# ─── Feature 6: Predictive Attrition / Retention Intelligence ────────────────

@ai_features_bp.route("/attrition/insights", methods=["GET"])
@require_permission("reports.read")
def get_attrition_overview():
    """Aggregates tenant-wide retention risk distribution for HR leadership."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    overview = get_department_retention_overview(g.tenant_id)
    return jsonify({"success": True, "data": overview}), 200


@ai_features_bp.route("/attrition/employee/<int:employee_id>", methods=["GET"])
@require_permission("reports.read")
def get_employee_retention_risk(employee_id):
    """Evaluates retention indicators for an individual employee with explainable signals."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    result = evaluate_employee_flight_risk(g.tenant_id, employee_id)
    if result.get("success"):
        return jsonify({"success": True, "data": result}), 200
    return jsonify(result), 404


# ─── Feature 7: Automated Attendance Anomaly Explainer ───────────────────────

@ai_features_bp.route("/attendance/anomaly-explanation", methods=["GET"])
@require_permission("reports.read")
def get_attendance_anomaly_explanation():
    """Groups concrete attendance anomalies and provides plain-language explanations with action items."""
    if not getattr(g, "tenant_id", None):
        return jsonify({"success": False, "message": "Tenant context required"}), 400

    explanation = explain_attendance_anomalies(g.tenant_id)
    return jsonify({"success": True, "data": explanation}), 200
