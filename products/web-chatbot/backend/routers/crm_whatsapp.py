"""Read-only, signed WhatsApp inbox access for an explicitly linked CRM."""
import hashlib
import hmac
import json
import os
import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database import get_db
from models import Conversation, Lead, Message, WhatsAppConnection

router = APIRouter()
SIGNATURE_CONTEXT = b"whatsapp-inbox.v1\n"


def verify_request(raw, headers):
    key = os.getenv("CRM_INTEGRATION_API_KEY", "").strip()
    secret = os.getenv("CRM_INTEGRATION_SIGNING_SECRET", "").strip()
    stamp = headers.get("X-CRM-Timestamp", "")
    try:
        timely = abs(int(time.time()) - int(stamp)) <= 60
    except (ValueError, TypeError):
        timely = False
    expected = hmac.new(secret.encode(), SIGNATURE_CONTEXT + stamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    if not (key and secret and timely and hmac.compare_digest(headers.get("X-CRM-API-Key", "").encode(), key.encode())
            and hmac.compare_digest(headers.get("X-CRM-Signature", "").encode(), expected.encode())):
        raise HTTPException(401, "Invalid inbox credentials")


def read_inbox(db, body):
    tenant = str(body.get("tenant_id") or "")
    phone_id = str(body.get("phone_number_id") or "")
    if not tenant or len(tenant) > 64 or not re.fullmatch(r"[0-9]{1,64}", phone_id):
        raise HTTPException(422, "Workspace and WhatsApp number are required")
    connection = db.scalar(select(WhatsAppConnection).where(
        WhatsAppConnection.tenant_id == tenant, WhatsAppConnection.phone_number_id == phone_id))
    if connection is None:
        raise HTTPException(409, "The linked workspaces do not share this WhatsApp number")
    base = (select(Conversation).where(Conversation.tenant_id == tenant,
        Conversation.agent_id == connection.agent_id, Conversation.channel == "whatsapp"))
    try:
        offset = int(body.get("offset", 0))
    except (ValueError, TypeError):
        raise HTTPException(422, "Invalid page")
    if not 0 <= offset <= 100000:
        raise HTTPException(422, "Invalid page")
    visitor = body.get("phone")
    if visitor is not None:
        visitor = str(visitor).lstrip("+")
        if not re.fullmatch(r"[0-9]{5,20}", visitor):
            raise HTTPException(422, "Invalid phone")
        conversations = db.scalars(base.where(Conversation.visitor_id.in_([visitor, "+" + visitor]))).all()
        ids = [c.id for c in conversations]
        messages = db.scalars(select(Message).where(Message.tenant_id == tenant,
            Message.conversation_id.in_(ids)).order_by(Message.created_at.desc(), Message.id.desc())
            .offset(offset).limit(501)).all() if ids else []
        more = len(messages) > 500
        page = list(reversed(messages[:500]))
        return {"phone": visitor, "messages": [serialize(m) for m in page], "summaries": [],
                "total_days": len({m.created_at.date() for m in page}),
                "next_offset": offset + 500 if more else None, "source": "automation"}
    latest = (select(Message.conversation_id, func.max(Message.created_at).label("updated"))
              .where(Message.tenant_id == tenant).group_by(Message.conversation_id).subquery())
    conversations = db.scalars(base.join(latest, latest.c.conversation_id == Conversation.id)
        .order_by(latest.c.updated.desc(), Conversation.id).offset(offset).limit(101)).all()
    more = len(conversations) > 100
    items = []
    for conversation in conversations[:100]:
        last = db.scalar(select(Message).where(Message.tenant_id == tenant,
            Message.conversation_id == conversation.id).order_by(Message.created_at.desc(), Message.id.desc()).limit(1))
        lead = db.scalar(select(Lead).where(Lead.tenant_id == tenant, Lead.conversation_id == conversation.id))
        items.append({"phone": conversation.visitor_id, "name": lead.name if lead else None,
                      "updated_at": last.created_at.isoformat() + "Z" if last else None,
                      "chat_date": last.created_at.date().isoformat() if last else None,
                      "message_count": db.scalar(select(func.count(Message.id)).where(Message.tenant_id == tenant,
                          Message.conversation_id == conversation.id)),
                      "last_message": serialize(last) if last else None, "source": "automation"})
    return {"items": items, "total": len(items), "next_offset": offset + 100 if more else None,
            "source": "automation", "read_only": True}


def serialize(message):
    return {"id": message.id, "role": "user" if message.sender == "visitor" else "bot",
            "text": message.text, "time": message.created_at.strftime("%H:%M"),
            "chat_date": message.created_at.date().isoformat(),
            "created_at": message.created_at.isoformat() + "Z",
            "author": "customer" if message.sender == "visitor" else ("human" if message.sent_by_user_id else "ai")}


@router.post("/internal/crm/whatsapp-inbox")
async def inbox(request: Request, db: Session = Depends(get_db)):
    raw = await request.body()
    if len(raw) > 4096:
        raise HTTPException(413, "Request too large")
    verify_request(raw, request.headers)
    try:
        body = json.loads(raw)
    except (ValueError, TypeError):
        raise HTTPException(400, "Invalid request")
    if not isinstance(body, dict):
        raise HTTPException(400, "Invalid request")
    return JSONResponse(await run_in_threadpool(read_inbox, db, body), headers={"Cache-Control": "no-store"})
