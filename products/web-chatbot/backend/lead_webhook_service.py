"""Independent, tenant-scoped external lead delivery. No CRM sync state is changed."""
import hashlib
import hmac
import json
import logging
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import httpx
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, select, update, or_, cast, case
from sqlalchemy.orm import Mapped, mapped_column

from database import Base, SessionLocal
from models import Lead
from crypto_utils import encrypt_token, decrypt_token
from crm_credentials_service import validate_safe_https_endpoint, UnsafeEndpointError

log = logging.getLogger(__name__)


class WebhookSetting(Base):
    __tablename__ = "lead_webhook_settings"
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), primary_key=True)
    credential: Mapped[str] = mapped_column(Text)
    auto_send: Mapped[bool] = mapped_column(Boolean, default=True)
    generation: Mapped[str] = mapped_column(String(36))
    enabled_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class WebhookDelivery(Base):
    __tablename__ = "lead_webhook_deliveries"
    __table_args__ = (UniqueConstraint("tenant_id", "generation", "event_key", name="uq_lead_webhook_event"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    generation: Mapped[str] = mapped_column(String(36))
    event_key: Mapped[str] = mapped_column(String(190))
    payload: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    manual: Mapped[bool] = mapped_column(Boolean, default=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    due_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    claim: Mapped[str | None] = mapped_column(String(36), nullable=True)
    claim_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    response_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


def validate_url(url):
    p = urlsplit(url)
    if p.username or p.password or p.fragment or p.port not in (None, 443):
        raise ValueError("Use a public HTTPS URL without credentials, fragments or custom ports.")
    validate_safe_https_endpoint(url)


def settings(db, tenant_id):
    row = db.get(WebhookSetting, tenant_id)
    if not row:
        return {"configured": False, "url": "", "auto_send": True}
    value = json.loads(decrypt_token(row.credential))
    return {"configured": True, "url": value["url"], "auto_send": row.auto_send}


def save(db, tenant_id, url, auto_send):
    url = url.strip()
    validate_url(url)
    row = db.scalar(select(WebhookSetting).where(WebhookSetting.tenant_id == tenant_id).with_for_update())
    old = json.loads(decrypt_token(row.credential)) if row else None
    changed = not old or old["url"] != url
    secret = secrets.token_urlsafe(32) if changed else old["secret"]
    if not row:
        row = WebhookSetting(tenant_id=tenant_id)
        db.add(row)
    if changed:
        row.generation = str(uuid.uuid4())
        row.enabled_at = datetime.utcnow().replace(microsecond=0)
    row.credential = encrypt_token(json.dumps({"url": url, "secret": secret}))
    row.auto_send = auto_send
    db.commit()
    return {**settings(db, tenant_id), **({"signing_secret": secret} if changed else {})}


def rotate(db, tenant_id):
    row = db.scalar(select(WebhookSetting).where(WebhookSetting.tenant_id == tenant_id).with_for_update())
    if not row:
        raise ValueError("Save a webhook first.")
    value = json.loads(decrypt_token(row.credential))
    value["secret"] = secrets.token_urlsafe(32)
    row.credential = encrypt_token(json.dumps(value))
    db.commit()
    return {"signing_secret": value["secret"]}


def remove(db, tenant_id):
    row = db.get(WebhookSetting, tenant_id)
    if row:
        db.delete(row)
    db.execute(update(WebhookDelivery).where(WebhookDelivery.tenant_id == tenant_id,
               WebhookDelivery.status.in_(["pending", "failed"])).values(status="cancelled"))
    db.commit()


def payload(lead, summary=False):
    key = f"automation.lead.{'updated' if summary else 'captured'}:{lead.id}"
    if summary:
        key += f":{lead.summary_message_count}"
    return {"event": "lead.updated" if summary else "lead.added", "event_id": key,
            "workspace_id": lead.tenant_id, "sent_at": datetime.utcnow().isoformat() + "Z",
            "lead": {"id": lead.id, "name": lead.name, "email": lead.email, "phone": lead.phone,
                     "temperature": (lead.lead_score or "unrated").lower(),
                     "summary": lead.conversation_summary or lead.lead_score_reason,
                     "stage": lead.stage, "channel": lead.channel, "source": "automation",
                     "occurred_at": lead.created_at.isoformat() + "Z"}}


def enqueue(db, config, lead, summary=False, manual=False):
    if config.tenant_id != lead.tenant_id:
        raise ValueError("Workspace mismatch")
    body = payload(lead, summary)
    existing = db.scalar(select(WebhookDelivery.id).where(WebhookDelivery.tenant_id == config.tenant_id,
        WebhookDelivery.generation == config.generation, WebhookDelivery.event_key == body["event_id"]))
    if existing:
        return False
    db.add(WebhookDelivery(tenant_id=config.tenant_id, generation=config.generation,
                         event_key=body["event_id"], payload=json.dumps(body, ensure_ascii=False), manual=manual))
    db.flush()
    return True


def post(value, body):
    validate_url(value["url"])
    raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
    timestamp = str(int(time.time()))
    signature = hmac.new(value["secret"].encode(), timestamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    with httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as client:
        response = client.post(value["url"], content=raw, headers={"Content-Type": "application/json",
            "X-DigiDARA-Timestamp": timestamp, "X-DigiDARA-Signature": "sha256=" + signature,
            "X-DigiDARA-Event": body["event"], "Idempotency-Key": body["event_id"]})
    return response.status_code


def deliver(db, config, limit=20):
    delivered = 0
    rows = list(db.scalars(select(WebhookDelivery).where(WebhookDelivery.tenant_id == config.tenant_id,
        WebhookDelivery.generation == config.generation, WebhookDelivery.status.in_(["pending", "failed"]),
        or_(config.auto_send, WebhookDelivery.manual.is_(True)),
        WebhookDelivery.attempts < 8, WebhookDelivery.due_at <= datetime.utcnow(),
        or_(WebhookDelivery.claim_until.is_(None), WebhookDelivery.claim_until < datetime.utcnow())
        ).order_by(WebhookDelivery.created_at).limit(limit)))
    for row in rows:
        token = str(uuid.uuid4())
        now = datetime.utcnow()
        claimed = db.execute(update(WebhookDelivery).where(WebhookDelivery.id == row.id,
            WebhookDelivery.tenant_id == config.tenant_id,
            or_(WebhookDelivery.claim_until.is_(None), WebhookDelivery.claim_until < now),
            WebhookDelivery.status.in_(["pending", "failed"])).values(claim=token, claim_until=now + timedelta(seconds=30)))
        db.commit()
        if claimed.rowcount != 1:
            continue
        # A settings change invalidates this endpoint generation before any request.
        db.refresh(config)
        if row.generation != config.generation:
            continue
        code, error = None, None
        try:
            code = post(json.loads(decrypt_token(config.credential)), json.loads(row.payload))
            if not 200 <= code < 300:
                error = f"HTTP {code}"
        except Exception as exc:
            error = type(exc).__name__[:100]  # never retain URLs, response bodies or credentials
        attempts = row.attempts + 1
        status = "delivered" if not error else ("exhausted" if attempts >= 8 else "failed")
        db.execute(update(WebhookDelivery).where(WebhookDelivery.id == row.id, WebhookDelivery.claim == token).values(
            status=status, attempts=attempts, response_code=code, error=error, claim=None, claim_until=None,
            due_at=datetime.utcnow() + timedelta(minutes=min(60, 2 ** (attempts - 1))),
            delivered_at=datetime.utcnow() if not error else None))
        db.commit()
        delivered += not bool(error)
    return delivered


def send_now(db, tenant_id, tiers=None):
    from crm_outbox_service import tier_predicate
    config = db.get(WebhookSetting, tenant_id)
    if not config:
        raise ValueError("Save a webhook first.")
    event_key = case(
        (Lead.conversation_summary.is_not(None), "automation.lead.updated:" + Lead.id + ":" + cast(Lead.summary_message_count, String)),
        else_="automation.lead.captured:" + Lead.id)
    already = select(WebhookDelivery.id).where(WebhookDelivery.tenant_id == tenant_id,
        WebhookDelivery.generation == config.generation, WebhookDelivery.event_key == event_key).exists()
    query = select(Lead).where(Lead.tenant_id == tenant_id, ~already)
    if tiers:
        query = query.where(tier_predicate(tiers))
    queued = 0
    for lead in db.scalars(query.order_by(Lead.created_at.desc()).limit(100)):
        queued += enqueue(db, config, lead, bool(lead.conversation_summary), manual=True)
    db.commit()
    return {"queued": queued, "delivered": 0}


def history(db, tenant_id):
    return [{"id": r.id, "event": r.event_key, "status": r.status, "attempts": r.attempts,
             "http_status": r.response_code, "error": r.error, "created_at": r.created_at,
             "delivered_at": r.delivered_at} for r in db.scalars(select(WebhookDelivery).where(
                 WebhookDelivery.tenant_id == tenant_id).order_by(WebhookDelivery.created_at.desc()).limit(20))]


def tick():
    with SessionLocal() as db:
        for config in db.scalars(select(WebhookSetting)):
            if not config.auto_send:
                deliver(db, config)
                continue
            # Skip already queued captures so older rows cannot starve newer leads.
            captured = select(WebhookDelivery.id).where(WebhookDelivery.tenant_id == config.tenant_id,
                WebhookDelivery.generation == config.generation,
                WebhookDelivery.event_key == ("automation.lead.captured:" + Lead.id)).exists()
            for lead in db.scalars(select(Lead).where(Lead.tenant_id == config.tenant_id,
                Lead.created_at > config.enabled_at - timedelta(seconds=1), ~captured).order_by(Lead.created_at).limit(100)):
                enqueue(db, config, lead)
            db.commit()
            # Subsequent conversation summaries produce a separate idempotent update.
            updated = select(WebhookDelivery.id).where(WebhookDelivery.tenant_id == config.tenant_id,
                WebhookDelivery.generation == config.generation,
                WebhookDelivery.event_key == ("automation.lead.updated:" + Lead.id + ":" +
                    cast(Lead.summary_message_count, String))).exists()
            for lead in db.scalars(select(Lead).where(Lead.tenant_id == config.tenant_id,
                Lead.created_at > config.enabled_at - timedelta(seconds=1), Lead.conversation_summary.is_not(None), ~updated).limit(100)):
                enqueue(db, config, lead, True)
            db.commit()
            deliver(db, config)


_stop = threading.Event()
_worker = None


def start_worker():
    global _worker
    if _worker and _worker.is_alive():
        return
    _stop.clear()
    def run():
        while not _stop.wait(30):
            try:
                tick()
            except Exception as exc:
                log.warning("Lead webhook worker: %s", type(exc).__name__)
    _worker = threading.Thread(target=run, name="lead-webhook", daemon=True)
    _worker.start()


def stop_worker():
    _stop.set()
    if _worker:
        _worker.join(timeout=12)
