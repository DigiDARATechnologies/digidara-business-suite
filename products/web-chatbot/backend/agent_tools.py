"""The two tools the chat model can call, and their server-side execution.

* save_lead(name, email, phone, interest, intent_score, notes)
* request_human_agent(reason)

Both run on the server with the tenant resolved from the conversation (never
from model output). In a dashboard "Test chat" they are SIMULATED (dry_run):
the result is reported but nothing is written and nobody is emailed.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from sqlalchemy.orm import Session

from ai_client import ToolCall
from handoff import notify_handoff
from lead_service import apply_lead_details, get_or_create_lead
from models import Agent, Conversation, Lead, Tenant

logger = logging.getLogger("digidara.tools")

TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "save_lead",
            "description": (
                "Save or update this visitor's contact details and buying intent. Call it as soon as you "
                "have a way to reach them (name plus phone or email) or they clearly want to proceed, and "
                "again when you learn more. Only pass details the visitor actually gave you."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "The visitor's name."},
                    "email": {"type": "string", "description": "Email address, exactly as given."},
                    "phone": {"type": "string", "description": "Phone number, exactly as given."},
                    "interest": {"type": "string", "description": "What they want, e.g. 'Maldives honeymoon, 2 adults, December'."},
                    "intent_score": {"type": "string", "enum": ["Hot", "Warm", "Cold"], "description": "Hot = ready to buy/book; Warm = interested; Cold = browsing."},
                    "notes": {"type": "string", "description": "One short sentence of useful context for the sales team."},
                },
                "required": ["intent_score"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "request_human_agent",
            "description": (
                "Flag this conversation for a human on the business's team: the visitor asks for a person or "
                "a call back, has a complaint or a refund/cancellation to handle, is ready to book or pay, or "
                "you cannot help. After calling it, tell the visitor in your own words that the team will help."
            ),
            "parameters": {
                "type": "object",
                "properties": {"reason": {"type": "string", "description": "Why a human is needed, in one short sentence."}},
                "required": ["reason"],
            },
        },
    },
]


@dataclass
class ToolContext:
    db: Session
    agent: Agent
    tenant: Tenant
    conversation: Conversation
    lead: Lead | None
    channel: str
    last_visitor_message: str = ""
    dry_run: bool = False
    # Work to do after the transaction commits (e.g. sending the owner an email).
    after_commit: list[Callable[[], None]] = field(default_factory=list)


def execute_tool(ctx: ToolContext, call: ToolCall) -> dict:
    try:
        if call.name == "save_lead":
            return _save_lead(ctx, call.arguments)
        if call.name == "request_human_agent":
            return _request_human(ctx, call.arguments)
        return {"error": f"unknown tool {call.name}"}
    except Exception as exc:  # noqa: BLE001 -- a tool failure must not abort the reply
        logger.exception("Tool %s failed for conversation %s", call.name, ctx.conversation.id)
        return {"error": str(exc)[:200]}


def _save_lead(ctx: ToolContext, args: dict) -> dict:
    if ctx.dry_run:
        return {"ok": True, "simulated": True, "would_save": {k: v for k, v in args.items() if v}}
    lead = ctx.lead or get_or_create_lead(ctx.db, ctx.tenant.id, ctx.conversation, ctx.channel)
    ctx.lead = lead
    result = apply_lead_details(
        ctx.db,
        ctx.tenant,
        lead,
        name=args.get("name"),
        email=args.get("email"),
        phone=args.get("phone"),
        interest=args.get("interest"),
        intent_score=args.get("intent_score"),
        notes=args.get("notes"),
    )
    return {"ok": not result["rejected"], **result}


def _request_human(ctx: ToolContext, args: dict) -> dict:
    reason = str(args.get("reason") or "A human was requested").strip()[:500]
    if ctx.dry_run:
        return {"ok": True, "simulated": True, "flagged": True, "reason": reason}
    first_time = ctx.conversation.handoff_requested_at is None
    ctx.conversation.handoff_requested_at = datetime.now(timezone.utc).replace(tzinfo=None)
    ctx.conversation.handoff_reason = reason
    lead = ctx.lead or get_or_create_lead(ctx.db, ctx.tenant.id, ctx.conversation, ctx.channel)
    ctx.lead = lead
    paused = ctx.channel in ("messenger", "instagram")
    if paused:
        # Same behaviour as before: the AI stops answering this conversation
        # until the owner takes over (Contacted is the durable flag).
        lead.stage = "Contacted"
    if first_time:
        db, tenant_id, agent_name, channel, message = ctx.db, ctx.tenant.id, ctx.agent.name, ctx.channel, ctx.last_visitor_message
        ctx.after_commit.append(
            lambda: notify_handoff(db, tenant_id=tenant_id, agent_name=agent_name, channel=channel, visitor_message=message, reason=reason)
        )
    return {"ok": True, "flagged": True, "ai_paused": paused}
