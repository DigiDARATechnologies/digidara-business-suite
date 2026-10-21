"""Platform-admin API: OTP verification plus the cross-tenant SaaS console data.

Sign-in starts at POST /api/auth/login (see routers/auth.py); everything except
/verify-otp requires the admin token that /verify-otp issues. These endpoints
read across tenants on purpose -- they are the only ones that do -- and never
return secrets (access tokens, credentials, password hashes).
"""
import os
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

import ai_client
from admin_auth import admin_email, require_admin, verify_challenge
from billing_plans import PACKS
from database import get_db
from models import (
    Agent, BillingTransaction, Conversation, CrmOutboxEvent, InstagramConnection, KnowledgeSource, Lead,
    MessengerConnection, Message, ProcessedWebhookEvent, Tenant, TokenUsage, User, WhatsAppConnection,
)
from rate_limit import enforce_admin_otp_limits

router = APIRouter(prefix="/api/admin", tags=["admin"])

_STARTED_AT = time.time()
CHANNELS = ("website", "whatsapp", "messenger", "instagram")
ACTIVE_WINDOW_DAYS = 7
LOW_CREDIT_TOKENS = 10_000


class VerifyOtpRequest(BaseModel):
    challenge_id: str = Field(min_length=10, max_length=100)
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class AdminSession(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str
    role: str = "admin"


@router.post("/verify-otp", response_model=AdminSession)
def verify_otp(body: VerifyOtpRequest, request: Request) -> AdminSession:
    enforce_admin_otp_limits(request)
    token = verify_challenge(body.challenge_id, body.otp)
    return AdminSession(access_token=token, email=admin_email())


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def _now() -> datetime:
    """Naive UTC, like every created_at column."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _days(n: int) -> list[str]:
    today = _now().date()
    return [(today - timedelta(days=i)).isoformat() for i in range(n - 1, -1, -1)]


def _daily(db: Session, date_col, since: datetime, value=None, *where) -> dict[str, int]:
    """{ 'YYYY-MM-DD': count-or-sum } for rows at/after `since`."""
    day = func.date(date_col)
    measure = func.count() if value is None else func.coalesce(func.sum(value), 0)
    rows = db.execute(select(day, measure).where(date_col >= since, *where).group_by(day)).all()
    return {str(d): int(v or 0) for d, v in rows}


def _series(days: list[str], **columns: dict[str, int]) -> list[dict]:
    return [{"date": d, **{name: col.get(d, 0) for name, col in columns.items()}} for d in days]


def _count(db: Session, model, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where)) or 0


def _sum(db: Session, expr, *where) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(expr), 0)).where(*where)) or 0)


def _group(db: Session, col, *where) -> list[dict]:
    rows = db.execute(select(col, func.count()).where(*where).group_by(col).order_by(func.count().desc())).all()
    return [{"key": k or "Unscored", "count": int(c)} for k, c in rows]


TOKENS = TokenUsage.input_tokens + TokenUsage.output_tokens
PAID = BillingTransaction.status == "paid"


def _tenant_name_map(db: Session) -> dict[str, str]:
    return dict(db.execute(select(Tenant.id, Tenant.name)).all())


def _connections(db: Session, tenant_id: str | None = None) -> list[dict]:
    """Connected channel accounts. Labels only -- never the stored access tokens."""
    out: list[dict] = []
    specs = (
        ("whatsapp", WhatsAppConnection, lambda c: c.display_phone_number or c.phone_number_id),
        ("messenger", MessengerConnection, lambda c: c.page_name or c.page_id),
        ("instagram", InstagramConnection, lambda c: ("@" + c.ig_username) if c.ig_username else c.ig_account_id),
    )
    for channel, model, label in specs:
        query = select(model)
        if tenant_id:
            query = query.where(model.tenant_id == tenant_id)
        for c in db.scalars(query):
            out.append({
                "channel": channel, "tenant_id": c.tenant_id, "agent_id": c.agent_id,
                "label": label(c), "connected_at": _iso(c.connected_at),
            })
    return out


# --------------------------------------------------------------------------
# overview
# --------------------------------------------------------------------------

@router.get("/overview")
def overview(
    days: int = Query(30, ge=7, le=90), _admin: str = Depends(require_admin), db: Session = Depends(get_db)
) -> dict:
    now = _now()
    since, prev_since = now - timedelta(days=days), now - timedelta(days=2 * days)
    day_list = _days(days)

    def period(model, col, *where) -> tuple[int, int]:
        return (
            _count(db, model, col >= since, *where),
            _count(db, model, col >= prev_since, col < since, *where),
        )

    signups, signups_prev = period(Tenant, Tenant.created_at)
    convs, convs_prev = period(Conversation, Conversation.created_at, Conversation.channel != "test")
    leads, leads_prev = period(Lead, Lead.created_at)
    tokens = _sum(db, TOKENS, TokenUsage.created_at >= since)
    tokens_prev = _sum(db, TOKENS, TokenUsage.created_at >= prev_since, TokenUsage.created_at < since)
    revenue = _sum(db, BillingTransaction.amount_paise, PAID, BillingTransaction.paid_at >= since)
    revenue_prev = _sum(
        db, BillingTransaction.amount_paise, PAID, BillingTransaction.paid_at >= prev_since, BillingTransaction.paid_at < since
    )

    active_since = now - timedelta(days=ACTIVE_WINDOW_DAYS)
    active_customers = db.scalar(
        select(func.count(func.distinct(Conversation.tenant_id))).where(
            Conversation.created_at >= active_since, Conversation.channel != "test"
        )
    ) or 0
    paying_customers = db.scalar(select(func.count(func.distinct(BillingTransaction.tenant_id))).where(PAID)) or 0
    total_customers = _count(db, Tenant)

    def tenants_with(model, *where) -> int:
        return db.scalar(select(func.count(func.distinct(model.tenant_id))).where(*where)) or 0

    # How far sign-ups get, all time: each step counts businesses (not events) that reached it.
    funnel = [
        {"key": "signed_up", "label": "Signed up", "count": total_customers},
        {"key": "agent", "label": "Created an agent", "count": tenants_with(Agent)},
        {"key": "set_up", "label": "Finished setup", "count": tenants_with(Agent, Agent.setup_completed.is_(True))},
        {"key": "chatting", "label": "Had a customer chat", "count": tenants_with(Conversation, Conversation.channel != "test")},
        {"key": "leads", "label": "Captured a lead", "count": tenants_with(Lead)},
        {"key": "paid", "label": "Paid", "count": paying_customers},
    ]

    # Top customers by AI usage in the period.
    names = _tenant_name_map(db)
    top_rows = db.execute(
        select(TokenUsage.tenant_id, func.sum(TOKENS)).where(TokenUsage.created_at >= since)
        .group_by(TokenUsage.tenant_id).order_by(func.sum(TOKENS).desc()).limit(6)
    ).all()
    owners = {}
    for tenant_id, email in db.execute(select(User.tenant_id, User.email).order_by(User.email)).all():
        owners.setdefault(tenant_id, email)
    recent = db.scalars(select(Tenant).order_by(Tenant.created_at.desc()).limit(6)).all()

    return {
        "days": days,
        "customers": {"total": total_customers, "new": signups, "new_prev": signups_prev,
                      "active_7d": active_customers, "paying": paying_customers,
                      "low_credit": _count(db, Tenant, Tenant.token_balance < LOW_CREDIT_TOKENS),
                      "out_of_credit": _count(db, Tenant, Tenant.token_balance <= 0)},
        "funnel": funnel,
        "users": _count(db, User),
        "agents": {"total": _count(db, Agent), "set_up": _count(db, Agent, Agent.setup_completed.is_(True))},
        "conversations": {"count": convs, "prev": convs_prev},
        "messages": _count(db, Message, Message.created_at >= since),
        "leads": {"count": leads, "prev": leads_prev, "hot": _count(db, Lead, Lead.created_at >= since, Lead.lead_score == "Hot"),
                  "won": _count(db, Lead, Lead.created_at >= since, Lead.stage == "Won")},
        "tokens": {"used": tokens, "prev": tokens_prev},
        "revenue_paise": {"period": revenue, "prev": revenue_prev, "total": _sum(db, BillingTransaction.amount_paise, PAID)},
        "series": _series(
            day_list,
            signups=_daily(db, Tenant.created_at, since),
            conversations=_daily(db, Conversation.created_at, since, None, Conversation.channel != "test"),
            leads=_daily(db, Lead.created_at, since),
            tokens=_daily(db, TokenUsage.created_at, since, TOKENS),
            revenue_paise=_daily(db, BillingTransaction.paid_at, since, BillingTransaction.amount_paise, PAID),
        ),
        "customers_by_plan": _group(db, Tenant.plan),
        "agents_by_channel": _group(db, Agent.channel),
        "conversations_by_channel": _group(db, Conversation.channel, Conversation.created_at >= since),
        "leads_by_score": _group(db, Lead.lead_score, Lead.created_at >= since),
        "leads_by_stage": _group(db, Lead.stage, Lead.created_at >= since),
        "top_customers": [
            {"id": tid, "name": names.get(tid, "—"), "owner_email": owners.get(tid), "tokens": int(tok or 0)} for tid, tok in top_rows
        ],
        "recent_signups": [
            {"id": t.id, "name": t.name, "owner_email": owners.get(t.id), "plan": t.plan, "created_at": _iso(t.created_at)} for t in recent
        ],
    }


# --------------------------------------------------------------------------
# customers
# --------------------------------------------------------------------------

def _customer_status(conversations: int, last_active: datetime | None, balance: int, now: datetime) -> str:
    if balance <= 0:
        return "out_of_credit"
    if conversations == 0:
        return "new"
    if last_active and last_active >= now - timedelta(days=ACTIVE_WINDOW_DAYS):
        return "active"
    return "inactive"


@router.get("/customers")
def customers(_admin: str = Depends(require_admin), db: Session = Depends(get_db)) -> list[dict]:
    now = _now()
    agent_counts = dict(db.execute(select(Agent.tenant_id, func.count()).group_by(Agent.tenant_id)).all())
    lead_counts = dict(db.execute(select(Lead.tenant_id, func.count()).group_by(Lead.tenant_id)).all())
    conv_counts = dict(db.execute(
        select(Conversation.tenant_id, func.count()).where(Conversation.channel != "test").group_by(Conversation.tenant_id)
    ).all())
    token_totals = dict(db.execute(select(TokenUsage.tenant_id, func.sum(TOKENS)).group_by(TokenUsage.tenant_id)).all())
    revenue = dict(db.execute(
        select(BillingTransaction.tenant_id, func.sum(BillingTransaction.amount_paise)).where(PAID).group_by(BillingTransaction.tenant_id)
    ).all())
    last_active = dict(db.execute(select(Message.tenant_id, func.max(Message.created_at)).group_by(Message.tenant_id)).all())
    owners = {}
    for tenant_id, email in db.execute(select(User.tenant_id, User.email).order_by(User.email)).all():
        owners.setdefault(tenant_id, email)
    channels: dict[str, list[str]] = {}
    for c in _connections(db):
        channels.setdefault(c["tenant_id"], []).append(c["channel"])
    for tenant_id, channel in db.execute(select(Agent.tenant_id, Agent.channel).where(Agent.channel == "website")).all():
        channels.setdefault(tenant_id, []).append(channel)

    rows = []
    for t in db.scalars(select(Tenant).order_by(Tenant.created_at.desc())):
        la = last_active.get(t.id)
        rows.append({
            "id": t.id, "name": t.name, "owner_email": owners.get(t.id), "plan": t.plan, "token_balance": t.token_balance,
            "agents": agent_counts.get(t.id, 0), "conversations": conv_counts.get(t.id, 0), "leads": lead_counts.get(t.id, 0),
            "tokens_used": int(token_totals.get(t.id) or 0), "revenue_paise": int(revenue.get(t.id) or 0),
            "channels": sorted(set(channels.get(t.id, []))), "last_active": _iso(la), "created_at": _iso(t.created_at),
            "status": _customer_status(conv_counts.get(t.id, 0), la, t.token_balance, now),
        })
    return rows


@router.get("/customers/{tenant_id}")
def customer_detail(tenant_id: str, _admin: str = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    now = _now()
    since = now - timedelta(days=30)
    mine = {"conv": Conversation.tenant_id == tenant_id, "lead": Lead.tenant_id == tenant_id}
    conv_total = _count(db, Conversation, mine["conv"], Conversation.channel != "test")
    last_active = db.scalar(select(func.max(Message.created_at)).where(Message.tenant_id == tenant_id))

    agents = db.scalars(select(Agent).where(Agent.tenant_id == tenant_id).order_by(Agent.channel)).all()
    agent_stats = {
        aid: n for aid, n in db.execute(
            select(Conversation.agent_id, func.count()).where(mine["conv"], Conversation.channel != "test").group_by(Conversation.agent_id)
        ).all()
    }
    leads = db.scalars(select(Lead).where(mine["lead"]).order_by(Lead.created_at.desc()).limit(10)).all()
    txs = db.scalars(
        select(BillingTransaction).where(BillingTransaction.tenant_id == tenant_id).order_by(BillingTransaction.created_at.desc()).limit(10)
    ).all()

    return {
        "id": tenant.id, "name": tenant.name, "plan": tenant.plan, "token_balance": tenant.token_balance,
        "widget_key": tenant.widget_key, "created_at": _iso(tenant.created_at), "last_active": _iso(last_active),
        "status": _customer_status(conv_total, last_active, tenant.token_balance, now),
        "users": [{"email": u.email, "role": u.role} for u in db.scalars(select(User).where(User.tenant_id == tenant_id))],
        "agents": [
            {"id": a.id, "name": a.name, "channel": a.channel, "tone": a.tone, "setup_completed": a.setup_completed,
             "conversations": agent_stats.get(a.id, 0),
             "knowledge_sources": _count(db, KnowledgeSource, KnowledgeSource.agent_id == a.id)}
            for a in agents
        ],
        "connections": _connections(db, tenant_id),
        "totals": {
            "conversations": conv_total, "messages": _count(db, Message, Message.tenant_id == tenant_id),
            "leads": _count(db, Lead, mine["lead"]), "tokens_used": _sum(db, TOKENS, TokenUsage.tenant_id == tenant_id),
            "revenue_paise": _sum(db, BillingTransaction.amount_paise, PAID, BillingTransaction.tenant_id == tenant_id),
            "handoffs": _count(db, Conversation, mine["conv"], Conversation.handoff_requested_at.is_not(None)),
        },
        "series": _series(
            _days(30),
            conversations=_daily(db, Conversation.created_at, since, None, mine["conv"], Conversation.channel != "test"),
            leads=_daily(db, Lead.created_at, since, None, mine["lead"]),
            tokens=_daily(db, TokenUsage.created_at, since, TOKENS, TokenUsage.tenant_id == tenant_id),
        ),
        "leads_by_stage": _group(db, Lead.stage, mine["lead"]),
        "leads_by_score": _group(db, Lead.lead_score, mine["lead"]),
        "recent_leads": [
            {"id": l.id, "name": l.name, "email": l.email, "phone": l.phone, "channel": l.channel, "stage": l.stage,
             "lead_score": l.lead_score, "created_at": _iso(l.created_at)} for l in leads
        ],
        "transactions": [
            {"id": t.id, "pack_id": t.pack_id, "tokens": t.tokens, "amount_paise": t.amount_paise, "status": t.status,
             "created_at": _iso(t.created_at), "paid_at": _iso(t.paid_at)} for t in txs
        ],
    }


# --------------------------------------------------------------------------
# revenue
# --------------------------------------------------------------------------

@router.get("/revenue")
def revenue(
    days: int = Query(30, ge=7, le=90), _admin: str = Depends(require_admin), db: Session = Depends(get_db)
) -> dict:
    now = _now()
    since, prev_since = now - timedelta(days=days), now - timedelta(days=2 * days)
    paid_total = _sum(db, BillingTransaction.amount_paise, PAID)
    paid_count = _count(db, BillingTransaction, PAID)
    names = _tenant_name_map(db)
    pack_labels = {p["id"]: p["label"] for p in PACKS}
    by_pack = db.execute(
        select(BillingTransaction.pack_id, func.count(), func.sum(BillingTransaction.amount_paise)).where(PAID)
        .group_by(BillingTransaction.pack_id)
    ).all()
    recent = db.scalars(select(BillingTransaction).order_by(BillingTransaction.created_at.desc()).limit(50)).all()
    return {
        "days": days,
        "total_paise": paid_total,
        "period_paise": _sum(db, BillingTransaction.amount_paise, PAID, BillingTransaction.paid_at >= since),
        "prev_paise": _sum(db, BillingTransaction.amount_paise, PAID, BillingTransaction.paid_at >= prev_since, BillingTransaction.paid_at < since),
        "paid_count": paid_count,
        "pending_count": _count(db, BillingTransaction, BillingTransaction.status == "created"),
        "failed_count": _count(db, BillingTransaction, BillingTransaction.status == "failed"),
        "avg_order_paise": int(paid_total / paid_count) if paid_count else 0,
        "paying_customers": db.scalar(select(func.count(func.distinct(BillingTransaction.tenant_id))).where(PAID)) or 0,
        "tokens_sold": _sum(db, BillingTransaction.tokens, PAID),
        "series": _series(_days(days), revenue_paise=_daily(db, BillingTransaction.paid_at, since, BillingTransaction.amount_paise, PAID)),
        "by_pack": [{"key": pack_labels.get(p, p), "count": int(n), "amount_paise": int(a or 0)} for p, n, a in by_pack],
        "transactions": [
            {"id": t.id, "tenant_id": t.tenant_id, "customer": names.get(t.tenant_id, "—"), "pack": pack_labels.get(t.pack_id, t.pack_id),
             "tokens": t.tokens, "amount_paise": t.amount_paise, "status": t.status, "order_id": t.razorpay_order_id,
             "created_at": _iso(t.created_at), "paid_at": _iso(t.paid_at)} for t in recent
        ],
    }


# --------------------------------------------------------------------------
# AI usage
# --------------------------------------------------------------------------

@router.get("/usage")
def usage(
    days: int = Query(30, ge=7, le=90), _admin: str = Depends(require_admin), db: Session = Depends(get_db)
) -> dict:
    now = _now()
    since, prev_since = now - timedelta(days=days), now - timedelta(days=2 * days)
    in_range = TokenUsage.created_at >= since
    names = _tenant_name_map(db)
    replies = _count(db, TokenUsage, in_range)
    total = _sum(db, TOKENS, in_range)
    top = db.execute(
        select(TokenUsage.tenant_id, func.sum(TOKENS), func.count()).where(in_range)
        .group_by(TokenUsage.tenant_id).order_by(func.sum(TOKENS).desc()).limit(10)
    ).all()
    by_channel = db.execute(
        select(Agent.channel, func.sum(TOKENS)).join(Agent, Agent.id == TokenUsage.agent_id).where(in_range).group_by(Agent.channel)
    ).all()
    return {
        "days": days, "model": ai_client.chat_model(),
        "tokens": total, "tokens_prev": _sum(db, TOKENS, TokenUsage.created_at >= prev_since, TokenUsage.created_at < since),
        "input_tokens": _sum(db, TokenUsage.input_tokens, in_range), "output_tokens": _sum(db, TokenUsage.output_tokens, in_range),
        "ai_calls": replies, "avg_tokens_per_call": int(total / replies) if replies else 0,
        "tokens_in_circulation": _sum(db, Tenant.token_balance),
        "series": _series(_days(days), tokens=_daily(db, TokenUsage.created_at, since, TOKENS),
                          calls=_daily(db, TokenUsage.created_at, since)),
        "top_customers": [{"id": tid, "name": names.get(tid, "—"), "tokens": int(tok or 0), "calls": int(n)} for tid, tok, n in top],
        "by_channel": [{"key": ch, "count": int(tok or 0)} for ch, tok in by_channel],
    }


# --------------------------------------------------------------------------
# channels
# --------------------------------------------------------------------------

@router.get("/channels")
def channels(_admin: str = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    since = _now() - timedelta(days=30)
    names = _tenant_name_map(db)
    agents_by = dict(db.execute(select(Agent.channel, func.count()).group_by(Agent.channel)).all())
    convs_by = dict(db.execute(
        select(Conversation.channel, func.count()).where(Conversation.created_at >= since).group_by(Conversation.channel)
    ).all())
    leads_by = dict(db.execute(select(Lead.channel, func.count()).where(Lead.created_at >= since).group_by(Lead.channel)).all())
    connections = _connections(db)
    connected_by: dict[str, int] = {}
    for c in connections:
        connected_by[c["channel"]] = connected_by.get(c["channel"], 0) + 1
    return {
        "summary": [
            {"channel": ch, "agents": agents_by.get(ch, 0),
             # Website agents have no external account; "connected" = agents that exist.
             "connected": agents_by.get(ch, 0) if ch == "website" else connected_by.get(ch, 0),
             "conversations_30d": convs_by.get(ch, 0), "leads_30d": leads_by.get(ch, 0)}
            for ch in CHANNELS
        ],
        "connections": sorted(
            ({**c, "customer": names.get(c["tenant_id"], "—")} for c in connections), key=lambda c: c["connected_at"] or "", reverse=True
        ),
    }


# --------------------------------------------------------------------------
# system health
# --------------------------------------------------------------------------

def _configured(*names: str) -> bool:
    return all(os.environ.get(n, "").strip() for n in names)


@router.get("/system")
def system(_admin: str = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    now = _now()
    outbox = {k or "unknown": int(c) for k, c in db.execute(select(CrmOutboxEvent.status, func.count()).group_by(CrmOutboxEvent.status)).all()}
    failing = db.scalars(
        select(CrmOutboxEvent).where(CrmOutboxEvent.status != "delivered", CrmOutboxEvent.last_error.is_not(None))
        .order_by(CrmOutboxEvent.created_at.desc()).limit(5)
    ).all()
    services = [
        ("Database", db_ok, "MySQL reachable" if db_ok else "Cannot reach the database"),
        ("OpenAI (AI replies)", _configured("OPENAI_API_KEY"), "OPENAI_API_KEY"),
        ("Email / SMTP (OTP & alerts)", _configured("GMAIL_SMTP_USER", "GMAIL_SMTP_APP_PASSWORD"), "GMAIL_SMTP_*"),
        ("Razorpay payments", _configured("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"), "RAZORPAY_KEY_*"),
        ("Razorpay webhook", _configured("RAZORPAY_WEBHOOK_SECRET"), "RAZORPAY_WEBHOOK_SECRET"),
        ("Meta app (WhatsApp / Messenger)", _configured("META_APP_ID", "META_APP_SECRET"), "META_APP_*"),
        ("Instagram app", _configured("INSTAGRAM_APP_ID", "INSTAGRAM_APP_SECRET"), "INSTAGRAM_APP_*"),
        ("Google sign-in", _configured("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"), "GOOGLE_CLIENT_*"),
        ("CRM integration", _configured("CRM_INTEGRATION_URL", "CRM_INTEGRATION_API_KEY"), "CRM_INTEGRATION_*"),
        ("Token encryption", _configured("WHATSAPP_TOKEN_ENCRYPTION_KEY"), "WHATSAPP_TOKEN_ENCRYPTION_KEY"),
    ]
    return {
        "uptime_seconds": int(time.time() - _STARTED_AT),
        "model": ai_client.chat_model(),
        "services": [{"name": n, "ok": ok, "detail": d} for n, ok, d in services],
        "crm_outbox": outbox,
        "crm_failing": [
            {"id": e.id, "event_type": e.event_type, "attempts": e.attempt_count, "error": (e.last_error or "")[:200],
             "created_at": _iso(e.created_at)} for e in failing
        ],
        "webhooks_24h": _count(db, ProcessedWebhookEvent, ProcessedWebhookEvent.created_at >= now - timedelta(hours=24))
        if hasattr(ProcessedWebhookEvent, "created_at") else None,
        "out_of_credit_customers": _count(db, Tenant, Tenant.token_balance <= 0),
        "low_credit_customers": _count(db, Tenant, Tenant.token_balance > 0, Tenant.token_balance < LOW_CREDIT_TOKENS),
    }
