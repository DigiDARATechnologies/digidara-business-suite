"""Aggregated numbers for the dashboard Overview and Billing pages.

Everything is filtered by the authenticated user's tenant_id. Times are UTC;
the per-day series is zero-filled so charts always get one point per day.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from billing_plans import TRIAL_PLAN_TOKENS
import billing_service
from database import get_db
from models import Agent, Conversation, Lead, Message, Tenant, TokenUsage

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

STAGES = ["New", "Contacted", "Qualified", "Won", "Lost"]
SCORES = ["Hot", "Warm", "Cold"]
CHANNELS = ["website", "whatsapp", "messenger", "instagram"]


class DayPoint(BaseModel):
    date: str
    tokens: int
    conversations: int
    leads: int


class AgentStats(BaseModel):
    agent_id: str
    agent_name: str
    channel: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    ai_replies: int
    conversations: int
    messages: int
    leads: int


class CountItem(BaseModel):
    key: str
    count: int


class RecentLead(BaseModel):
    id: str
    name: str | None
    channel: str
    stage: str
    lead_score: str | None
    created_at: str


class OverviewOut(BaseModel):
    days: int
    balance_tokens: int
    trial_tokens: int
    tokens_used: int
    tokens_used_prev: int
    input_tokens: int
    output_tokens: int
    ai_replies: int
    conversations: int
    conversations_prev: int
    messages: int
    leads: int
    leads_prev: int
    hot_leads: int
    won_leads: int
    conversion_rate: float
    avg_tokens_per_reply: int
    # Rough days of credit left at the period's average daily burn; null when
    # there was no usage to extrapolate from.
    unlimited: bool = False
    days_of_credit_left: int | None
    series: list[DayPoint]
    agents: list[AgentStats]
    leads_by_stage: list[CountItem]
    leads_by_score: list[CountItem]
    conversations_by_channel: list[CountItem]
    recent_leads: list[RecentLead]


def _day_key(value) -> str:
    # func.date() yields a date on MySQL and a string on SQLite.
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _count(db: Session, model, tenant_id: str, since: datetime, until: datetime | None = None) -> int:
    q = select(func.count()).select_from(model).where(model.tenant_id == tenant_id, model.created_at >= since)
    if until is not None:
        q = q.where(model.created_at < until)
    return int(db.scalar(q) or 0)


def _tokens(db: Session, tenant_id: str, since: datetime, until: datetime | None = None) -> int:
    q = select(func.coalesce(func.sum(TokenUsage.input_tokens + TokenUsage.output_tokens), 0)).where(
        TokenUsage.tenant_id == tenant_id, TokenUsage.created_at >= since
    )
    if until is not None:
        q = q.where(TokenUsage.created_at < until)
    return int(db.scalar(q) or 0)


@router.get("/overview", response_model=OverviewOut)
def overview(
    days: int = Query(30, ge=1, le=365),
    user: AuthenticatedUser = Depends(current_user),
    db: Session = Depends(get_db),
) -> OverviewOut:
    tid = user.tenant_id
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    since = today - timedelta(days=days - 1)
    prev_since = since - timedelta(days=days)

    reply_state = billing_service.token_status(db, tid)
    balance = reply_state["left"] or 0  # tokens left this month (plan + packs)

    tokens_used = _tokens(db, tid, since)
    in_out = db.execute(
        select(
            func.coalesce(func.sum(TokenUsage.input_tokens), 0),
            func.coalesce(func.sum(TokenUsage.output_tokens), 0),
            func.count(),
        ).where(TokenUsage.tenant_id == tid, TokenUsage.created_at >= since)
    ).one()
    replies_in_range = int(db.scalar(
        select(func.count()).select_from(TokenUsage).where(
            TokenUsage.tenant_id == tid, TokenUsage.created_at >= since, TokenUsage.is_reply.is_(True))
    ) or 0)
    input_tokens, output_tokens = int(in_out[0]), int(in_out[1])
    ai_replies = replies_in_range

    conversations = _count(db, Conversation, tid, since)
    leads_total = _count(db, Lead, tid, since)
    messages = _count(db, Message, tid, since)

    # ---- per-day series
    def per_day(model, value):
        rows = db.execute(
            select(func.date(model.created_at), value)
            .where(model.tenant_id == tid, model.created_at >= since)
            .group_by(func.date(model.created_at))
        ).all()
        return {_day_key(d): int(v or 0) for d, v in rows}

    tok_by_day = per_day(TokenUsage, func.sum(TokenUsage.input_tokens + TokenUsage.output_tokens))
    conv_by_day = per_day(Conversation, func.count())
    lead_by_day = per_day(Lead, func.count())
    series = []
    for i in range(days):
        key = (since + timedelta(days=i)).date().isoformat()
        series.append(
            DayPoint(
                date=key,
                tokens=tok_by_day.get(key, 0),
                conversations=conv_by_day.get(key, 0),
                leads=lead_by_day.get(key, 0),
            )
        )

    # ---- per-agent
    agents = list(db.scalars(select(Agent).where(Agent.tenant_id == tid).order_by(Agent.name.asc())))

    def by_agent(stmt):
        return {row[0]: row[1:] for row in db.execute(stmt).all()}

    usage_rows = by_agent(
        select(
            TokenUsage.agent_id,
            func.coalesce(func.sum(TokenUsage.input_tokens), 0),
            func.coalesce(func.sum(TokenUsage.output_tokens), 0),
            func.count(),
        )
        .where(TokenUsage.tenant_id == tid, TokenUsage.created_at >= since)
        .group_by(TokenUsage.agent_id)
    )
    conv_rows = by_agent(
        select(Conversation.agent_id, func.count())
        .where(Conversation.tenant_id == tid, Conversation.created_at >= since)
        .group_by(Conversation.agent_id)
    )
    msg_rows = by_agent(
        select(Conversation.agent_id, func.count(Message.id))
        .join(Message, Message.conversation_id == Conversation.id)
        .where(Message.tenant_id == tid, Conversation.tenant_id == tid, Message.created_at >= since)
        .group_by(Conversation.agent_id)
    )
    lead_rows = by_agent(
        select(Conversation.agent_id, func.count(Lead.id))
        .join(Lead, Lead.conversation_id == Conversation.id)
        .where(Lead.tenant_id == tid, Conversation.tenant_id == tid, Lead.created_at >= since)
        .group_by(Conversation.agent_id)
    )
    agent_stats = []
    for a in agents:
        u = usage_rows.get(a.id, (0, 0, 0))
        agent_stats.append(
            AgentStats(
                agent_id=a.id,
                agent_name=a.name,
                channel=a.channel,
                input_tokens=int(u[0]),
                output_tokens=int(u[1]),
                total_tokens=int(u[0]) + int(u[1]),
                ai_replies=int(u[2]),
                conversations=int(conv_rows.get(a.id, (0,))[0]),
                messages=int(msg_rows.get(a.id, (0,))[0]),
                leads=int(lead_rows.get(a.id, (0,))[0]),
            )
        )

    # ---- lead breakdowns (all-time pipeline snapshot, not period-limited)
    stage_counts = dict(
        db.execute(select(Lead.stage, func.count()).where(Lead.tenant_id == tid).group_by(Lead.stage)).all()
    )
    score_counts = dict(
        db.execute(
            select(Lead.lead_score, func.count()).where(Lead.tenant_id == tid, Lead.lead_score.is_not(None)).group_by(Lead.lead_score)
        ).all()
    )
    channel_counts = dict(
        db.execute(
            select(Conversation.channel, func.count())
            .where(Conversation.tenant_id == tid, Conversation.created_at >= since)
            .group_by(Conversation.channel)
        ).all()
    )
    all_leads = sum(int(v) for v in stage_counts.values())
    won = int(stage_counts.get("Won", 0))

    recent = db.scalars(select(Lead).where(Lead.tenant_id == tid).order_by(Lead.created_at.desc()).limit(5))

    daily_burn = tokens_used / days if tokens_used else 0  # tokens per day
    return OverviewOut(
        days=days,
        balance_tokens=balance,
        unlimited=reply_state["unlimited"],
        trial_tokens=TRIAL_PLAN_TOKENS,
        tokens_used=tokens_used,
        tokens_used_prev=_tokens(db, tid, prev_since, since),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        ai_replies=ai_replies,
        conversations=conversations,
        conversations_prev=_count(db, Conversation, tid, prev_since, since),
        messages=messages,
        leads=leads_total,
        leads_prev=_count(db, Lead, tid, prev_since, since),
        hot_leads=int(score_counts.get("Hot", 0)),
        won_leads=won,
        conversion_rate=round(won / all_leads * 100, 1) if all_leads else 0.0,
        avg_tokens_per_reply=round(tokens_used / ai_replies) if ai_replies else 0,
        days_of_credit_left=None if reply_state["unlimited"] else (int(balance // daily_burn) if daily_burn and balance > 0 else (0 if daily_burn else None)),
        series=series,
        agents=agent_stats,
        leads_by_stage=[CountItem(key=s, count=int(stage_counts.get(s, 0))) for s in STAGES],
        leads_by_score=[CountItem(key=s, count=int(score_counts.get(s, 0))) for s in SCORES],
        conversations_by_channel=[CountItem(key=c, count=int(channel_counts.get(c, 0))) for c in CHANNELS],
        recent_leads=[
            RecentLead(
                id=l.id, name=l.name, channel=l.channel, stage=l.stage, lead_score=l.lead_score,
                created_at=l.created_at.isoformat(),
            )
            for l in recent
        ],
    )
