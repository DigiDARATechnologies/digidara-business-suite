import hmac
import logging
import os

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from crm_outbox_service import deliver_pending, enqueue_lead
from database import get_db
from lead_validation import is_valid_email, is_valid_name, looks_like_question, normalize_phone
from models import Agent, Conversation, Lead, Tenant
from rate_limit import enforce_leads_limits
from schemas import DEFAULT_LEAD_CAPTURE_FIELDS, LeadCaptureRequest, LeadCaptureResponse, LeadOut, LeadUpdate
from widget_domains import enforce_widget_origin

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
    if "email" in updates and updates["email"] is not None and not is_valid_email(updates["email"]):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Email must be a valid email address.")
    if "phone" in updates and updates["phone"] is not None:
        normalized = normalize_phone(updates["phone"])
        if normalized is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Phone must be a valid phone number.")
        updates["phone"] = normalized
    if "name" in updates and updates["name"] is not None:
        name_value = updates["name"].strip()
        if name_value and not is_valid_name(name_value):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Name doesn't look like a valid name.")
        updates["name"] = name_value or None

    for field, value in updates.items():
        setattr(lead, field, value)
    db.commit()
    db.refresh(lead)
    return lead


class SyncTriggerRequest(BaseModel):
    # Only read/required on the CRM-initiated (X-Sync-Api-Key) path, where
    # there's no logged-in user session to infer a tenant from. Ignored
    # entirely on the normal user-session path.
    tenant_id: str | None = None


def _resolve_sync_tenant_id(
    body: SyncTriggerRequest | None,
    authorization: str | None,
    x_sync_api_key: str | None,
    db: Session,
) -> str:
    """Two ways to trigger a sync: a signed-in dashboard user (scoped to
    their own tenant automatically), or CRM itself calling in with a
    shared service key, in which case CRM must say which tenant it means.
    The service key, when present and configured, takes priority and is
    checked with a constant-time comparison to avoid a timing side-channel.
    """
    configured_key = (os.getenv("CRM_SYNC_TRIGGER_API_KEY") or "").strip()
    if configured_key and x_sync_api_key and hmac.compare_digest(x_sync_api_key, configured_key):
        if not (body and body.tenant_id):
            raise HTTPException(422, "tenant_id is required when authenticating with X-Sync-Api-Key")
        if db.get(Tenant, body.tenant_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown tenant_id")
        return body.tenant_id
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Missing bearer token")
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=authorization[7:].strip())
    user = current_user(credentials=credentials, db=db)
    return user.tenant_id


@router.post("/sync-crm")
def sync_crm_now(
    body: SyncTriggerRequest | None = None,
    authorization: str | None = Header(default=None),
    x_sync_api_key: str | None = Header(default=None, alias="X-Sync-Api-Key"),
    db: Session = Depends(get_db),
) -> dict:
    """Manually deliver pending CRM events now -- there is no background
    worker; delivery only ever happens when this is explicitly called."""
    tenant_id = _resolve_sync_tenant_id(body, authorization, x_sync_api_key, db)
    delivered = deliver_pending(db, tenant_id=tenant_id)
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

        field_type = field.get("type", "text")
        if field_type == "email" and not is_valid_email(value):
            errors.append(f"{label} must be a valid email address.")
            continue
        if field_type == "phone":
            normalized_phone = normalize_phone(value)
            if normalized_phone is None:
                errors.append(f"{label} must be a valid phone number.")
                continue
            value = normalized_phone
        if field_type == "text":
            # A question ("what are your hours?") answered while the bot is
            # waiting for a text field (e.g. address) is a deflection, not an
            # answer -- storing it as the field's value silently loses both
            # the visitor's real question and the field. Re-prompt instead.
            if looks_like_question(value):
                errors.append(f"That looked like a question rather than your {label.lower()} -- please answer with your {label.lower()}.")
                continue
            if "name" in label.lower() and not is_valid_name(value):
                errors.append(f"{label} doesn't look like a valid name.")
                continue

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

    return LeadCaptureResponse(conversation_id=conversation.id)
