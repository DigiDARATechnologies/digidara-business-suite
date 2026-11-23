"""P2.4: single AI Gateway for /api/chatbot/ask and /api/admin-ai/chat.

Routing order: classifier -> operational (chatbot_live_data) -> workflow
guidance -> knowledge (UnifiedAIService). Adapters only build context and map
response contracts; no routing logic lives in routes/.
"""
import logging
import re

from services import chatbot_live_data
from services.query_classifier import classify_query
from services.ai.unified_ai_service import UnifiedAIService

logger = logging.getLogger(__name__)

OPERATIONAL_NO_DATA = "No operational data is available for that request right now."


def get_unified_service() -> UnifiedAIService:
    """Seam for tests and adapters: shared knowledge-gateway instance."""
    return _UNIFIED


_UNIFIED = UnifiedAIService()


class AIGatewayService:
    """Classify once, route once: operational, workflow, or knowledge."""

    def handle_query(self, message: str, tenant_id, permissions_check,
                     live_data_fn=None, workflow_fn=None, unified_fn=None):
        """Route one message.

        ``live_data_fn``/``workflow_fn``/``unified_fn`` are adapter-supplied
        seams (module attribute reads at call time) so tests and adapters that
        patch their own module names keep intercepting; defaults are the
        canonical chatbot_live_data / unified-gateway implementations.
        """
        # Prompts can contain employee, payroll, attendance, or other sensitive
        # information. Keep operational logs useful without retaining content.
        logger.info("[AI_GATEWAY] request tenant_id=%s message_length=%s", tenant_id, len(message))
        is_operational, domain = classify_query(message)
        logger.info("[CLASSIFIER] operational=%s domain=%s", is_operational, domain)

        if is_operational:
            return self._live(message, tenant_id, permissions_check, domain,
                              live_data_fn or chatbot_live_data.route_live_data)

        guidance = (workflow_fn or chatbot_live_data.route_workflow_guidance)(message)
        if guidance:
            logger.info("[AI_GATEWAY] route=workflow_guidance intent=%s", guidance.get("intent"))
            return {"route": "workflow_guidance", "response_mode": "workflow_guidance",
                    "response": guidance["response"], "intent": guidance.get("intent"),
                    "source_type": "workflow_guidance"}

        if re.search(r"\b(?:executive|morning|daily)\s+briefing\b", message, re.I):
            if permissions_check("reports.read"):
                try:
                    from services.ai_briefing_service import generate_executive_briefing
                    briefing = generate_executive_briefing(tenant_id)
                    att = briefing.get("attendance_summary", {})
                    resp = (
                        f"**{briefing.get('headline', 'Daily Executive Briefing')}**\n\n"
                        f"{briefing.get('ai_narrative', '')}\n\n"
                        f"• **Present**: {att.get('present', 0)} / {att.get('total_employees', 0)} ({att.get('attendance_rate_pct', 0)}%)\n"
                        f"• **Pending Approvals**: {briefing.get('leave_summary', {}).get('pending_approvals', 0)} leave requests\n\n"
                        f"**Recommended Actions:**\n" + "\n".join(f"- {r}" for r in briefing.get('recommendations', []))
                    )
                    return {"route": "live_data", "response_mode": "deterministic_live_data",
                            "response": resp, "intent": "executive_briefing",
                            "authorized": True, "source_type": "live_data"}
                except Exception as e:
                    logger.warning("[AI_GATEWAY] briefing generation fallback: %s", e)

        return self._knowledge(message, tenant_id, permissions_check,
                               unified_fn or get_unified_service)

    # ── Operational route ────────────────────────────────────────────────
    def _live(self, message, tenant_id, permissions_check, domain, live_data_fn):
        logger.info("[LIVE_DATA] handler=route_live_data domain=%s", domain)
        if domain == "payroll" and re.search(r"\bexplain\b.*\b(?:salary|payslip)\b|\b(?:salary|payslip)\b.*\bexplain\b", message, re.I):
            try:
                from flask import g
                emp_id = getattr(g, "employee_id", None)
                if emp_id:
                    from services.ai_payroll_service import explain_employee_payslip
                    from datetime import date
                    curr_month = date.today().strftime("%Y-%m")
                    res = explain_employee_payslip(tenant_id, emp_id, month=curr_month, user_question=message)
                    if res.get("success"):
                        return {"route": "live_data", "response_mode": "deterministic_live_data",
                                "response": res.get("ai_explanation", "Payslip explained successfully."),
                                "intent": "payroll_explanation", "authorized": True,
                                "source_type": "live_data"}
            except Exception as e:
                logger.warning("[AI_GATEWAY] payslip explainer fallback: %s", e)
        try:
            result = live_data_fn(message, tenant_id, permissions_check)
        except Exception:
            logger.warning("[LIVE_DATA] handler_failed domain=%s", domain)
            result = None
            failed = True
        else:
            failed = False
        if result:
            logger.info("[LIVE_DATA] answered intent=%s", result.get("intent"))
            return {"route": "live_data", "response_mode": "deterministic_live_data",
                    "response": result["response"], "intent": result.get("intent"),
                    "authorized": result.get("authorized", True),
                    "source_type": "live_data"}
        logger.info("[LIVE_DATA] no data domain=%s failed=%s", domain, failed)
        return {"route": "live_data", "response_mode": "operational_no_data",
                "response": OPERATIONAL_NO_DATA, "intent": domain,
                "authorized": True, "source_type": "live_data"}

    # ── Knowledge route ──────────────────────────────────────────────────
    def _knowledge(self, message, tenant_id, permissions_check, unified_fn):
        logger.info("[UNIFIED_RAG] request tenant_id=%s message_length=%s", tenant_id, len(message))
        try:
            result = unified_fn().handle_query(message, tenant_id)
        except Exception:
            logger.warning("[UNIFIED_RAG] gateway_failed")
            return {"route": "fallback", "response_mode": "knowledge_miss",
                    "source_type": None}
        if not isinstance(result, dict):
            # Defensive: a misbehaving seam returned a non-mapping; treat as miss
            # rather than propagating into a 500 (tests patch this seam loosely).
            logger.warning("[UNIFIED_RAG] non_dict_result type=%s", type(result).__name__)
            return {"route": "fallback", "response_mode": "knowledge_miss",
                    "source_type": None}
        sources = result.get("sources") or []
        exposes_employee_profiles = any(
            str(source.get("type") or "").lower() == "employee_profile"
            for source in sources if isinstance(source, dict)
        )
        can_read_directory = (
            permissions_check("employee.read")
            or permissions_check("reports.read")
        )
        if exposes_employee_profiles and not can_read_directory:
            logger.warning("[UNIFIED_RAG] denied restricted employee profile source")
            return {
                "route": "live_data",
                "response_mode": "deterministic_live_data",
                "response": "You don't have permission to view employees information.",
                "intent": "employee_search",
                "authorized": False,
                "source_type": "live_data",
            }
        if result.get("success") and result.get("confidence", 0) > 0 and result.get("sources"):
            logger.info("[UNIFIED_RAG] answered source=%s confidence=%s",
                        sources[0].get("type"), result.get("confidence"))
            return {"route": "knowledge", "response_mode": "unified_rag",
                    "success": True, "answer": result["answer"],
                    "confidence": result.get("confidence"), "sources": sources,
                    "source_type": sources[0].get("type"), "intent": result.get("intent"),
                    "intent_confidence": result.get("intent_confidence")}
        logger.info("[UNIFIED_RAG] no grounded knowledge for message")
        return {"route": "fallback", "response_mode": "knowledge_miss",
                "source_type": None, "success": result.get("success", True),
                "answer": result.get("answer"), "confidence": 0.0, "sources": [],
                "intent": result.get("intent"),
                "intent_confidence": result.get("intent_confidence")}
