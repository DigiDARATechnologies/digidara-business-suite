import base64
import io
import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from database import get_db
from models import Agent
from schemas import AgentCreate, AgentOut, AgentUpdate

logger = logging.getLogger("digidara.agents")

_AVATAR_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
_AVATAR_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}

router = APIRouter(prefix="/api/agents", tags=["agents"])


def _get_owned_agent(db: Session, user: AuthenticatedUser, agent_id: str) -> Agent:
    agent = db.scalar(select(Agent).where(Agent.id == agent_id, Agent.tenant_id == user.tenant_id))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return agent


@router.get("", response_model=list[AgentOut])
def list_agents(db: Session = Depends(get_db), user: AuthenticatedUser = Depends(current_user)) -> list[Agent]:
    return list(db.scalars(select(Agent).where(Agent.tenant_id == user.tenant_id)))


@router.post("", response_model=AgentOut, status_code=status.HTTP_201_CREATED)
def create_agent(
    body: AgentCreate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Agent:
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
    return agent


@router.get("/{agent_id}", response_model=AgentOut)
def get_agent(
    agent_id: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Agent:
    return _get_owned_agent(db, user, agent_id)


@router.patch("/{agent_id}", response_model=AgentOut)
def update_agent(
    agent_id: str,
    body: AgentUpdate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Agent:
    agent = _get_owned_agent(db, user, agent_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        if field == "setup_completed" and value is None:
            continue  # NOT NULL flag: an explicit null means "leave as is"
        setattr(agent, field, value)
    db.commit()
    db.refresh(agent)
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
    return agent
