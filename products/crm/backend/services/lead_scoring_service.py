from datetime import datetime

from extensions import db
from models import MessageLog, Task, Tenant
from services import plan_service
from services.ai_service import classify_lead, classify_lead_type, lead_scoring_context
from services.ai_followup_schedule_service import schedule_next_followup, test_mode_enabled
from services.entitlement_service import EntitlementError
from services.usage_meter_service import commit as commit_usage, reserve as reserve_usage


VALID_TEMPERATURES = {"hot", "warm", "cold"}
STRUCTURED_LEAD_TYPES = {
    "course": "Course Enquiry",
    "training": "Course Enquiry",
    "internship": "Internship Enquiry",
    "business": "Business Enquiry",
}


def scoring_available(lead):
    tenant = db.session.get(Tenant, lead.tenant_id) if lead.tenant_id else None
    return tenant is not None and plan_service.available(tenant, "ai_scoring")


def lead_scoring_signature(lead):
    """Return the fields whose meaning can change a lead's sales priority."""
    return tuple(str(value or "").strip() for value in (
        lead.lead_category,
        lead.course_name,
        lead.internship_name,
        lead.business_requirement,
        lead.service,
        lead.source,
        lead.deal_value,
        lead.notes,
    ))


def _reserve_lead_ai(lead, operation, signature):
    """Reserve one deterministic credit for an automatic lead AI operation."""
    import hashlib

    digest = hashlib.sha256(repr(signature).encode("utf-8")).hexdigest()[:32]
    identity = lead.id or str(lead.phone or lead.email or "new")[:80]
    return reserve_usage(
        lead.tenant_id, "ai_credits", 1, operation,
        f"lead-ai:{operation}:{identity}:{digest}",
        metadata={"lead_id": lead.id},
    )


def score_and_apply_lead(lead, allow_external=True, meter_usage=True):
    """Classify a lead and persist the complete scoring result on the model."""
    if not scoring_available(lead):
        return {"skipped": True, "reason": "AI scoring is not available on this workspace plan"}
    usage_transaction = None
    if meter_usage:
        try:
            usage_transaction = _reserve_lead_ai(lead, "lead_scoring", lead_scoring_signature(lead))
        except EntitlementError as exc:
            return {"skipped": True, "reason": str(exc), "code": exc.code}
    messages = MessageLog.query.filter_by(tenant_id=lead.tenant_id, recipient_type="lead", recipient_id=lead.id).all() if lead.id else []
    open_tasks = Task.query.filter(
        (Task.tenant_id == lead.tenant_id) &
        (Task.related_type == "lead") &
        ((Task.related_id == lead.id) | (Task.related_name == lead.name)) &
        (Task.status != "done")
    ).count() if lead.id else 0
    scoring_args = {
        "message_count": len(messages),
        "successful_messages": len([message for message in messages if message.status == "sent"]),
        "open_tasks": open_tasks,
    }
    # Bulk CSV imports must finish inside the HTTP request timeout. Running one
    # external classifier request per row made otherwise-valid imports time out
    # in the browser. The deterministic scorer applies the same temperature,
    # score and next-action fields without network I/O.
    result = (
        classify_lead(lead, **scoring_args)
        if allow_external
        else lead_scoring_context(lead, **scoring_args)
    )
    tag = str(result.get("tag") or "").strip().lower()
    previous_tag = lead.tag
    lead.tag = tag if tag in VALID_TEMPERATURES else "cold"
    lead.ai_score = max(0, min(100, int(result.get("score") or 0)))
    lead.ai_reason = str(result.get("reason") or "Lead classified from the available CRM information.").strip()
    factors = result.get("factors")
    lead.ai_score_factors = "; ".join(map(str, factors)) if isinstance(factors, list) else str(factors or "").strip()
    lead.ai_next_best_action = str(result.get("next_best_action") or "Review the lead and confirm the next step.").strip()
    lead.ai_scored_at = datetime.utcnow()
    if test_mode_enabled() and lead.ai_followup_enabled is not False and (
        lead.ai_next_followup_at is None or previous_tag != lead.tag
    ):
        schedule_next_followup(lead)
    if usage_transaction is not None:
        commit_usage(usage_transaction)
    return result


def classify_and_apply_lead_type(lead, meter_usage=True):
    if not scoring_available(lead):
        return {"skipped": True, "reason": "AI classification is not available on this workspace plan"}
    usage_transaction = None
    structured_type = STRUCTURED_LEAD_TYPES.get(str(lead.lead_category or "").strip().casefold())
    if structured_type:
        # The tenant's selected form/category is stronger and more reliable than
        # asking an LLM to infer the same fact from free-form notes. No AI call
        # is made, so no AI usage is reserved.
        result = {"lead_type": structured_type, "status": "classified", "error": None}
    else:
        if meter_usage:
            try:
                usage_transaction = _reserve_lead_ai(lead, "lead_classification", (lead.notes,))
            except EntitlementError as exc:
                return {"skipped": True, "reason": str(exc), "code": exc.code}
        result = classify_lead_type(lead.notes, tenant_id=lead.tenant_id)
    lead.lead_type = result["lead_type"]
    lead.lead_type_status = result["status"]
    lead.lead_type_error = result["error"]
    lead.lead_type_classified_at = datetime.utcnow() if result["status"] == "classified" else None
    if usage_transaction is not None:
        commit_usage(usage_transaction)
    return result


def rescore_if_changed(lead, previous_signature=None, force=False, meter_usage=True):
    if not scoring_available(lead):
        return False
    if force or previous_signature is None or lead_scoring_signature(lead) != previous_signature:
        score_and_apply_lead(lead, meter_usage=meter_usage)
        return True
    return False
