from fastapi import APIRouter, Depends
import os
import re
import httpx
from pydantic import BaseModel

from app.services.groq_service import generate_response
from app.services.campaign_service import get_campaign_prompt
from app.services.conversation_service import save_conversation
from app.database.db import get_db
from app.api.auth import current_admin
from app.services import customer_service
from app.services.chatbot_knowledge import build_chatbot_knowledge
from app.api.request_limits import rate_limit
from app.services.shared_usage_service import record_shared_service_usage

router = APIRouter(tags=["AI"], dependencies=[Depends(current_admin)])

class ChatRequest(BaseModel):
    message: str
    page: str | None = None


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
    if os.getenv("GROQ_API_KEY"):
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
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    if groq_key and groq_key != "mock_key_placeholder":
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

@router.post("/assistant/chat", dependencies=[Depends(rate_limit("ai-chat", 20))])
def website_assistant(data: ChatRequest, admin=Depends(current_admin), db=Depends(get_db)):
    """Ground the floating dashboard assistant in live aggregate data + RAG.

    It intentionally excludes phone numbers, emails and transcript bodies.
    """
    cur=db.cursor()
    tenant_id = admin["tenant_id"]
    if _is_hot_lead_count_question(data.message):
        hot_leads = _hot_lead_count(cur, tenant_id)
        reply = f"You currently have {hot_leads} Hot Lead{'s' if hot_leads != 1 else ''}."
        cur.execute("INSERT INTO assistant_chat_messages (tenant_id,user_id,role,message,page_path) VALUES (%s,%s,'user',%s,%s)",(tenant_id,admin["id"],data.message,data.page))
        cur.execute("INSERT INTO assistant_chat_messages (tenant_id,user_id,role,message,page_path) VALUES (%s,%s,'assistant',%s,%s)",(tenant_id,admin["id"],reply,data.page)); db.commit()
        return {"reply":reply}
    cur.execute("SELECT COUNT(*) customers FROM customers WHERE tenant_id=%s AND deleted_at IS NULL", (tenant_id,))
    customers=(cur.fetchone() or {}).get("customers",0)
    cur.execute("SELECT COUNT(*) campaigns FROM campaigns WHERE tenant_id=%s", (tenant_id,))
    campaigns=(cur.fetchone() or {}).get("campaigns",0)
    cur.execute("""SELECT COUNT(*) calls,
      SUM(CASE WHEN qualification IN ('hot','warm','qualified') THEN 1 ELSE 0 END) qualified,
      AVG(NULLIF(avg_response_latency_ms,0)) latency,
      SUM(CASE WHEN LOWER(language)='tamil' THEN 1 ELSE 0 END) tamil,
      SUM(CASE WHEN LOWER(language)='english' THEN 1 ELSE 0 END) english
      FROM call_logs WHERE tenant_id=%s""", (tenant_id,))
    calls=cur.fetchone() or {}
    cur.execute("SELECT campaign_name FROM campaigns WHERE tenant_id=%s ORDER BY id DESC LIMIT 20", (tenant_id,))
    campaign_rows=cur.fetchall()
    live_context={"customers":customers,"campaigns":campaigns,"calls":calls.get("calls") or 0,
      "qualified_leads":calls.get("qualified") or 0,"average_latency_ms":round(float(calls.get("latency") or 0)),
      "english_calls":calls.get("english") or 0,"tamil_calls":calls.get("tamil") or 0,
      "campaign_list":campaign_rows,"current_page":data.page or "dashboard"}
    prompt=("You are the DigiDara dashboard assistant. You answer two kinds of questions only: "
      "(1) how to use this DigiDara application — creating customers/campaigns/calling numbers, "
      "running bulk calling, reading leads/analytics, etc. — using ONLY the CHATBOT KNOWLEDGE below, "
      "and (2) this tenant's own live usage numbers, using ONLY the LIVE DASHBOARD DATA below. "
      "Never answer questions about a business's own products, courses, pricing or customers — that is "
      "not this widget's job. Never expose secrets or personal customer data. If the chatbot knowledge and "
      "live data don't cover the question, say so clearly instead of guessing. Keep replies concise."
      "\n\nCHATBOT KNOWLEDGE:\n"+build_chatbot_knowledge()+"\n\nLIVE DASHBOARD DATA:\n"+str(live_context))
    reply=_dashboard_reply(prompt,data.message)
    _record_chat_usage(db, tenant_id, "dashboard_assistant")
    cur.execute("INSERT INTO assistant_chat_messages (tenant_id,user_id,role,message,page_path) VALUES (%s,%s,'user',%s,%s)",(tenant_id,admin["id"],data.message,data.page))
    cur.execute("INSERT INTO assistant_chat_messages (tenant_id,user_id,role,message,page_path) VALUES (%s,%s,'assistant',%s,%s)",(tenant_id,admin["id"],reply,data.page)); db.commit()
    return {"reply":reply}


@router.post("/ai/chat/{campaign_id}", dependencies=[Depends(rate_limit("ai-chat", 20))])
def chat(
    campaign_id: int, data: ChatRequest, admin=Depends(current_admin),
    db=Depends(get_db),
):
    prompt = get_campaign_prompt(
        db, campaign_id, admin["tenant_id"]
    )

    if not prompt:
        return {
            "error": "Campaign not found"
        }

    reply = generate_response(
        _tamil_only_prompt(prompt) if _campaign_requires_tamil_only(prompt) else prompt,
        data.message
    )
    _record_chat_usage(db, admin["tenant_id"], "campaign_chat", str(campaign_id))

    return {
        "reply": reply
    }


@router.post("/ai/chat/{campaign_id}/{customer_id}", dependencies=[Depends(rate_limit("ai-chat", 20))])
def chat_with_customer(
    campaign_id: int, customer_id: int, data: ChatRequest,
    admin=Depends(current_admin), db=Depends(get_db),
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
    if (customer.get("language") or "").strip().lower() == "tamil" or _campaign_requires_tamil_only(prompt):
        prompt = _tamil_only_prompt(prompt)

    # Save user's message to conversation history
    save_conversation(db, customer_id, "user", data.message)

    # Generate response
    reply = generate_response(
        prompt,
        data.message
    )
    _record_chat_usage(db, tenant_id, "customer_campaign_chat", str(campaign_id))

    # Save AI response to conversation history
    save_conversation(db, customer_id, "assistant", reply)

    return {
        "reply": reply
    }
