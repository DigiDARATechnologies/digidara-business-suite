from flask import Blueprint, request, jsonify, g
import os
import time
import random
import requests as http_requests
from db import get_db_connection
from services.ai_website_assistant import AIWebsiteAssistant
from services.chatbot_live_data import route_live_data, route_workflow_guidance
from authorization import has_permission

chatbot_bp = Blueprint('chatbot', __name__)

KB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "DigiDARA_People_Chatbot_Knowledge_Base.txt")


# ─── AISensy OTP Sender ────────────────────────────────────────────────────────
def send_otp(phone, email, otp, name="User"):
    """Send OTP strictly via WhatsApp using AISensy."""
    api_key = os.getenv("AISENSY_API_KEY", "").strip().strip('"')

    with open("aisensy_debug.log", "a", encoding="utf-8") as log_file:
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        log_file.write(f"\n--- [{timestamp}] OTP ATTEMPT FOR {phone} ---\n")

        if not api_key or api_key == "YOUR_AISENSY_KEY_HERE":
            log_file.write(f"ERROR: No API Key found in env\n")
            return False

        try:
            url = "https://backend.aisensy.com/campaign/t1/api/v2"
            payload = {
                "apiKey": api_key,
                "campaignName": "otp_verification_campaign",
                "destination": f"91{phone}",
                "userName": name,
                "templateParams": [otp],
                "buttons": [
                    {
                        "type": "button",
                        "sub_type": "url",
                        "index": 0,
                        "parameters": [{"type": "text", "text": otp}]
                    }
                ]
            }
            log_file.write(f"Request Payload: {payload}\n")
            res = http_requests.post(url, json=payload, timeout=10)
            log_file.write(f"Response Status: {res.status_code}\n")
            log_file.write(f"Response Body: {res.text}\n")
            return res.status_code == 200
        except Exception as e:
            log_file.write(f"CRITICAL ERROR: {str(e)}\n")
            return False


# ─── Public AI Response (using knowledge base file) ───────────────────────────
def _load_kb():
    """Load the knowledge base file."""
    try:
        with open(KB_PATH, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"[KB LOAD ERROR] {e}")
        return ""


def _parse_history(raw_history):
    """Safely parse and validate conversation history from request."""
    if not isinstance(raw_history, list):
        return []
    validated = []
    for msg in raw_history:
        if isinstance(msg, dict) and msg.get("role") in ("user", "assistant") and msg.get("content"):
            validated.append({
                "role": str(msg["role"]),
                "content": str(msg["content"])[:2000]  # Cap length per message
            })
    return validated[-20:]  # Keep last 20 messages max


# ─── Internal Admin/Employee Chatbot Route ─────────────────────────────────────
@chatbot_bp.route('/ask', methods=['POST'])
def ask():
    """
    Internal chatbot for logged-in users (Admin + Employee).
    Uses AIWebsiteAssistant with full intent detection, role-based DB queries, and history.
    Auth is handled globally by the JWT middleware.
    """
    data = request.json or {}
    message = str(data.get('message', '')).strip()
    if not message:
        return jsonify({"success": False, "error": "Message is required"}), 400

    # Input length guard
    if len(message) > 1000:
        return jsonify({"success": False, "error": "Message too long. Please keep it under 1000 characters."}), 400

    # Extract user context from g (set by JWT middleware)
    user_role = str(getattr(g, 'user_role', 'Employee')).strip()
    current_user = getattr(g, 'current_user', {}) or {}
    employee_id = getattr(g, 'employee_id', None) or current_user.get('employee_id')

    # Parse conversation history for context
    history = _parse_history(data.get('history', []))

    print(f"--- [CHATBOT /ask] Role={user_role} | EmpID={employee_id} | Msg={message[:80]}")

    try:
        live_result = route_live_data(message, g.tenant_id, has_permission)
        if live_result:
            print(f"--- [CHATBOT LIVE] Intent={live_result['intent']} Tenant={g.tenant_id} User={getattr(g, 'user_id', None)} Authorized={live_result.get('authorized')}")
            return jsonify({"success": True, **live_result})

        workflow_result = route_workflow_guidance(message)
        if workflow_result:
            return jsonify({"success": True, **workflow_result})

        result = AIWebsiteAssistant.handle(
            question=message,
            history=history,
            user_role=user_role,
            employee_id=employee_id
        )
        return jsonify({
            "success": True,
            "response": result["response"],
            "intent": result.get("intent", "UNKNOWN")
        })
    except Exception as e:
        print(f"[CHATBOT /ask ERROR] {e}")
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": "Something went wrong. Please try again."}), 500


# ─── Public Chat Route (Lead Gen + OTP Funnel) ─────────────────────────────────
@chatbot_bp.route('/public', methods=['POST'])
def public_chat():
    """Stateful public chatbot: captures lead (Name → Email → Phone → OTP) before answering."""
    data = request.json or {}
    user_message = str(data.get('message', '')).strip()
    session_id   = str(data.get('sessionId', '')).strip()

    if not user_message or not session_id:
        return jsonify({"success": False, "error": "message and sessionId are required"}), 400

    if len(user_message) > 1000:
        return jsonify({
            "success": False,
            "error": "Please keep your message under 1000 characters."
        }), 400

    # Answer immediately like a conversational assistant. Contact details remain
    # optional through the dedicated home-page contact form.
    history = _parse_history(data.get('history', []))
    try:
        result = AIWebsiteAssistant.handle(
            question=user_message,
            history=history,
            user_role="Public",
            employee_id=None
        )
        return jsonify({
            "success": True,
            "response": result["response"],
            "intent": result.get("intent", "PUBLIC_ASSISTANT")
        })
    except Exception as e:
        print(f"[PUBLIC CHATBOT ERROR] {e}")
        return jsonify({
            "success": False,
            "error": "I could not prepare an answer just now. Please try again."
        }), 500

    conn   = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # ── Fetch existing session ──────────────────────────────────────────────
        cursor.execute("SELECT * FROM leads WHERE session_id = %s", (session_id,))
        lead = cursor.fetchone()

        # ── 1. Brand-new visitor ────────────────────────────────────────────────
        if not lead:
            cursor.execute(
                "INSERT INTO leads (session_id, original_query, state) VALUES (%s, %s, 'AWAITING_NAME')",
                (session_id, user_message)
            )
            conn.commit()
            return jsonify({
                "success": True,
                "response": "Great question! Let me check that for you. 😊\n\nBut first, may I know your **name**?"
            })

        # ── 2. Already verified → answer using AI ──────────────────────────────
        if lead.get('is_verified'):
            history = _parse_history(data.get('history', []))
            result = AIWebsiteAssistant.handle(
                question=user_message,
                history=history,
                user_role="Public",
                employee_id=None
            )
            return jsonify({"success": True, "response": result["response"]})

        # ── 3. Funnel stages ────────────────────────────────────────────────────
        state = lead.get('state', 'AWAITING_NAME')

        if state == 'AWAITING_NAME':
            cursor.execute(
                "UPDATE leads SET name = %s, state = 'AWAITING_EMAIL' WHERE session_id = %s",
                (user_message, session_id)
            )
            conn.commit()
            return jsonify({
                "success": True,
                "response": f"Nice to meet you, **{user_message}**! 😊\n\nCould you please share your **email address**? 📧"
            })

        elif state == 'AWAITING_EMAIL':
            cursor.execute(
                "UPDATE leads SET email = %s, state = 'AWAITING_PHONE' WHERE session_id = %s",
                (user_message, session_id)
            )
            conn.commit()
            return jsonify({
                "success": True,
                "response": "Got it! 📧\n\nNow please share your **10-digit WhatsApp number** 📞."
            })

        elif state == 'AWAITING_PHONE':
            otp = str(random.randint(100000, 999999))
            cursor.execute(
                "UPDATE leads SET phone = %s, otp = %s, state = 'VERIFYING_OTP' WHERE session_id = %s",
                (user_message, otp, session_id)
            )
            conn.commit()
            cursor.execute("SELECT name, email, phone FROM leads WHERE session_id = %s", (session_id,))
            updated = cursor.fetchone()
            print(f"[CHATBOT] Stage AWAITING_PHONE -> Triggering send_otp for {updated['phone']}")
            send_otp(updated['phone'], updated['email'], otp, updated['name'])
            return jsonify({
                "success": True,
                "response": (
                    f"📩 I've sent a **6-digit OTP** to your WhatsApp number **{user_message}**.\n\n"
                    "Please enter it here to verify 🔐\n\n"
                    "_(Didn't receive it? Type **resend** to get a new OTP.)_"
                )
            })

        elif state == 'VERIFYING_OTP':
            if user_message.lower() == 'resend':
                new_otp = str(random.randint(100000, 999999))
                cursor.execute(
                    "UPDATE leads SET otp = %s WHERE session_id = %s",
                    (new_otp, session_id)
                )
                conn.commit()
                send_otp(lead.get('phone', ''), lead.get('email', ''), new_otp, lead.get('name', 'User'))
                return jsonify({"success": True, "response": "🔄 New OTP sent! Please check your WhatsApp."})

            if user_message == lead.get('otp'):
                cursor.execute(
                    "UPDATE leads SET is_verified = TRUE, state = 'COMPLETED' WHERE session_id = %s",
                    (session_id,)
                )
                conn.commit()
                original_q = lead.get('original_query', user_message)
                result = AIWebsiteAssistant.handle(
                    question=original_q,
                    history=[],
                    user_role="Public",
                    employee_id=None
                )
                return jsonify({
                    "success": True,
                    "response": (
                        f"✅ **Your number is verified!**\n\n"
                        f"Here's the answer to your earlier question:\n\n{result['response']}"
                    )
                })
            else:
                return jsonify({
                    "success": True,
                    "response": "❌ That OTP doesn't match. Please try again, or type **resend** to get a new one."
                })

        # Fallback for COMPLETED state
        result = AIWebsiteAssistant.handle(
            question=user_message,
            history=_parse_history(data.get('history', [])),
            user_role="Public",
            employee_id=None
        )
        return jsonify({"success": True, "response": result["response"]})

    except Exception as e:
        print(f"[PUBLIC CHATBOT ERROR] {e}")
        import traceback; traceback.print_exc()
        return jsonify({"success": False, "error": "Something went wrong. Please try again."}), 500
    finally:
        cursor.close()
        conn.close()
