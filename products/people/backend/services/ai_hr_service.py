"""
DigiDARA AI Website & HR Assistant
====================================
Architecture:
  User Question + History
        ↓
  Intent Detection  (WEBSITE_KNOWLEDGE | EMPLOYEE_SUPPORT | ADMIN_SUPPORT | DATABASE_QUERY | GREETING | UNKNOWN)
        ↓
  Knowledge Base  OR  Role-Based SQL Generation
        ↓
  DB Execution (if DATABASE_QUERY)
        ↓
  Human-Readable Response Generation
        ↓
  Return Answer

Designed for future LLM provider swaps: only update _call_llm() to switch providers.
"""

import os
import json
import time
import re
import requests
from db import get_db_connection
from config import Config

# ─── LLM Client Setup ─────────────────────────────────────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY") or os.getenv("Grok_API_Key")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip() or "llama-3.3-70b-versatile"
GROQ_FALLBACK_MODEL = os.getenv("GROQ_FALLBACK_MODEL", "llama-3.1-8b-instant").strip() or "llama-3.1-8b-instant"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

# ─── Database Schema ──────────────────────────────────────────────────────────
DATABASE_SCHEMA = """
MySQL Database Tables:

1. employees (id, first_name, last_name, department, designation, basic_salary, joining_date, employment_type, status ['Active','Inactive'])
2. attendance (id, employee_id, date, check_in_time, check_out_time, total_hours, status ['Present','Absent','Late','Half Day','Holiday'], remarks)
3. leave_requests (id, employee_id, leave_type, start_date, end_date, total_days, reason, status ['Pending','Approved','Rejected'], created_at)
4. payroll (id, employee_id, month [YYYY-MM], basic_salary, net_salary, status ['Generated','Paid'])
5. activity (id, employee_id, task_title, deadline, status ['pending','in_progress','completed'], updated_at)
6. resignation_requests (id, employee_id, reason, applied_date, status ['Pending','Approved','Rejected'], notice_period_end_date)

Relationships: attendance.employee_id, leave_requests.employee_id, payroll.employee_id, activity.employee_id, resignation_requests.employee_id all reference employees.id
"""

# ─── Website Knowledge Base ───────────────────────────────────────────────────
def get_website_knowledge() -> str:
    """Load the external knowledge base file dynamically."""
    kb_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "DigiDARA_People_Chatbot_Knowledge_Base.txt")
    try:
        with open(kb_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"[KB LOAD ERROR] {e}")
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
    last_error = None

    for model in models:
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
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
                return content.strip()
            except Exception as error:
                last_error = error
                status = getattr(getattr(error, "response", None), "status_code", "network")
                print(f"[LLM] Model={model} attempt={attempt + 1} status={status} failed: {error}")
                if attempt == 0:
                    time.sleep(0.75)

        print(f"[LLM] Switching from {model} to the fallback model")

    raise RuntimeError(f"All configured AI models failed: {last_error}")


# ─── Step 1: Intent Detection ─────────────────────────────────────────────────
def detect_intent(question: str, history: list) -> str:
    """Classify the user's intent. Returns one of INTENT_LABELS."""
    recent_history = history[-12:] if history else []
    history_text = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in recent_history])

    system_prompt = f"""You are an intent classifier for an HRMS (HR Management System) chatbot.
Classify the user's latest message into EXACTLY ONE of these intents:

- GREETING: Hello, hi, good morning, thank you, bye, etc.
- WEBSITE_KNOWLEDGE: Questions about what the website does, its modules, features, or concepts (e.g. "What is attendance tracking?", "What can this website do?").
- EMPLOYEE_SUPPORT: Step-by-step how-to guidance for employee tasks (e.g. "How do I apply leave?", "How do I check my salary?").
- ADMIN_SUPPORT: Step-by-step how-to guidance for admin tasks (e.g. "How do I approve leave?", "How do I add an employee?").
- DATABASE_QUERY: Requests for real-time data from the database (e.g. "Who is absent today?", "Show my tasks", "How many leaves this month?", "Show payroll").
- UNKNOWN: Off-topic, irrelevant, or unanswerable questions.

Treat short follow-up messages such as "what about yesterday?", "show only pending ones", or
"how do I do that?" as continuations of the most recent conversation topic. Use the recent
conversation to inherit the correct intent instead of classifying the words in isolation.

Respond with ONLY the intent label. No explanation, no punctuation. Just the label.

Recent conversation:
{history_text}"""

    result = _call_llm(
        [{"role": "system", "content": system_prompt}, {"role": "user", "content": question}],
        temperature=0.0,
        max_tokens=20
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
3. Treat conversation history as an ongoing dialogue. Resolve pronouns, short follow-ups, corrections, and references to earlier answers seamlessly.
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

    # Add conversation history for context
    for msg in history[-12:]:
        messages.append({"role": msg["role"], "content": msg["content"]})

    messages.append({"role": "user", "content": question})

    return _call_llm(messages, temperature=0.45, max_tokens=1600)


# ─── Step 2b: SQL Generation ──────────────────────────────────────────────────
def generate_sql(question: str, history: list, user_role: str, employee_id: int) -> str:
    """Generate a safe SELECT SQL query based on the question, role, and user identity."""
    recent = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in history[-10:]])

    role_restriction = ""
    if user_role.lower() in ["employee"]:
        role_restriction = f"""
CRITICAL SECURITY RULE (MANDATORY):
- This user is an EMPLOYEE (not an admin). Their employee_id is {employee_id}.
- You MUST add a WHERE clause filtering by employee_id = {employee_id} for ALL queries involving personal data (attendance, leave_requests, payroll, activity, resignation_requests).
- NEVER return data for other employees.
- For tables like `employees`, you may only SELECT WHERE id = {employee_id}.
"""
    else:
        role_restriction = "This user is an ADMIN. They can query any/all employees."

    system_prompt = f"""You are a MySQL SELECT query generator for an HR system.
Generate a SELECT query to answer the user's question using ONLY the schema below.

{DATABASE_SCHEMA}

{role_restriction}

RULES:
1. Output ONLY a JSON object: {{"sql": "SELECT ..."}}
2. ONLY SELECT statements allowed. Never INSERT, UPDATE, DELETE, DROP, TRUNCATE, ALTER, UNION.
3. Use CURDATE() for today, DATE_FORMAT(CURDATE(), '%Y-%m') for current month.
4. Always JOIN employees to get full_name (CONCAT(first_name, ' ', last_name)) when showing employee data.
5. Limit results to 50 rows maximum.
6. Do NOT wrap in markdown code blocks. Output raw JSON only.

Recent conversation context:
{recent}"""

    for attempt in range(3):
        try:
            raw = _call_llm(
                [{"role": "system", "content": system_prompt}, {"role": "user", "content": question}],
                temperature=0.0,
                max_tokens=400,
                json_mode=True
            )
            data = json.loads(raw)
            sql = data.get("sql", "").strip()

            if not sql.lower().lstrip().startswith("select"):
                raise ValueError(f"Non-SELECT query generated: {sql}")

            forbidden_pattern = r"\b(insert|update|delete|drop|truncate|alter|create|replace|grant|revoke)\b"
            if re.search(forbidden_pattern, sql.lower()) or ";--" in sql:
                raise ValueError("Forbidden keyword or comment in query.")

            # For employees: verify their employee_id is in the query
            if user_role.lower() == "employee" and str(employee_id) not in sql:
                raise ValueError("Employee query missing required ID filter. Regenerating.")

            return sql

        except Exception as e:
            print(f"[SQL GEN] Attempt {attempt + 1} error: {e}")
            if attempt == 2:
                raise Exception(f"Could not generate a safe SQL query after 3 attempts. Last error: {e}")
            time.sleep(1)


# ─── Step 2c: Execute SQL ─────────────────────────────────────────────────────
def execute_query(sql: str) -> list:
    """Execute a validated SQL SELECT query and return results."""
    conn = get_db_connection()
    if not conn:
        return [{"error": "Database connection failed."}]
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql)
        results = cursor.fetchall()
        return results
    except Exception as e:
        error_str = str(e).lower()
        print(f"[SQL EXEC] Error: {e}")
        # Identify if table is missing
        if "table" in error_str and ("doesn't exist" in error_str or "not found" in error_str):
            return [{"error": "The required data table is currently unavailable."}]
        return [{"error": "A database error occurred while fetching the requested information."}]
    finally:
        try:
            cursor.close()
        except Exception:
            pass
        conn.close()


# ─── Step 3: Humanize DB Results ──────────────────────────────────────────────
def humanize_db_response(question: str, data: list, history: list) -> str:
    """Convert raw DB rows into a readable, friendly response."""
    if not data:
        return "No records were found matching your query. The data may not exist or nothing has been recorded yet."

    if isinstance(data, list) and len(data) == 1 and "error" in data[0]:
        return "I'm sorry, I couldn't retrieve the information you requested at this moment. Please verify the details or contact the administrator if the issue persists."

    data_str = json.dumps(data, indent=2, default=str)
    if len(data_str) > 8000:
        data_str = data_str[:8000] + "\n...[truncated for length]"

    messages = [
        {
            "role": "system",
            "content": """You are the DigiDARA AI HR Assistant. Present the database results clearly and professionally. Act naturally like ChatGPT.
RULES:
- Present data as intelligent, natural language summaries instead of raw data dumps. Never show raw JSON or rows.
- If results are empty ([]), say clearly that no records were found in a friendly way.
- When summarizing Attendance Data:
   * Provide an overview (e.g., Total employees, Present, Absent, Late arrivals).
   * Calculate and show attendance rates/percentages based on the provided records.
   * Add a brief observation or trend analysis (e.g., "Attendance looks healthy today").
   * List specific names only when relevant (e.g., "Employees who arrived late:").
- Use plain language and be concise, but maintain a helpful and conversational ChatGPT-like tone.
- Answer follow-up questions seamlessly using the conversation context.
- Use Indian Rupee symbol ₹ for salary amounts.
- Format dates in a human-readable way.
- NEVER expose SQL queries, stack traces, or technical database terminology to the user."""
        }
    ]

    for msg in history[-10:]:
        messages.append({"role": msg["role"], "content": msg["content"]})

    messages.append({
        "role": "user",
        "content": f"Question: {question}\n\nDatabase Results:\n{data_str}"
    })

    return _call_llm(messages, temperature=0.3, max_tokens=1200)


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
        return "Open the Attendance section to view daily status, check-in and check-out times, total hours, and attendance history. Live totals require the AI data service to reconnect."
    if "salary" in normalized or "payroll" in normalized or "payslip" in normalized:
        if is_employee:
            return "Open My Profile and select Salary Details to review your salary configuration and payroll history."
        return "Open Payroll to calculate, review, generate, or inspect payroll records for the selected month."
    if "profile" in normalized:
        return "Open My Profile, choose the relevant section, select Edit Profile, enter the changes, and select Save Changes."
    if "task" in normalized:
        return "Open the Tasks or Activity section to review assigned work, deadlines, and current status."
    if "resign" in normalized:
        return "Open the Resignation section to submit a request or review its approval status and notice-period details."

    return (
        "The AI response service is temporarily unavailable, but your conversation history is safe. "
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
            history:      List of {"role": "user"|"assistant", "content": "..."} dicts.
            user_role:    "Admin" or "Employee".
            employee_id:  The numeric DB employee ID of the logged-in user.
        Returns:
            {"response": str, "intent": str}
        """
        try:
            question = str(question).strip()
            if not question:
                return {"response": "Please ask me a question!", "intent": "UNKNOWN"}

            # Step 1: Detect intent
            intent = detect_intent(question, history)
            print(f"--- [AI ASSISTANT] Intent={intent} | Role={user_role} | EmpID={employee_id}")

            # Step 2 + 3: Route based on intent
            if intent == "GREETING":
                response = generate_knowledge_response(question, history, intent, user_role)

            elif intent in ("WEBSITE_KNOWLEDGE", "EMPLOYEE_SUPPORT", "ADMIN_SUPPORT"):
                response = generate_knowledge_response(question, history, intent, user_role)

            elif intent == "DATABASE_QUERY":
                if not Config.AI_SQL_ENABLED:
                    return {
                        "response": "Live HR database questions are temporarily disabled while DigiDARA moves them to audited, tenant-safe tools.",
                        "intent": intent,
                        "code": "AI_SQL_DISABLED"
                    }
                if employee_id is None and user_role.lower() == "employee":
                    return {
                        "response": "I couldn't identify your employee profile to fetch your data. Please make sure you are logged in.",
                        "intent": intent
                    }
                try:
                    sql = generate_sql(question, history, user_role, employee_id)
                    print(f"--- [AI ASSISTANT] Generated SQL: {sql}")
                    data = execute_query(sql)
                    print(f"--- [AI ASSISTANT] Rows fetched: {len(data) if isinstance(data, list) else 'N/A'}")
                    response = humanize_db_response(question, data, history)
                except Exception as e:
                    print(f"--- [AI ASSISTANT] DB Pipeline Error: {e}")
                    response = (
                        "I couldn't retrieve that data right now. "
                        "Please check if the information exists, or try rephrasing your question."
                    )

            else:  # UNKNOWN — use the conversational model instead of a canned refusal.
                response = generate_knowledge_response(question, history, intent, user_role)

            return {"response": response, "intent": intent}

        except Exception as e:
            print(f"--- [AI ASSISTANT] Critical Error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "response": local_service_fallback(question, user_role),
                "intent": "UNKNOWN"
            }
