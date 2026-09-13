import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from crm_outbox_service import deliver_pending, enqueue_lead
from database import get_db
from models import Agent, Conversation, Lead, Tenant
from schemas import DEFAULT_LEAD_CAPTURE_FIELDS, LeadCaptureRequest, LeadCaptureResponse, LeadOut

logger = logging.getLogger("digidara.leads")

router = APIRouter(prefix="/api/leads", tags=["leads"])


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
    return list(db.scalars(statement))


@router.post("/sync-crm")
def sync_crm_now(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> dict:
    """Manually deliver this tenant's pending CRM events now, instead of
    waiting on a schedule -- there is no background worker; delivery only
    ever happens when a signed-in user explicitly asks for it here."""
    delivered = deliver_pending(db, tenant_id=user.tenant_id)
    return {"delivered": delivered}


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
    fields = agent.lead_capture_fields or DEFAULT_LEAD_CAPTURE_FIELDS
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

        cleaned[key] = value
        field_type = field.get("type", "text")
        if field_type == "email" and email is None:
            email = value
        elif field_type == "phone" and phone is None:
            phone = value
        elif field_type == "text" and name is None and "name" in label.lower():
            name = value

    if errors:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=" ".join(errors))

    return cleaned, name, email, phone


@router.post("/capture", response_model=LeadCaptureResponse, status_code=status.HTTP_201_CREATED)
def capture_lead(body: LeadCaptureRequest, db: Session = Depends(get_db)) -> LeadCaptureResponse:
    """Public endpoint called by the widget's conversational lead capture.

    Validates the supplied answers against the agent's configured
    lead-capture fields, then upserts a Lead (creating a Conversation if none
    exists yet) so the business owner sees the visitor's details immediately.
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

    # Upsert lead: create if not already present, otherwise merge in new answers.
    existing_lead = db.scalar(
        select(Lead).where(Lead.conversation_id == conversation.id)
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
    # calls crm_outbox_service.deliver_pending. Do not add an automatic
    # delivery call here without checking this is still wanted.
    try:
        synced_lead = existing_lead if existing_lead is not None else lead
        enqueue_lead(db, tenant, synced_lead)
    except Exception:
        logger.exception("CRM outbox enqueue failed for lead in conversation %s", conversation.id)

    return LeadCaptureResponse(conversation_id=conversation.id)
