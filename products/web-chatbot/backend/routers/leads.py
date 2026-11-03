import csv
import hmac
import io
import logging
import os
import re
from datetime import date, datetime, time, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import Response
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, field_validator
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

import ai_engine
from auth import AuthenticatedUser, current_user
from crm_outbox_service import deliver_pending, enqueue_lead, sync_tenant
from database import get_db
from lead_summary import refresh_lead_summary
from lead_validation import DEFAULT_PHONE_REGION, validate_field_value
from media_store import MessageMedia
from models import Agent, Conversation, CrmOutboxEvent, Lead, Message, Tenant
from rate_limit import enforce_leads_limits
from lead_capture import active_fields, capture_enabled
from schemas import LeadCaptureRequest, LeadCaptureResponse, LeadOut, LeadPageOut, LeadUpdate
from team_alert import queue_team_alert
from widget_domains import enforce_widget_origin

logger = logging.getLogger("digidara.leads")

router = APIRouter(prefix="/api/leads", tags=["leads"])


def _with_message_counts(db: Session, leads: list[Lead]) -> list[Lead]:
    """Attach `message_count` (messages the visitor sent) to each lead, in one query, so the
    dashboard can say "no conversation yet" instead of promising a summary that cannot exist."""
    ids = [lead.conversation_id for lead in leads if lead.conversation_id]
    counts: dict[str, int] = {}
    if ids:
        rows = db.execute(
            select(Message.conversation_id, func.count())
            .where(Message.conversation_id.in_(ids), Message.sender == "visitor")
            .group_by(Message.conversation_id)
        ).all()
        counts = {conversation_id: n for conversation_id, n in rows}
    for lead in leads:
        lead.message_count = counts.get(lead.conversation_id, 0)
    return leads


@router.get("", response_model=list[LeadOut])
def list_leads(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> list[Lead]:
    """Return the current tenant's newest captured leads for the dashboard."""
    statement = (
        select(Lead)
        .where(Lead.tenant_id == user.tenant_id)
        .order_by(Lead.created_at.desc())
        .limit(limit)
    )
    return _with_message_counts(db, list(db.scalars(statement)))


Stage = Literal["New", "Contacted", "Qualified", "Won", "Lost"]

# The most leads one CSV export may hold (a safety cap, far above a normal account).
EXPORT_MAX_ROWS = 20000


def _filtered_leads(
    tenant_id: str,
    *,
    channel: str | None = None,
    score: str | None = None,
    stage: str | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
):
    """The tenant's leads narrowed by the dashboard filters. `date_from` / `date_to` are whole
    calendar days (both included), compared with the same clock the dashboard shows."""
    stmt = select(Lead).where(Lead.tenant_id == tenant_id)
    if channel:
        stmt = stmt.where(Lead.channel == channel)
    if score:
        stmt = stmt.where(Lead.lead_score == score)
    if stage:
        stmt = stmt.where(Lead.stage == stage)
    term = (q or "").strip()
    if term:
        like = "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        stmt = stmt.where(or_(Lead.name.ilike(like, escape="\\"), Lead.email.ilike(like, escape="\\"), Lead.phone.ilike(like, escape="\\")))
    if date_from:
        stmt = stmt.where(Lead.created_at >= datetime.combine(date_from, time.min))
    if date_to:
        stmt = stmt.where(Lead.created_at < datetime.combine(date_to + timedelta(days=1), time.min))
    return stmt


def _check_dates(date_from: date | None, date_to: date | None) -> None:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The start date must be on or before the end date.")


@router.get("/page", response_model=LeadPageOut)
def list_leads_page(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    score: Literal["Hot", "Warm", "Cold"] | None = None,
    channel: str | None = Query(default=None, max_length=50),
    stage: Stage | None = None,
    q: str | None = Query(default=None, max_length=100),
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> LeadPageOut:
    """One page of the tenant's leads (newest first), filtered on the server, with the Hot/Warm/Cold counts.

    The counts follow every filter except `score`, so the tiles show how the matching leads split."""
    _check_dates(date_from, date_to)
    common = dict(channel=channel, stage=stage, q=q, date_from=date_from, date_to=date_to)
    filtered = _filtered_leads(user.tenant_id, score=score, **common)
    total = db.scalar(select(func.count()).select_from(filtered.subquery())) or 0
    items = _with_message_counts(db, list(db.scalars(filtered.order_by(Lead.created_at.desc(), Lead.id).offset(offset).limit(limit))))
    unscored = _filtered_leads(user.tenant_id, **common).subquery()
    rows = db.execute(select(unscored.c.lead_score, func.count()).group_by(unscored.c.lead_score)).all()
    counts = {"Hot": 0, "Warm": 0, "Cold": 0, "All": 0}
    for sc, n in rows:
        counts["All"] += n
        if sc in counts:
            counts[sc] = n
    return LeadPageOut(items=items, total=total, counts=counts)


_PLAIN_NUMBER = re.compile(r"^\+?[\d\s().-]+$")


def _csv_cell(value: str | None) -> str:
    """Stop a spreadsheet running a lead's text as a formula (=, +, -, @ at the start), while leaving
    ordinary phone numbers such as +91 97152 70360 untouched."""
    text = " ".join((value or "").split())
    if text and text[0] in "=+-@" and not _PLAIN_NUMBER.match(text):
        return "'" + text
    return text


@router.get("/export")
def export_leads_csv(
    date_from: date | None = None,
    date_to: date | None = None,
    score: Literal["Hot", "Warm", "Cold"] | None = None,
    channel: str | None = Query(default=None, max_length=50),
    stage: Stage | None = None,
    q: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Response:
    """Download the tenant's leads as a CSV (opens in Excel / Google Sheets), optionally for a date range
    and the same filters the dashboard uses. Dates are whole days, both included."""
    _check_dates(date_from, date_to)
    stmt = _filtered_leads(user.tenant_id, channel=channel, score=score, stage=stage, q=q, date_from=date_from, date_to=date_to)
    leads = list(db.scalars(stmt.order_by(Lead.created_at.desc(), Lead.id).limit(EXPORT_MAX_ROWS)))
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Name", "Phone", "Email", "Channel", "Score", "Stage", "Score reason", "Conversation summary", "Form answers", "Captured on"])
    for lead in leads:
        answers = "; ".join(f"{k}: {v}" for k, v in (lead.custom_fields or {}).items() if v not in (None, ""))
        writer.writerow([
            _csv_cell(lead.name), _csv_cell(lead.phone), _csv_cell(lead.email), lead.channel.capitalize(),
            lead.lead_score or "", lead.stage, _csv_cell(lead.lead_score_reason), _csv_cell(lead.conversation_summary),
            _csv_cell(answers), lead.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        ])
    span = f"{date_from or 'start'}_to_{date_to or 'today'}"
    # utf-8-sig: the byte-order mark makes Excel read names in any language correctly.
    return Response(
        content=out.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="leads_{span}.csv"', "Cache-Control": "no-store"},
    )


@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lead(
    lead_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> None:
    """Erase a lead and the personal data tied to it: the lead's details, every message of its
    conversation, and any queued CRM events. The conversation row stays (token usage for billing
    points at it) but loses the contact identifier, so the same person starts a fresh chat if they
    message again. A copy already pushed to the owner's CRM is not touched."""
    lead = db.scalar(select(Lead).where(Lead.id == lead_id, Lead.tenant_id == user.tenant_id))
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
    conversation = db.scalar(
        select(Conversation).where(Conversation.id == lead.conversation_id, Conversation.tenant_id == user.tenant_id)
    )
    db.execute(delete(CrmOutboxEvent).where(CrmOutboxEvent.lead_id == lead.id, CrmOutboxEvent.tenant_id == user.tenant_id))
    if conversation is not None:
        db.execute(delete(MessageMedia).where(MessageMedia.conversation_id == conversation.id, MessageMedia.tenant_id == user.tenant_id))
        db.execute(delete(Message).where(Message.conversation_id == conversation.id, Message.tenant_id == user.tenant_id))
        conversation.visitor_id = f"deleted-{conversation.id}"
    db.delete(lead)
    db.commit()
    logger.info("Lead %s deleted by tenant %s", lead_id, user.tenant_id)


@router.post("/{lead_id}/summary", response_model=LeadOut)
def generate_lead_summary(
    lead_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Lead:
    """(Re)write the AI summary of this lead's conversation on demand -- for leads
    captured before summaries existed, or to pick up the latest messages now."""
    lead = db.scalar(select(Lead).where(Lead.id == lead_id, Lead.tenant_id == user.tenant_id))
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
    conversation = db.get(Conversation, lead.conversation_id)
    agent = db.get(Agent, conversation.agent_id) if conversation else None
    if conversation is None or agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    try:
        refresh_lead_summary(db, agent, conversation, lead, ai_engine.llm_summarize, force=True)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.exception("Lead summary failed for lead %s", lead_id)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not write the summary right now. Try again shortly.") from exc
    db.refresh(lead)
    _with_message_counts(db, [lead])
    return lead


@router.patch("/{lead_id}", response_model=LeadOut)
def update_lead(
    lead_id: str,
    body: LeadUpdate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Lead:
    """Let the business owner correct a captured lead's details directly --
    e.g. a mistyped phone number the visitor never got a chance to fix in
    conversation -- or move it through the CRM pipeline stages.
    """
    lead = db.scalar(select(Lead).where(Lead.id == lead_id, Lead.tenant_id == user.tenant_id))
    if lead is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")

    updates = body.model_dump(exclude_unset=True)
    conversation = db.get(Conversation, lead.conversation_id)
    owner_agent = db.get(Agent, conversation.agent_id) if conversation else None
    region = (owner_agent.phone_region if owner_agent else None) or DEFAULT_PHONE_REGION
    for key, field_type, label in (("email", "email", "Email"), ("phone", "phone", "Phone"), ("name", "text", "Name")):
        value = updates.get(key)
        if value is None:
            continue
        if not value.strip():
            updates[key] = None  # an emptied box clears the detail
            continue
        clean, error = validate_field_value(field_type, value, label, region)
        if clean is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=error)
        updates[key] = clean

    for field, value in updates.items():
        setattr(lead, field, value)
    db.commit()
    db.refresh(lead)
    tenant = db.get(Tenant, user.tenant_id)
    if tenant is not None:
        try:
            enqueue_lead(db, tenant, lead)
        except Exception:
            db.rollback()
            logger.exception("CRM outbox enqueue failed after lead correction %s", lead.id)
    return lead


class SyncTriggerRequest(BaseModel):
    # Only read/required on the CRM-initiated (X-Sync-Api-Key) path, where
    # there's no logged-in user session to infer a tenant from. Ignored
    # entirely on the normal user-session path.
    tenant_id: str | None = None
    background: bool = False
    channel: Literal["chatbot", "whatsapp", "instagram", "messenger"] | None = None
    tiers: list[Literal["hot", "warm", "cold", "unrated", "not_chatted"]] | None = None

    @field_validator("tiers")
    @classmethod
    def valid_tiers(cls, values):
        from crm_outbox_service import normalize_tiers
        return normalize_tiers(values)


def _resolve_sync_tenant_id(
    body: SyncTriggerRequest | None,
    authorization: str | None,
    x_sync_api_key: str | None,
    db: Session,
) -> str:
    """Only CRM can trigger delivery; the workspace mapping supplies its tenant."""
    configured_key = (os.getenv("CRM_SYNC_TRIGGER_API_KEY") or "").strip()
    if not (configured_key and x_sync_api_key and hmac.compare_digest(x_sync_api_key, configured_key)):
        raise HTTPException(401,"Invalid or missing X-Sync-Api-Key")
    if not (body and body.tenant_id):
        raise HTTPException(422,"tenant_id is required")
    if db.get(Tenant,body.tenant_id) is None:
        raise HTTPException(404,"Unknown tenant_id")
    return body.tenant_id


@router.post("/sync-crm")
def sync_crm_now(
    body: SyncTriggerRequest | None = None,
    authorization: str | None = Header(default=None),
    x_sync_api_key: str | None = Header(default=None, alias="X-Sync-Api-Key"),
    db: Session = Depends(get_db),
) -> dict:
    """Manually request delivery; CRM uses a tracked background job."""
    tenant_id = _resolve_sync_tenant_id(body, authorization, x_sync_api_key, db)
    if body and body.background:
        from crm_sync_job_service import start_job, ActiveSelectionConflict
        if body.tiers is not None:
            try:
                return start_job(db,tenant_id,channel=body.channel,tiers=body.tiers)
            except ActiveSelectionConflict as exc:
                raise HTTPException(409,str(exc)) from exc
        if body.channel is not None:
            return start_job(db,tenant_id,channel=body.channel)
        return start_job(db,tenant_id)
    if body and body.tiers is not None:
        return sync_tenant(db,tenant_id,channel=body.channel,tiers=body.tiers)
    if body and body.channel is not None:
        return sync_tenant(db,tenant_id,channel=body.channel)
    return sync_tenant(db,tenant_id)


def _validate_and_extract(
    agent: Agent, answers: dict[str, str]
) -> tuple[dict[str, str], str | None, str | None, str | None]:
    """Validate `answers` against the agent's configured lead-capture fields
    and return (cleaned_answers, name, email, phone).

    name/email/phone are a best-effort extraction from whichever answered
    field matches that type (or, for name, whose label mentions "name") —
    kept for convenience/back-compat since older tooling may read those
    fixed columns directly. The full flexible field set always lands in
    `cleaned_answers`, which the caller stores as Lead.custom_fields.
    """
    fields = active_fields(agent)
    errors: list[str] = []
    cleaned: dict[str, str] = {}
    name = email = phone = None

    for field in fields:
        mode = field.get("mode", "required")
        if mode == "hidden":
            continue
        key = field["key"]
        label = field.get("label", key)
        value = (answers.get(key) or "").strip()

        if mode == "required" and not value:
            errors.append(f"{label} is required.")
            continue
        if not value:
            continue

        field_type = field.get("type", "text")
        clean, error = validate_field_value(field_type, value, label, agent.phone_region)
        if clean is None:
            errors.append(error)
            continue
        value = clean

        cleaned[key] = value
        if field_type == "email" and email is None:
            email = value
        elif field_type == "phone" and phone is None:
            phone = value
        elif field_type == "text" and name is None and "name" in label.lower():
            name = value

    if errors:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=" ".join(errors))

    return cleaned, name, email, phone


def _check_leads_rate_limit(request: Request, body: LeadCaptureRequest) -> None:
    enforce_leads_limits(request, body.agent_id)


def _check_leads_origin(request: Request, body: LeadCaptureRequest, db: Session = Depends(get_db)) -> None:
    # Unknown key/agent is left for capture_lead to reject with its own 404s.
    agent = db.scalar(
        select(Agent).join(Tenant, Tenant.id == Agent.tenant_id).where(
            Agent.id == body.agent_id, Tenant.widget_key == body.widget_key
        )
    )
    if agent is not None:
        enforce_widget_origin(request, agent)


@router.post("/capture", response_model=LeadCaptureResponse, status_code=status.HTTP_201_CREATED)
def capture_lead(
    body: LeadCaptureRequest,
    db: Session = Depends(get_db),
    _rate_limit: None = Depends(_check_leads_rate_limit),
    _origin: None = Depends(_check_leads_origin),
) -> LeadCaptureResponse:
    """Public endpoint called by the widget's conversational lead capture.

    Validates the supplied answers against the agent's configured
    lead-capture fields, then upserts a Lead (creating a Conversation if none
    exists yet) so the business owner sees the visitor's details immediately.

    Rate limiting is a sub-dependency (not a plain `request: Request` param)
    so this keeps its original (body, db) positional signature -- existing
    tests call capture_lead(body, db) directly without going through HTTP.
    """
    # Resolve tenant from widget_key (same pattern as /api/chat)
    tenant = db.scalar(select(Tenant).where(Tenant.widget_key == body.widget_key))
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid widget key")

    agent = db.scalar(
        select(Agent).where(Agent.id == body.agent_id, Agent.tenant_id == tenant.id)
    )
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    if not capture_enabled(agent):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lead capture is not turned on for this agent.")

    cleaned_answers, name, email, phone = _validate_and_extract(agent, body.answers)

    # Get or create the conversation for this visitor
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.tenant_id == tenant.id,
            Conversation.agent_id == agent.id,
            Conversation.visitor_id == body.visitor_id,
            Conversation.channel == agent.channel,
        )
    )
    if conversation is None:
        conversation = Conversation(
            tenant_id=tenant.id,
            agent_id=agent.id,
            channel=agent.channel,
            visitor_id=body.visitor_id,
        )
        db.add(conversation)
        db.flush()

    # Upsert lead: create if not already present, otherwise merge in new
    # answers. tenant_id is included explicitly (not just implied by
    # conversation_id being tenant-scoped at creation) so this can never
    # cross a tenant boundary even under a future refactor.
    existing_lead = db.scalar(
        select(Lead).where(Lead.conversation_id == conversation.id, Lead.tenant_id == tenant.id)
    )
    if existing_lead is None:
        lead = Lead(
            tenant_id=tenant.id,
            conversation_id=conversation.id,
            channel=agent.channel,
            stage="New",
            name=name,
            email=email,
            phone=phone,
            custom_fields=cleaned_answers or None,
        )
        db.add(lead)
    else:
        if name:
            existing_lead.name = name
        if email:
            existing_lead.email = email
        if phone:
            existing_lead.phone = phone
        merged = dict(existing_lead.custom_fields or {})
        merged.update(cleaned_answers)
        existing_lead.custom_fields = merged or None

    db.commit()

    logger.info(
        "Lead captured for agent %s (tenant %s): %d field(s)",
        agent.id,
        tenant.id,
        len(cleaned_answers),
    )

    # Enqueue locally only -- this never sends anything to CRM by itself.
    # Delivery is manual-trigger-only: a signed-in user explicitly asks for
    # a sync via POST /api/leads/sync-crm, which is the only thing that
    # calls crm_outbox_service.deliver_pending.
    try:
        synced_lead = existing_lead if existing_lead is not None else lead
        enqueue_lead(db, tenant, synced_lead)
    except Exception:
        logger.exception("CRM outbox enqueue failed for lead in conversation %s", conversation.id)

    try:
        queue_team_alert(db, synced_lead)
    except Exception:
        logger.exception("Queuing team alert failed for lead in conversation %s", conversation.id)

    return LeadCaptureResponse(conversation_id=conversation.id)


@router.get("/sync-crm/jobs/{job_id}")
def sync_crm_status(job_id: str, tenant_id: str,
                    x_sync_api_key: str | None = Header(default=None, alias="X-Sync-Api-Key"),
                    db: Session = Depends(get_db)):
    tenant_id = _resolve_sync_tenant_id(SyncTriggerRequest(tenant_id=tenant_id),None,x_sync_api_key,db)
    from models import CrmSyncJob
    from crm_sync_job_service import job_result
    job = db.get(CrmSyncJob,job_id)
    if not job or job.tenant_id != tenant_id:
        raise HTTPException(404,"Sync job not found")
    return job_result(job)


@router.get("/sync-crm/summary")
def sync_crm_summary(tenant_id: str, channel: Literal["chatbot", "whatsapp", "instagram", "messenger"],
                     x_sync_api_key: str | None = Header(default=None,alias="X-Sync-Api-Key"),
                     db: Session = Depends(get_db)):
    tenant_id = _resolve_sync_tenant_id(SyncTriggerRequest(tenant_id=tenant_id),None,x_sync_api_key,db)
    from crm_outbox_service import channel_summary
    return channel_summary(db,tenant_id,channel)
