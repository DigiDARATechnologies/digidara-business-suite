from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import Agent, Tenant
from schemas import DEFAULT_LEAD_CAPTURE_FIELDS, WidgetConfigOut
from widget_domains import enforce_widget_origin

router = APIRouter(prefix="/api/widget", tags=["widget"])


@router.get("/{agent_id}/config", response_model=WidgetConfigOut)
def get_widget_config(
    agent_id: str,
    request: Request,
    key: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> WidgetConfigOut:
    """Public endpoint to fetch widget branding and configuration for an agent."""
    agent = db.scalar(select(Agent).where(Agent.id == agent_id))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    if key is not None:
        tenant = db.scalar(select(Tenant).where(Tenant.id == agent.tenant_id, Tenant.widget_key == key))
        if tenant is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid widget key")
    enforce_widget_origin(request, agent)

    return WidgetConfigOut(
        bot_name=agent.name,
        welcome_message=agent.welcome_message,
        brand_color=agent.brand_color,
        avatar_preset=agent.avatar_preset,
        avatar_url=agent.avatar_url,
        lead_capture_fields=agent.lead_capture_fields or DEFAULT_LEAD_CAPTURE_FIELDS,
        # The owner's own questions win; otherwise the starter questions generated
        # from the knowledge (see knowledge_ingest.refresh_starter_questions).
        quick_questions=agent.quick_questions
        or [{"question": q, "purpose": ""} for q in (agent.generated_quick_questions or [])]
        or None,
    )