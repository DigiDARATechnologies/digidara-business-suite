import json
import logging
from typing import Any, Dict, List, Optional

from db import get_db_connection
from services.ai_hr_service import _call_llm
from services.audit_service import close_safely, write_audit

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES = {
    "en": "English",
    "hi": "Hindi (हिन्दी)",
    "ta": "Tamil (தமிழ்)",
    "te": "Telugu (తెలుగు)"
}


def simplify_company_policy(
    tenant_id: int,
    policy_id: Optional[int] = None,
    policy_title: Optional[str] = None,
    policy_content: Optional[str] = None,
    target_language: str = "en"
) -> Dict[str, Any]:
    """Retrieves an active company policy and generates a simplified, plain-language explanation

    with optional multilingual translation (English, Hindi, Tamil, Telugu).
    """
    conn = None
    try:
        policy = None
        if policy_content:
            policy = {
                "id": policy_id or 0,
                "title": policy_title or "Company Policy",
                "content": policy_content
            }
        else:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            if policy_id:
                cursor.execute("SELECT * FROM company_policies WHERE id = %s AND tenant_id = %s", (policy_id, tenant_id))
                policy = cursor.fetchone()
            elif policy_title:
                cursor.execute("""
                    SELECT * FROM company_policies 
                    WHERE tenant_id = %s AND (LOWER(title) LIKE %s OR LOWER(category) LIKE %s)
                    ORDER BY id DESC LIMIT 1
                """, (tenant_id, f"%{policy_title.lower()}%", f"%{policy_title.lower()}%"))
                policy = cursor.fetchone()

        if not policy:
            return {
                "success": False,
                "message": "Policy document not found. Please verify the policy name or ID."
            }

        title = policy.get("title") or "Company Policy"
        content = policy.get("content") or policy.get("description") or ""
        category = policy.get("category") or "General"

        lang_code = target_language.lower() if target_language in SUPPORTED_LANGUAGES else "en"
        lang_name = SUPPORTED_LANGUAGES[lang_code]

        # Default deterministic summary
        summary_bullets = [
            f"Policy applies to all active employees under {category}.",
            "Employees are expected to adhere to compliance and reporting standards.",
            "Contact your HR representative for specific exception requests."
        ]
        key_takeaways = f"{title}: Standard operational guidelines under {category}."

        try:
            prompt = f"""You are an Expert HR Policy Communicator. Simplify this company policy into plain, friendly language that any employee can easily understand.

Language: Translate the response strictly into {lang_name}.

Policy Title: {title}
Category: {category}
Full Policy Content:
{content[:3000]}

Respond ONLY in valid JSON with this exact structure:
{{
  "title": "{title}",
  "language": "{lang_name}",
  "simple_explanation": "<concise 2-paragraph explanation in {lang_name}>",
  "key_takeaways": [
    "<bullet point 1 in {lang_name}>",
    "<bullet point 2 in {lang_name}>",
    "<bullet point 3 in {lang_name}>"
  ],
  "eligibility_and_rules": "<who this applies to and how to comply in {lang_name}>"
}}"""
            llm_res = _call_llm([{"role": "user", "content": prompt}], temperature=0.2, json_mode=True)
            parsed = json.loads(llm_res)
            return {
                "success": True,
                "policy_id": policy["id"],
                "policy_title": title,
                "category": category,
                "language": lang_code,
                "language_name": lang_name,
                "explanation": parsed.get("simple_explanation", key_takeaways),
                "key_takeaways": parsed.get("key_takeaways", summary_bullets),
                "eligibility_and_rules": parsed.get("eligibility_and_rules", "Applicable to all full-time staff."),
                "effective_date": policy.get("effective_date").isoformat() if policy.get("effective_date") else None
            }
        except Exception as e:
            logger.info("LLM policy simplification unavailable, using fallback: %s", e)
            return {
                "success": True,
                "policy_id": policy["id"],
                "policy_title": title,
                "category": category,
                "language": "en",
                "language_name": "English",
                "explanation": content[:500] if content else key_takeaways,
                "key_takeaways": summary_bullets,
                "eligibility_and_rules": "Consult HR portal for complete documentation.",
                "effective_date": policy.get("effective_date").isoformat() if policy.get("effective_date") else None
            }
    finally:
        close_safely(cursor, conn)
