import base64
import io
import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from database import get_db
from models import Agent, InstagramConnection, KnowledgeSource, MessengerConnection, WhatsAppConnection
from schemas import AgentCreate, AgentOut, AgentUpdate

logger = logging.getLogger("digidara.agents")

_AVATAR_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
_AVATAR_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}

router = APIRouter(prefix="/api/agents", tags=["agents"])


_CONNECTION_MODELS = {"whatsapp": WhatsAppConnection, "messenger": MessengerConnection, "instagram": InstagramConnection}


def _with_status(db: Session, *agents: Agent) -> None:
    """Attach the computed `channel_connected` flag that AgentOut exposes."""
    linked: dict[str, set[str]] = {}
    for channel, model in _CONNECTION_MODELS.items():
        ids = [a.id for a in agents if a.channel == channel]
        linked[channel] = set(db.scalars(select(model.agent_id).where(model.agent_id.in_(ids)))) if ids else set()
    for a in agents:
        a.channel_connected = a.channel not in _CONNECTION_MODELS or a.id in linked[a.channel]

    knowledge = dict(
        db.execute(
            select(KnowledgeSource.agent_id, func.count()).where(KnowledgeSource.agent_id.in_([a.id for a in agents])).group_by(KnowledgeSource.agent_id)
        ).all()
    ) if agents else {}
    for a in agents:
        a.setup_checklist = _checklist(a, knowledge.get(a.id, 0))


_CHANNEL_NAME = {"website": "Website", "whatsapp": "WhatsApp", "messenger": "Messenger", "instagram": "Instagram"}


def _checklist(a: Agent, knowledge_sources: int) -> list[dict]:
    """The steps of the dashboard wizard, each marked done or not by what is actually saved."""
    items = [
        ("settings", "Instructions", "Add instructions", bool((a.rules or "").strip())),
        ("knowledge", "Business knowledge", "Add your business knowledge", knowledge_sources > 0),
    ]
    if a.channel == "website":
        items.append(("branding", "Chat branding", "Brand your chat widget",
                      bool(a.welcome_message or a.avatar_url or a.avatar_preset or a.brand_color)))
    if a.channel == "website":
        # With no allowed domain the widget only works on localhost.
        items.append(("embed", "Go live", "Add your website address", bool(a.allowed_domains)))
    else:
        name = _CHANNEL_NAME.get(a.channel, a.channel)
        items.append((a.channel, f"Connect {name}", f"Connect your {name} account", bool(a.channel_connected)))
    return [{"id": i, "label": label, "action": action, "done": done} for i, label, action, done in items]


def _get_owned_agent(db: Session, user: AuthenticatedUser, agent_id: str) -> Agent:
    agent = db.scalar(select(Agent).where(Agent.id == agent_id, Agent.tenant_id == user.tenant_id))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return agent


@router.get("", response_model=list[AgentOut])
def list_agents(db: Session = Depends(get_db), user: AuthenticatedUser = Depends(current_user)) -> list[Agent]:
    agents = list(db.scalars(select(Agent).where(Agent.tenant_id == user.tenant_id)))
    _with_status(db, *agents)
    return agents


@router.post("", response_model=AgentOut, status_code=status.HTTP_201_CREATED)
def create_agent(
    body: AgentCreate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Agent:
    import plan_service

    # Serialise platform creation with platform selection for this tenant.
    from models import Tenant
    db.scalar(select(Tenant).where(Tenant.id == user.tenant_id).with_for_update())
    plan_service.check_channel(db, user.tenant_id, body.channel)
    # One agent per channel per tenant (also enforced at the DB level via
    # uq_agents_tenant_channel) — checked here first for a clean error
    # message instead of a raw integrity-error 500.
    existing = db.scalar(
        select(Agent).where(Agent.tenant_id == user.tenant_id, Agent.channel == body.channel)
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A {body.channel} agent already exists ('{existing.name}'). Manage that one instead of creating another.",
        )
    agent = Agent(tenant_id=user.tenant_id, **body.model_dump())
    db.add(agent)
    db.commit()
    db.refresh(agent)
    _with_status(db, agent)
    return agent


@router.get("/{agent_id}", response_model=AgentOut)
def get_agent(
    agent_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Agent:
    agent = _get_owned_agent(db, user, agent_id)
    _with_status(db, agent)
    return agent


@router.patch("/{agent_id}", response_model=AgentOut)
def update_agent(
    agent_id: str,
    body: AgentUpdate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Agent:
    agent = _get_owned_agent(db, user, agent_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if field in ("setup_completed", "paused", "phone_region") and value is None:
            continue  # NOT NULL flags: an explicit null means "leave as is"
        setattr(agent, field, value)
    db.commit()
    db.refresh(agent)
    _with_status(db, agent)
    return agent


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent(
    agent_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> None:
    agent = _get_owned_agent(db, user, agent_id)
    db.delete(agent)
    db.commit()


@router.post("/{agent_id}/avatar", response_model=AgentOut)
def upload_avatar(
    agent_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Agent:
    """Accept an image upload, resize it to 96 × 96 px, and store it as a
    base64 data-URI in agent.avatar_url.  Clears any previously chosen preset.
    """
    from PIL import Image  # imported lazily so the router loads without Pillow if unused

    agent = _get_owned_agent(db, user, agent_id)

    ct = (file.content_type or "").split(";")[0].strip().lower()
    if ct not in _AVATAR_ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPEG, PNG, WebP, or GIF images are accepted.",
        )

    raw = file.file.read()
    if len(raw) > _AVATAR_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image must be under 5 MB.",
        )

    try:
        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        img.thumbnail((96, 96), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        data_uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception as exc:
        logger.error("Avatar processing failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not process the image. Ensure it is a valid image file.",
        ) from exc

    agent.avatar_url = data_uri
    agent.avatar_preset = None  # custom image takes precedence over any preset
    db.commit()
    db.refresh(agent)
    _with_status(db, agent)
    return agent
