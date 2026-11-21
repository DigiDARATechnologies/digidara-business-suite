from fastapi import APIRouter, Depends
import datetime
import os
import re
import httpx
from pydantic import BaseModel

from app.services import gemini_engine, groq_service
from app.services.groq_service import generate_response
from app.services.campaign_service import get_campaign_prompt
from app.services.conversation_service import save_conversation
from app.database.db import get_db
from app.api.auth import MEMBER_ROLE_CODES, current_admin, current_user, require_permission
from app.services import customer_service
from app.services.chatbot_knowledge import build_chatbot_knowledge
from app.services import assistant_tools
from app.livekit_agent.memory_kb import get_full_knowledge, search as memory_kb_search
from app.services.tenant_branch_service import build_branches_context, list_branches
from app.api.request_limits import rate_limit
from app.services.shared_usage_service import record_shared_service_usage

# Playground routes: each one checks the ("playground", "use") permission.
router = APIRouter(tags=["AI"], dependencies=[Depends(current_user)])
# Every signed-in member can use the dashboard assistant, not only admins.
assistant_router = APIRouter(tags=["AI"])

class ChatTurn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    page: str | None = None
    # Playground only: "english" / "tamil" (None = campaign/customer default)
    # and the test conversation so far, so follow-ups make sense.
    language: str | None = None
    history: list[ChatTurn] | None = None


PLAYGROUND_HISTORY_TURNS = 10
# Above this, include only the best-matching knowledge for the message: the
# whole base made Groq refuse the request (8k tokens/minute on its free tier).
PLAYGROUND_FULL_KNOWLEDGE_MAX_CHARS = 12000


def _playground_history(data: ChatRequest) -> list[dict]:
    turns = [t for t in (data.history or []) if t.role in ("user", "assistant") and t.content.strip()]
    return [{"role": t.role, "content": t.content[:2000]} for t in turns[-PLAYGROUND_HISTORY_TURNS:]]


def _playground_prompt(db, tenant_id: int, campaign_id: int, prompt: str, language: str, message: str) -> str:
    """Campaign prompt + that campaign's own knowledge and branches, as on live calls.

    Including the knowledge up front (marked RETRIEVED KNOWLEDGE) also skips
    generate_response's per-message ChromaDB lookup -- the slow part -- which
    searched shared seed content rather than this tenant's campaign anyway.
    """
    lang = "ta" if language == "tamil" else "en"
    try:
        knowledge = get_full_knowledge(lang, tenant_id=tenant_id, db=db, campaign_id=campaign_id)
        if knowledge is None or len(knowledge) > PLAYGROUND_FULL_KNOWLEDGE_MAX_CHARS:
            # too large to include whole: best matches for this message
            knowledge = memory_kb_search(message, lang=lang, top_k=5, tenant_id=tenant_id, db=db, campaign_id=campaign_id)
    except Exception as exc:
        print(f"[Playground] knowledge unavailable: {type(exc).__name__}: {exc}")
        knowledge = None
    try:
        branches = build_branches_context(list_branches(db, tenant_id))
    except Exception:
        branches = ""
    parts = [prompt]
    if branches:
        parts.append(branches)
    parts.append("RETRIEVED KNOWLEDGE:\n" + (knowledge or "(no uploaded knowledge for this campaign)"))
    return "\n\n".join(parts)


def _playground_language(requested: str | None, prompt: str, customer: dict | None = None) -> str:
    if requested in ("english", "tamil"):
        return requested
    if _campaign_requires_tamil_only(prompt) or ((customer or {}).get("language") or "").strip().lower() == "tamil":
        return "tamil"
    return "english"


def _is_hot_lead_count_question(message: str) -> bool:
    """Recognise a request for the Lead Pipeline's Hot Lead total."""
    normalized = " ".join((message or "").lower().split())
    return bool(re.search(r"\b(?:how many|number of|count)\s+hot\s+leads?\b", normalized))


def _hot_lead_count(cursor, tenant_id: int) -> int:
    """Return the Lead Pipeline Hot Lead count for one tenant."""
    cursor.execute(
        """SELECT COUNT(*) AS total FROM (
               SELECT customer_id, qualification, lead_score,
                      ROW_NUMBER() OVER (
                          PARTITION BY customer_id ORDER BY created_at DESC, id DESC
                      ) AS latest_rank
               FROM call_logs
               WHERE tenant_id=%s AND customer_id IS NOT NULL
                 AND status='completed' AND COALESCE(duration,0)>0
             ) latest
             WHERE latest_rank=1 AND (
                 qualification='hot'
                 OR (qualification IS NULL AND COALESCE(lead_score,0)>=70)
             )""",
        (tenant_id,),
    )
    return int((cursor.fetchone() or {}).get("total") or 0)

def _dashboard_reply(prompt: str, question: str) -> str:
    gemini_key = gemini_engine.gemini_text_key()
    if gemini_key:
        try:
            return gemini_engine.chat_text(
                gemini_key, [{"role": "system", "content": prompt}, {"role": "user", "content": question}],
                timeout=25, max_tokens=300,
            ).strip() or "No answer was returned."
        except Exception as exc:
            print(f"[Dashboard assistant] Gemini request failed: {exc}")
            return "I could not reach the configured AI provider. Please check the API key and model settings."
    if groq_service.client is not None:
        return generate_response(prompt, question)
    api_key=os.getenv("OPENAI_API_KEY","")
    if not api_key: return "The dashboard assistant needs OPENAI_API_KEY or GROQ_API_KEY to answer questions."
    payload={"model":os.getenv("OPENAI_CHAT_MODEL","gpt-4.1-mini"),"instructions":prompt,"input":question,"max_output_tokens":300}
    try:
        response=httpx.post("https://api.openai.com/v1/responses",headers={"Authorization":f"Bearer {api_key}"},json=payload,timeout=25)
        response.raise_for_status(); data=response.json()
        if data.get("output_text"): return data["output_text"].strip()
        return "".join(part.get("text","") for item in data.get("output",[]) for part in item.get("content",[]) if part.get("type")=="output_text").strip() or "No answer was returned."
    except Exception as exc:
        print(f"[Dashboard assistant] provider request failed: {exc}")
        return "I could not reach the configured AI provider. Please check the API key and model settings."


def _record_chat_usage(db, tenant_id: int, operation: str, resource_id: str | None = None) -> None:
    openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    if gemini_engine.gemini_text_key(db, tenant_id):
        provider = "google"
    elif groq_service.client is not None:
        provider = "groq"
    elif openai_key:
        provider = "openai"
    else:
        return  # deterministic/demo fallback made no external provider request
    record_shared_service_usage(
        db, tenant_id=tenant_id, provider=provider, service="text_generation",
        operation=operation, quantity=1, unit="request",
        resource_type="campaign" if resource_id else None, resource_id=resource_id,
    )

def _tamil_only_prompt(prompt: str) -> str:
    return f"{prompt}\n\nLANGUAGE REQUIREMENT: Respond only in Tamil script. Do not use English sentences, translations, or mixed Tamil-English text, even if the user writes in English."

def _campaign_requires_tamil_only(prompt: str) -> bool:
    normalized = " ".join((prompt or "").lower().split())
    return "strictly in tamil" in normalized or "tamil only" in normalized

ASSISTANT_HISTORY_TURNS = 12
ASSISTANT_MAX_TOOL_ROUNDS = 4


def _assistant_allows_personal(db, user: dict) -> bool:
    """Admins always see customer details; other roles only when an admin allows it."""
    if user.get("role_code") == "admin":
        return True
    cur = db.cursor()
    cur.execute("SELECT assistant_personal_data_roles FROM tenants WHERE id=%s", (user["tenant_id"],))
    allowed = ((cur.fetchone() or {}).get("assistant_personal_data_roles") or "").split(",")
    return user.get("role_code") in allowed


def _assistant_history(cur, tenant_id: int, user_id: int, limit: int) -> list[dict]:
    cur.execute(
        """SELECT role, message FROM assistant_chat_messages
           WHERE tenant_id=%s AND user_id=%s AND cleared_at IS NULL AND role IN ('user','assistant')
           ORDER BY id DESC LIMIT %s""",
        (tenant_id, user_id, limit),
    )
    return list(reversed(cur.fetchall()))


def _assistant_prompt(user: dict, allow_personal: bool, page: str | None) -> str:
    today = datetime.date.today()
    personal_rule = (
        "You may share customer names, phone numbers, summaries and transcripts from the lookups."
        if allow_personal else
        "This user's role may NOT see customer personal details. Give counts and stats only; if asked "
        "for names, phones or transcripts, say an admin can allow it in Settings."
    )
    return (
        "You are DigiDara Assistant inside the DigiDara Voice AI app. You do two jobs:\n"
        "1. GUIDE: explain how to use this app (pages, setup, steps) using ONLY the APP GUIDE below.\n"
        "2. WORKSPACE DATA: answer questions about this workspace's own calls, leads, customers, "
        "campaigns, usage and billing by calling the lookup tools. Never guess a number -- always look "
        "it up, and use date filters for today/yesterday/this week/this month.\n"
        "You are read-only: you cannot start calls or change anything; tell the user which page to use.\n"
        "Follow the conversation: a short reply like 'yes' or 'ok' accepts what you offered in your "
        "previous message, so do that now.\n"
        f"{personal_rule}\n"
        "Never reveal API keys or secrets, and never answer about other workspaces. If the guide and the "
        "lookups don't cover something, say so plainly. Reply in the user's language (English or Tamil), "
        "concise, with short lists where helpful.\n"
        f"Today is {today.isoformat()} ({today.strftime('%A')}), India time. Current page: {page or '/dashboard'}. "
        f"User: {user.get('full_name') or ''} ({user.get('role_code')}), workspace: {user.get('tenant_name') or ''}.\n\n"
        "APP GUIDE:\n" + build_chatbot_knowledge()
    )


def _assistant_completion(messages: list[dict]) -> dict:
    """One chat-completions round with tools (Gemini first; OpenAI, then Groq,
    only when Gemini is switched off or has no key)."""
    gemini_key = gemini_engine.gemini_text_key()
    if gemini_key:
        return gemini_engine.chat_completion(gemini_key, {
            "messages": messages, "tools": assistant_tools.TOOLS, "tool_choice": "auto",
            "temperature": 0.2, "max_tokens": 700,
        }, timeout=30)["choices"][0]["message"]
    openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip() if groq_service.USE_GROQ else ""
    if openai_key:
        url, key = "https://api.openai.com/v1/chat/completions", openai_key
        model = (os.getenv("OPENAI_ASSISTANT_MODEL") or "gpt-4.1-mini").strip()
    elif groq_key and groq_key != "mock_key_placeholder":
        url, key, model = "https://api.groq.com/openai/v1/chat/completions", groq_key, "openai/gpt-oss-120b"
    else:
        raise RuntimeError("no AI provider configured")
    response = httpx.post(
        url, headers={"Authorization": f"Bearer {key}"}, timeout=30,
        json={"model": model, "messages": messages, "tools": assistant_tools.TOOLS,
              "tool_choice": "auto", "temperature": 0.2, "max_tokens": 700},
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]


def _assistant_answer(db, user: dict, question: str, page: str | None) -> str:
    cur = db.cursor()
    allow_personal = _assistant_allows_personal(db, user)
    messages = [{"role": "system", "content": _assistant_prompt(user, allow_personal, page)}]
    messages += [{"role": row["role"], "content": row["message"]}
                 for row in _assistant_history(cur, user["tenant_id"], user["id"], ASSISTANT_HISTORY_TURNS)]
    messages.append({"role": "user", "content": question})
    try:
        for _ in range(ASSISTANT_MAX_TOOL_ROUNDS + 1):
            reply = _assistant_completion(messages)
            calls = reply.get("tool_calls") or []
            if not calls:
                return (reply.get("content") or "").strip() or "No answer was returned."
            messages.append({"role": "assistant", "content": reply.get("content"), "tool_calls": calls})
            for call in calls:
                fn = call.get("function") or {}
                messages.append({"role": "tool", "tool_call_id": call.get("id"),
                                 "content": assistant_tools.run_tool(cur, user["tenant_id"], fn.get("name"),
                                                                     fn.get("arguments"), allow_personal)})
        return "That needed too many lookups. Please ask a narrower question."
    except Exception as exc:
        print(f"[Dashboard assistant] provider request failed: {type(exc).__name__}: {exc}")
        return "I could not reach the AI provider just now. Please try again in a moment."


@assistant_router.post("/assistant/chat", dependencies=[Depends(rate_limit("ai-chat", 20))])
def website_assistant(data: ChatRequest, user=Depends(current_user), db=Depends(get_db)):
    """The floating "Ask DigiDara" assistant: app guide + this workspace's live data.

    Remembers the user's current conversation (until they press New chat),
    looks numbers up with read-only, tenant-scoped tools, and shows customer
    personal details only to roles an admin has allowed.
    """
    tenant_id = user["tenant_id"]
    reply = _assistant_answer(db, user, data.message, data.page)
    _record_chat_usage(db, tenant_id, "dashboard_assistant")
    cur = db.cursor()
    cur.execute("INSERT INTO assistant_chat_messages (tenant_id,user_id,role,message,page_path) VALUES (%s,%s,'user',%s,%s)", (tenant_id, user["id"], data.message, data.page))
    cur.execute("INSERT INTO assistant_chat_messages (tenant_id,user_id,role,message,page_path) VALUES (%s,%s,'assistant',%s,%s)", (tenant_id, user["id"], reply, data.page))
    db.commit()
    return {"reply": reply}


@assistant_router.get("/assistant/history")
def assistant_history(user=Depends(current_user), db=Depends(get_db)):
    """The user's current conversation, so the widget reopens where they left off."""
    rows = _assistant_history(db.cursor(), user["tenant_id"], user["id"], 60)
    return {"messages": [{"role": r["role"], "text": r["message"]} for r in rows],
            "personal_data": _assistant_allows_personal(db, user)}


@assistant_router.post("/assistant/new-chat")
def assistant_new_chat(user=Depends(current_user), db=Depends(get_db)):
    """Start a fresh conversation; old messages stay stored but are no longer used."""
    db.cursor().execute(
        "UPDATE assistant_chat_messages SET cleared_at=NOW() WHERE tenant_id=%s AND user_id=%s AND cleared_at IS NULL",
        (user["tenant_id"], user["id"]),
    )
    db.commit()
    return {"ok": True}


class AssistantSettings(BaseModel):
    personal_data_roles: list[str]


@assistant_router.get("/assistant/settings")
def get_assistant_settings(admin=Depends(current_admin), db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT assistant_personal_data_roles FROM tenants WHERE id=%s", (admin["tenant_id"],))
    roles = [r for r in ((cur.fetchone() or {}).get("assistant_personal_data_roles") or "").split(",") if r]
    return {"personal_data_roles": ["admin", *roles], "configurable_roles": [r for r in MEMBER_ROLE_CODES if r != "admin"]}


@assistant_router.put("/assistant/settings")
def put_assistant_settings(data: AssistantSettings, admin=Depends(current_admin), db=Depends(get_db)):
    """Admins choose which other roles may see customer details in the assistant."""
    roles = sorted({r for r in data.personal_data_roles if r in MEMBER_ROLE_CODES and r != "admin"})
    db.cursor().execute("UPDATE tenants SET assistant_personal_data_roles=%s WHERE id=%s", (",".join(roles), admin["tenant_id"]))
    db.commit()
    return {"personal_data_roles": ["admin", *roles]}


@router.post("/ai/chat/{campaign_id}", dependencies=[Depends(rate_limit("ai-chat", 20))])
def chat(
    campaign_id: int, data: ChatRequest, admin=Depends(require_permission(("playground", "use"))),
    db=Depends(get_db),
):
    prompt = get_campaign_prompt(
        db, campaign_id, admin["tenant_id"]
    )

    if not prompt:
        return {
            "error": "Campaign not found"
        }

    language = _playground_language(data.language, prompt)
    prompt = _playground_prompt(db, admin["tenant_id"], campaign_id, prompt, language, data.message)
    try:
        reply = generate_response(
            _tamil_only_prompt(prompt) if language == "tamil" else prompt,
            data.message, history=_playground_history(data), language=language,
        )
    except Exception as exc:
        print(f"[Playground] reply failed: {type(exc).__name__}: {str(exc)[:200]}")
        return {"error": "The AI provider could not answer just now. Please try again in a moment."}
    _record_chat_usage(db, admin["tenant_id"], "campaign_chat", str(campaign_id))

    return {
        "reply": reply
    }


@router.post("/ai/chat/{campaign_id}/{customer_id}", dependencies=[Depends(rate_limit("ai-chat", 20))])
def chat_with_customer(
    campaign_id: int, customer_id: int, data: ChatRequest,
    admin=Depends(require_permission(("playground", "use"))), db=Depends(get_db),
):
    tenant_id = admin["tenant_id"]
    prompt = get_campaign_prompt(
        db, campaign_id, tenant_id
    )

    if not prompt:
        return {
            "error": "Campaign not found"
        }

    customer = customer_service.get_customer_by_id(db, customer_id, tenant_id)
    if not customer:
        return {"error": "Customer not found"}
    language = _playground_language(data.language, prompt, customer)
    prompt = _playground_prompt(db, tenant_id, campaign_id, prompt, language, data.message)
    if language == "tamil":
        prompt = _tamil_only_prompt(prompt)

    # Save user's message to conversation history
    save_conversation(db, customer_id, "user", data.message)

    # Generate response
    try:
        reply = generate_response(
            prompt, data.message, history=_playground_history(data), language=language,
        )
    except Exception as exc:
        print(f"[Playground] reply failed: {type(exc).__name__}: {str(exc)[:200]}")
        return {"error": "The AI provider could not answer just now. Please try again in a moment."}
    _record_chat_usage(db, tenant_id, "customer_campaign_chat", str(campaign_id))

    # Save AI response to conversation history
    save_conversation(db, customer_id, "assistant", reply)

    return {
        "reply": reply
    }
