"""
DigiDARA AI Website & HR Assistant
====================================
Architecture: local authorized HR handlers precede current-message-only inference.
Browser history and database rows never enter external context.

Designed for future LLM provider swaps: only update _call_llm() to switch providers.
"""

import os
import time
import re
import requests
import logging
from services.ai_privacy_service import sanitize_ai_payload, sanitize_ai_response, safe_log_ai_interaction

logger = logging.getLogger(__name__)

# ─── LLM Client Setup ─────────────────────────────────────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY") or os.getenv("Grok_API_Key")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip() or "openai/gpt-oss-120b"
GROQ_FALLBACK_MODEL = os.getenv("GROQ_FALLBACK_MODEL", "openai/gpt-oss-20b").strip() or "openai/gpt-oss-20b"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

# ─── Website Knowledge Base ───────────────────────────────────────────────────
def get_website_knowledge() -> str:
    """Load the external knowledge base file dynamically."""
    kb_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "DigiDARA_People_Chatbot_Knowledge_Base.txt")
    try:
        with open(kb_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception:
        logger.warning('chatbot_knowledge_unavailable')
        return "Knowledge base not available at the moment."

INTENT_LABELS = ["WEBSITE_KNOWLEDGE", "EMPLOYEE_SUPPORT", "ADMIN_SUPPORT", "DATABASE_QUERY", "GREETING", "UNKNOWN"]


# ─── Low-level LLM Caller (swap this to change provider) ─────────────────────
def _call_llm(messages: list, temperature: float = 0.2, max_tokens: int = 1500, json_mode: bool = False) -> str:
    """
    Call Groq through its OpenAI-compatible HTTP endpoint. Direct HTTP avoids
    Python SDK dependency conflicts across deployment environments.
    """
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured")

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    models = list(dict.fromkeys([GROQ_MODEL, GROQ_FALLBACK_MODEL]))

    privacy_policy = os.environ.get("AI_PRIVACY_POLICY", "STRICT")
    sanitized_messages = sanitize_ai_payload(messages, privacy_policy=privacy_policy)

    for model in models:
        payload = {
            "model": model,
            "messages": sanitized_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        # Groq's gpt-oss reasoning models spend the completion budget on
        # hidden reasoning before any visible text; keep effort low so short
        # completions (intent labels) still return non-empty content.
        if "gpt-oss" in model:
            payload["reasoning_effort"] = "low"
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        for attempt in range(2):
            try:
                response = requests.post(
                    GROQ_API_URL,
                    headers=headers,
                    json=payload,
                    timeout=(10, 60),
                )
                response.raise_for_status()
                result = response.json()
                content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
                if not isinstance(content, str) or not content.strip():
                    raise RuntimeError("The AI provider returned an empty response")
                clean_content = sanitize_ai_response(content.strip())
                safe_log_ai_interaction("groq_chat_completion", sanitized_messages, clean_content)
                return clean_content
            except Exception:
                logger.warning('chatbot_provider_failed attempt=%s', attempt + 1)
                if attempt == 0:
                    time.sleep(0.75)

        logger.info('chatbot_provider_fallback')

    raise RuntimeError('AI provider unavailable') from None


# ─── Step 1: Intent Detection ─────────────────────────────────────────────────
def detect_intent(question: str, history: list) -> str:
    """Classify the user's intent. Returns one of INTENT_LABELS."""
    # All browser history is excluded, regardless of role or provenance labels.

    system_prompt = f"""You are an intent classifier for an HRMS (HR Management System) chatbot.
Classify the user's latest message into EXACTLY ONE of these intents:

- GREETING: Hello, hi, good morning, thank you, bye, etc.
- WEBSITE_KNOWLEDGE: Questions about what the website does, its modules, features, or concepts (e.g. "What is attendance tracking?", "What can this website do?").
- EMPLOYEE_SUPPORT: Step-by-step how-to guidance for employee tasks (e.g. "How do I apply leave?", "How do I check my salary?").
- ADMIN_SUPPORT: Step-by-step how-to guidance for admin tasks (e.g. "How do I approve leave?", "How do I add an employee?").
- DATABASE_QUERY: Requests for real-time data from the database (e.g. "Who is absent today?", "Show my tasks", "How many leaves this month?", "Show payroll").
- UNKNOWN: Off-topic, irrelevant, or unanswerable questions.

Classify only the current question. Do not infer missing private context.
Respond with ONLY the intent label. No explanation, no punctuation."""

    result = _call_llm(
        [{"role": "system", "content": system_prompt}, {"role": "user", "content": question}],
        temperature=0.0,
        max_tokens=1000  # Reasoning models consume budget before the label; 20 returned empty content.
    ).strip().upper()

    for label in INTENT_LABELS:
        if label in result:
            return label
    return "UNKNOWN"


# ─── Step 2a: Knowledge / Support Response ────────────────────────────────────
def generate_knowledge_response(question: str, history: list, intent: str, user_role: str = "Employee") -> str:
    """Generate a response using the website knowledge base for non-DB queries."""
    kb_content = get_website_knowledge()
    messages = [
        {
            "role": "system",
            "content": f"""You are the DigiDARA AI Website Assistant — a capable, conversational assistant for DigiDARA People HRMS.

CURRENT USER ROLE: {user_role}
CURRENT INTENT: {intent}

Use the knowledge base below for platform-specific answers. For general workplace or HR questions, answer helpfully using your general knowledge. Never invent a DigiDARA feature, screen, button, policy, or live value that is not supported by the supplied context.

KNOWLEDGE BASE:
{kb_content}

RULES:
1. Respond directly to what the user asked. Be natural, clear, friendly, and professional; avoid canned introductions and repetitive closing phrases.
2. Match the answer length to the question. Use numbered steps only for procedures and concise bullets only when they improve clarity.
3. Only the current question is available. Ask for clarification when context is missing.
4. If asked "What can this website do?" or "What are the features?", provide a detailed and engaging overview of the platform.
5. NEVER reveal database credentials, SQL queries, stack traces, or internal technical details under any circumstances.
6. Answer reasonable general questions when possible. If the user requests unavailable live data or an unsupported action, explain the limitation and offer the closest useful next step.
7. Suggest a related action only when it materially helps; do not append generic offers to every answer.
8. If someone says hi/hello/greeting, respond warmly, introduce yourself as the DigiDARA AI HR Assistant, and ask how you can help.
9. Never claim that an action succeeded unless the system actually performed it, and never fabricate employee or company data.
10. Respect role boundaries: do not guide employees to admin-only operations as though they can perform them.
"""
        }
    ]

    # No browser user OR assistant history is eligible for provider context.
    messages.append({"role": "user", "content": question})

    return _call_llm(messages, temperature=0.45, max_tokens=1600)


# Retain legacy helper names as fail-closed compatibility boundaries. Never send
# database results to a provider, even when called outside the main handler.
def generate_sql(question: str, history: list, user_role: str, employee_id: int) -> str:
    raise RuntimeError('AI SQL is disabled')


def execute_query(sql: str) -> list:
    raise RuntimeError('AI SQL is disabled')


def humanize_db_response(question: str, data: list, history: list) -> str:
    return 'Use the authorized HR report to view these results.'


def local_service_fallback(question: str, user_role: str) -> str:
    """Provide useful guidance when the external AI service is temporarily unreachable."""
    normalized = question.lower()
    is_employee = user_role.lower() == "employee"

    if re.search(r"\b(hi|hello|hey|good morning|good afternoon|good evening)\b", normalized):
        return "Hello! I’m the DigiDARA HR Assistant. I can help with attendance, leave, payroll, tasks, profiles, and resignations."
    if "leave" in normalized:
        if is_employee:
            return "Open the Leave section to review your requests or submit a new leave application. Complete the leave type, dates, and reason, then submit it for approval."
        return "Open the Leave or Approvals section to review pending requests, inspect the dates and reason, and approve or reject each request."
    if "attendance" in normalized or "absent" in normalized or "present" in normalized:
        return "Open the Attendance section to view daily status, check-in and check-out times, total hours, and attendance history. You can also ask a supported live attendance question such as “Who is absent today?”"
    if "salary" in normalized or "payroll" in normalized or "payslip" in normalized:
        if is_employee:
            return "Open My Profile and select Salary Details to review your salary configuration and payroll history."
        return "Open Payroll to calculate, review, generate, or inspect payroll records for the selected month."
    if "profile" in normalized:
        return "Open My Profile, choose the relevant section, select Edit Profile, enter the changes, and select Save Changes."
    if "employee" in normalized:
        if is_employee:
            return "Open My Profile to review your personal and employment information. Contact your administrator for fields you cannot edit."
        return "Open Employees → Employee Profiles to search, add, review, edit, or deactivate an employee record."
    if "document" in normalized:
        return "Open the employee profile and use its Documents section to view or manage authorized employee documents."
    if "report" in normalized or "analytics" in normalized or "dashboard" in normalized:
        if is_employee:
            return "Open My Reports for your available personal reports, or use My Attendance for attendance history."
        return "Open Dashboard for workforce indicators, Attendance for attendance reports, or Payroll Run for payroll summaries and history."
    if "setting" in normalized or "company profile" in normalized:
        return "Open Settings for your account preferences. Authorized administrators can use Company Profile for organization details."
    if "integration" in normalized or "hikcentral" in normalized:
        if is_employee:
            return "Integration configuration is restricted to authorized administrators."
        return "Integration setup is an administrator operation. Configure tenant-owned connections, destinations, and explicit employee mappings before enabling scheduled synchronization."
    if "notification" in normalized:
        return "Use the notification bell to review current alerts and follow the linked item when action is required."
    if "task" in normalized:
        return "Open the Tasks or Activity section to review assigned work, deadlines, and current status."
    if "resign" in normalized:
        return "Open the Resignation section to submit a request or review its approval status and notice-period details."

    return (
        "The AI response service is temporarily unavailable. "
        "Please try the question again shortly, or ask about attendance, leave, payroll, tasks, profiles, or resignations."
    )


# ─── Master Handler ────────────────────────────────────────────────────────────
class AIWebsiteAssistant:
    """
    Orchestrates the full AI pipeline for the DigiDARA chatbot.
    Role-aware, context-aware, and secure.
    """

    @staticmethod
    def handle(question: str, history: list, user_role: str = "Employee", employee_id: int = None) -> dict:
        """
        Main entry point.
        Args:
            question:     The user's message.
            history:      Ignored; retained only for caller compatibility.
            user_role:    "Admin" or "Employee".
            employee_id:  The numeric DB employee ID of the logged-in user.
        Returns:
            {"response": str, "intent": str}
        """
        try:
            question = str(question).strip()[:1000]
            history = []  # Never trust browser provenance, including forged user messages.
            if not question:
                return {"response": "Please ask me a question!", "intent": "UNKNOWN", "response_mode": "local_fallback"}

            # Step 1: Detect intent
            intent = detect_intent(question, history)


            # Step 2 + 3: Route based on intent
            if intent == "GREETING":
                response = generate_knowledge_response(question, history, intent, user_role)

            elif intent in ("WEBSITE_KNOWLEDGE", "EMPLOYEE_SUPPORT", "ADMIN_SUPPORT"):
                response = generate_knowledge_response(question, history, intent, user_role)

            elif intent == "DATABASE_QUERY":
                return {
                    "response": "Live HR database questions are temporarily disabled while DigiDARA moves them to audited, tenant-safe tools.",
                    "intent": intent,
                    "code": "AI_SQL_DISABLED",
                    "response_mode": "local_fallback"
                }

            else:  # UNKNOWN — use the conversational model instead of a canned refusal.
                response = generate_knowledge_response(question, history, intent, user_role)

            return {"response": response, "intent": intent, "response_mode": "groq"}

        except Exception:
            logger.warning('chatbot_response_unavailable')
            return {
                "response": local_service_fallback(question, user_role),
                "intent": "UNKNOWN",
                "response_mode": "local_fallback"
            }
