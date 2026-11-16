"""Dashboard API for Instagram comment automation: reel rules, the reel picker and the activity log."""
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import comment_automation as ca
from auth import AuthenticatedUser, current_user
from crypto_utils import decrypt_token
from database import get_db
from instagram_client import InstagramAPIError, fetch_recent_media, subscribe_ig_account
from messenger_client import MessengerAPIError, fetch_page_posts, subscribe_page
from models import InstagramCommentEvent, InstagramCommentRule, InstagramConnection, MessengerConnection
from routers.agents import _get_owned_agent

logger = logging.getLogger("digidara.instagram_comments")
router = APIRouter(tags=["instagram-comments"])


def _require_enabled(user: AuthenticatedUser = Depends(current_user)) -> AuthenticatedUser:
    """Every rule/media/log endpoint answers 403 until comment automation is switched on for this account."""
    if not ca.is_enabled_for_email(user.email):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Comment automation is coming soon.")
    return user


@router.get("/api/instagram/comment-automation/status")
def comment_automation_status(user: AuthenticatedUser = Depends(current_user)) -> dict:
    return {"enabled": ca.is_enabled_for_email(user.email)}

MAX_RULES_PER_AGENT = 50


def _clean_list(values: list[str], *, max_items: int, max_len: int) -> list[str]:
    out: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in out:
            out.append(text[:max_len])
    return out[:max_items]


class RuleIn(BaseModel):
    name: str = Field(default="", max_length=120)
    media_id: str | None = Field(default=None, max_length=64)
    media_permalink: str | None = Field(default=None, max_length=500)
    media_caption: str | None = Field(default=None, max_length=5000)
    media_thumbnail: str | None = Field(default=None, max_length=2000)
    keywords: list[str] = Field(default_factory=list)
    public_replies: list[str] = Field(default_factory=list)
    dm_text: str = Field(default="", max_length=1000)
    require_follow: bool = False
    follow_prompt: str = Field(default="", max_length=1000)
    not_following_text: str = Field(default="", max_length=1000)
    button_label: str = Field(default="I'm following", max_length=20)
    enabled: bool = True

    @field_validator("keywords")
    @classmethod
    def _keywords(cls, v: list[str]) -> list[str]:
        return _clean_list(v, max_items=20, max_len=40)

    @field_validator("public_replies")
    @classmethod
    def _replies(cls, v: list[str]) -> list[str]:
        return _clean_list(v, max_items=5, max_len=300)


class RuleOut(RuleIn):
    id: str
    handled: int = 0
    unlocked: int = 0
    created_at: datetime


class EventOut(BaseModel):
    id: str
    rule_id: str
    commenter_username: str | None
    comment_text: str
    status: str
    error: str | None
    created_at: datetime


def _get_connection(db: Session, agent_id: str) -> InstagramConnection | None:
    return db.scalar(select(InstagramConnection).where(InstagramConnection.agent_id == agent_id))


def _get_rule(db: Session, user: AuthenticatedUser, agent_id: str, rule_id: str) -> InstagramCommentRule:
    rule = db.scalar(select(InstagramCommentRule).where(
        InstagramCommentRule.id == rule_id, InstagramCommentRule.agent_id == agent_id,
        InstagramCommentRule.tenant_id == user.tenant_id,
    ))
    if rule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found")
    return rule


def _validate(body: RuleIn) -> None:
    if not body.dm_text.strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Write the DM message that gets sent to the commenter.")


def _apply(rule: InstagramCommentRule, body: RuleIn) -> None:
    rule.name = body.name.strip()
    rule.media_id = body.media_id or None
    rule.media_permalink = body.media_permalink
    rule.media_caption = body.media_caption
    rule.media_thumbnail = body.media_thumbnail
    rule.keywords = body.keywords
    rule.public_replies = body.public_replies or [ca.DEFAULT_PUBLIC_REPLY]
    rule.dm_text = body.dm_text.strip()
    rule.require_follow = body.require_follow
    rule.follow_prompt = body.follow_prompt.strip() or ca.DEFAULT_FOLLOW_PROMPT
    rule.not_following_text = body.not_following_text.strip() or ca.DEFAULT_NOT_FOLLOWING
    rule.button_label = body.button_label.strip() or "I'm following"
    rule.enabled = body.enabled


def _out(db: Session, rule: InstagramCommentRule) -> RuleOut:
    counts = dict(db.execute(
        select(InstagramCommentEvent.status, func.count()).where(InstagramCommentEvent.rule_id == rule.id)
        .group_by(InstagramCommentEvent.status)
    ).all())
    return RuleOut(
        id=rule.id, name=rule.name, media_id=rule.media_id, media_permalink=rule.media_permalink,
        media_caption=rule.media_caption, media_thumbnail=rule.media_thumbnail, keywords=list(rule.keywords or []),
        public_replies=list(rule.public_replies or []), dm_text=rule.dm_text, require_follow=rule.require_follow,
        follow_prompt=rule.follow_prompt, not_following_text=rule.not_following_text, button_label=rule.button_label,
        enabled=rule.enabled, created_at=rule.created_at, handled=sum(counts.values()), unlocked=counts.get("unlocked", 0),
    )


def _ensure_comment_subscription(connection: InstagramConnection) -> None:
    """Accounts connected before this feature are only subscribed to messages; add comments (idempotent)."""
    try:
        subscribe_ig_account(connection.ig_account_id, decrypt_token(connection.access_token), include_comments=True)
    except Exception:  # noqa: BLE001 -- the rule is still saved; reconnecting Instagram fixes permissions
        logger.warning("Could not subscribe account %s to comment events", connection.ig_account_id, exc_info=True)


def _page_posts(db: Session, agent) -> list[dict]:
    page = db.scalar(select(MessengerConnection).where(MessengerConnection.agent_id == agent.id))
    if page is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Connect your Facebook Page first.")
    try:
        posts = fetch_page_posts(page.page_id, decrypt_token(page.page_access_token))
    except MessengerAPIError as exc:
        logger.warning("Facebook posts fetch failed for agent %s: %s", agent.id, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not load your Page posts. Reconnect your Facebook Page to grant access, then try again.",
        ) from exc
    return [
        {
            "id": str(p.get("id")), "caption": p.get("message") or "", "permalink": p.get("permalink_url") or "",
            "thumbnail": p.get("full_picture") or "", "type": "POST", "timestamp": p.get("created_time"),
        }
        for p in posts if p.get("id")
    ]


@router.get("/api/agents/{agent_id}/messenger/media", include_in_schema=False)
@router.get("/api/agents/{agent_id}/instagram/media")
def list_media(agent_id: str, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(_require_enabled)) -> list[dict]:
    agent = _get_owned_agent(db, user, agent_id)
    if agent.channel == "messenger":
        return _page_posts(db, agent)
    connection = _get_connection(db, agent.id)
    if connection is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Connect Instagram first.")
    try:
        items = fetch_recent_media(connection.ig_account_id, decrypt_token(connection.access_token))
    except InstagramAPIError as exc:
        logger.warning("Instagram media fetch failed for agent %s: %s", agent.id, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not load your reels and posts. Reconnect Instagram to grant comment access, then try again.",
        ) from exc
    return [
        {
            "id": str(m.get("id")), "caption": m.get("caption") or "", "permalink": m.get("permalink") or "",
            "thumbnail": m.get("thumbnail_url") or m.get("media_url") or "",
            "type": m.get("media_product_type") or m.get("media_type") or "", "timestamp": m.get("timestamp"),
        }
        for m in items if m.get("id")
    ]


@router.get("/api/agents/{agent_id}/messenger/comment-rules", include_in_schema=False)
@router.get("/api/agents/{agent_id}/instagram/comment-rules", response_model=list[RuleOut])
def list_rules(agent_id: str, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(_require_enabled)) -> list[RuleOut]:
    agent = _get_owned_agent(db, user, agent_id)
    rules = db.scalars(select(InstagramCommentRule).where(
        InstagramCommentRule.agent_id == agent.id, InstagramCommentRule.tenant_id == user.tenant_id,
    ).order_by(InstagramCommentRule.created_at.desc()))
    return [_out(db, r) for r in rules]


@router.post("/api/agents/{agent_id}/messenger/comment-rules", include_in_schema=False)
@router.post("/api/agents/{agent_id}/instagram/comment-rules", response_model=RuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(agent_id: str, body: RuleIn, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(_require_enabled)) -> RuleOut:
    agent = _get_owned_agent(db, user, agent_id)
    _validate(body)
    total = db.scalar(select(func.count()).select_from(InstagramCommentRule).where(InstagramCommentRule.agent_id == agent.id)) or 0
    if total >= MAX_RULES_PER_AGENT:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"You can have up to {MAX_RULES_PER_AGENT} comment rules.")
    rule = InstagramCommentRule(tenant_id=user.tenant_id, agent_id=agent.id)
    _apply(rule, body)
    if agent.channel != "instagram":
        rule.require_follow = False  # Facebook cannot report who follows a Page
    db.add(rule)
    db.commit()
    db.refresh(rule)
    connection = _get_connection(db, agent.id)
    if connection is not None:
        _ensure_comment_subscription(connection)
    page = db.scalar(select(MessengerConnection).where(MessengerConnection.agent_id == agent.id))
    if page is not None:
        try:
            subscribe_page(page.page_id, decrypt_token(page.page_access_token), include_feed=True)
        except Exception:  # noqa: BLE001 -- the rule is saved; reconnecting the Page fixes permissions
            logger.warning("Could not subscribe page %s to comment events", page.page_id, exc_info=True)
    return _out(db, rule)


@router.put("/api/agents/{agent_id}/messenger/comment-rules/{rule_id}", include_in_schema=False)
@router.put("/api/agents/{agent_id}/instagram/comment-rules/{rule_id}", response_model=RuleOut)
def update_rule(agent_id: str, rule_id: str, body: RuleIn, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(_require_enabled)) -> RuleOut:
    agent = _get_owned_agent(db, user, agent_id)
    _validate(body)
    rule = _get_rule(db, user, agent.id, rule_id)
    _apply(rule, body)
    if agent.channel != "instagram":
        rule.require_follow = False
    db.commit()
    db.refresh(rule)
    return _out(db, rule)


@router.delete("/api/agents/{agent_id}/messenger/comment-rules/{rule_id}", include_in_schema=False)
@router.delete("/api/agents/{agent_id}/instagram/comment-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(agent_id: str, rule_id: str, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(_require_enabled)) -> None:
    agent = _get_owned_agent(db, user, agent_id)
    rule = _get_rule(db, user, agent.id, rule_id)
    # Past events stay in the log, so the rule is switched off instead of removed once it has history.
    has_events = db.scalar(select(func.count()).select_from(InstagramCommentEvent).where(InstagramCommentEvent.rule_id == rule.id))
    if has_events:
        rule.enabled = False
    else:
        db.delete(rule)
    db.commit()


@router.get("/api/agents/{agent_id}/messenger/comment-events", include_in_schema=False)
@router.get("/api/agents/{agent_id}/instagram/comment-events", response_model=list[EventOut])
def list_events(
    agent_id: str, limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db), user: AuthenticatedUser = Depends(_require_enabled),
) -> list[EventOut]:
    agent = _get_owned_agent(db, user, agent_id)
    rows = db.scalars(select(InstagramCommentEvent).where(
        InstagramCommentEvent.agent_id == agent.id, InstagramCommentEvent.tenant_id == user.tenant_id,
    ).order_by(InstagramCommentEvent.created_at.desc()).limit(limit))
    return [
        EventOut(
            id=e.id, rule_id=e.rule_id, commenter_username=e.commenter_username, comment_text=e.comment_text,
            status=e.status, error=e.error, created_at=e.created_at,
        )
        for e in rows
    ]
