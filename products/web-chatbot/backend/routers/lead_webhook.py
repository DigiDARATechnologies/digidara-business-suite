import json
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from auth import current_user, AuthenticatedUser
from database import get_db
import lead_webhook_service as service

router = APIRouter(prefix="/api/lead-webhook", tags=["lead-webhook"])


def owner(user: AuthenticatedUser = Depends(current_user)):
    if user.role not in ("owner", "admin"):
        raise HTTPException(403, "Only workspace owners and admins can manage lead webhooks.")
    return user


class SettingsIn(BaseModel):
    url: str = Field(min_length=1, max_length=2048)
    auto_send: bool = True


class SendIn(BaseModel):
    tiers: list[str] | None = None


@router.get("")
def get_settings(db: Session = Depends(get_db), user=Depends(owner)):
    return {**service.settings(db, user.tenant_id), "deliveries": service.history(db, user.tenant_id)}


@router.put("")
def save_settings(body: SettingsIn, db: Session = Depends(get_db), user=Depends(owner)):
    try:
        return service.save(db, user.tenant_id, body.url, body.auto_send)
    except ValueError:
        db.rollback()
        raise HTTPException(422, "Enter a valid public HTTPS webhook URL without login credentials or a custom port.") from None


@router.delete("")
def remove_settings(db: Session = Depends(get_db), user=Depends(owner)):
    service.remove(db, user.tenant_id)
    return {"configured": False}


@router.post("/rotate-secret")
def rotate_secret(db: Session = Depends(get_db), user=Depends(owner)):
    try:
        return service.rotate(db, user.tenant_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/send")
def send(body: SendIn, db: Session = Depends(get_db), user=Depends(owner)):
    try:
        from crm_outbox_service import normalize_tiers
        normalize_tiers(body.tiers)
        return service.send_now(db, user.tenant_id, body.tiers)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("/test")
def test(db: Session = Depends(get_db), user=Depends(owner)):
    config = db.get(service.WebhookSetting, user.tenant_id)
    if not config:
        raise HTTPException(409, "Save a webhook first.")
    count = db.scalar(select(func.count()).select_from(service.WebhookDelivery).where(
        service.WebhookDelivery.tenant_id == user.tenant_id,
        service.WebhookDelivery.event_key.like("webhook.test:%"),
        service.WebhookDelivery.created_at >= datetime.utcnow() - timedelta(minutes=1)))
    if count >= 5:
        raise HTTPException(429, "Wait a minute before sending another test.")
    key = "webhook.test:" + str(uuid.uuid4())
    db.add(service.WebhookDelivery(tenant_id=user.tenant_id, generation=config.generation,
        event_key=key, manual=True, payload=json.dumps({"event": "webhook.test", "event_id": key,
        "workspace_id": user.tenant_id, "sent_at": datetime.utcnow().isoformat() + "Z",
        "lead": {"name": "Test lead", "source": "automation", "summary": "Test event; no customer data."}})))
    db.commit()
    service.deliver(db, config, limit=5)
    return {"deliveries": service.history(db, user.tenant_id)}
