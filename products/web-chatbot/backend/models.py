import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from billing_plans import TRIAL_DAYS, TRIAL_TOKENS
from database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def uuid_string() -> str:
    return str(uuid.uuid4())


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    plan: Mapped[str] = mapped_column(String(50), nullable=False, default="free")
    # Monthly plan state (plan_service / subscription_service); "none" = prepaid only.
    subscription_status: Mapped[str] = mapped_column(String(30), nullable=False, default="none", server_default="none")
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    razorpay_subscription_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pricing_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    enabled_channels: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    # Safe to expose in a widget script; never use the internal tenant id publicly.
    widget_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, default=lambda: uuid.uuid4().hex)
    # Carry-over pack tokens. Used only after the month's plan tokens run out
    # (billing_service.record_usage).
    token_balance: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=TRIAL_TOKENS, server_default=str(TRIAL_TOKENS)
    )
    # 14-day trial (Pro limits, TRIAL_PLAN_TOKENS) for self-service signups.
    trial_ends_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, default=lambda: datetime.utcnow() + timedelta(days=TRIAL_DAYS)
    )
    # Paid add-on: social channels beyond the plan's included ones.
    extra_channel_slots: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    users: Mapped[list["User"]] = relationship(back_populates="tenant")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(255), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="owner")
    # NULL until the first password reset -- session JWTs issued (iat) before
    # this timestamp are rejected in auth.current_user, so a password reset
    # revokes every previously-issued token instead of leaving them valid
    # until their own 7-day expiry. NULL means no reset has happened yet, so
    # no existing session is affected until one actually does.
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    tenant: Mapped["Tenant"] = relationship(back_populates="users")


class Agent(Base):
    __tablename__ = "agents"
    __table_args__ = (
        CheckConstraint("channel IN ('website', 'whatsapp', 'messenger', 'instagram')", name="ck_agents_channel"),
        # One agent per channel per tenant — a business connects exactly one
        # Website/WhatsApp/Messenger/Instagram automation, not several
        # competing ones on the same channel.
        UniqueConstraint("tenant_id", "channel", name="uq_agents_tenant_channel"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False, default="website")
    tone: Mapped[str] = mapped_column(String(255), nullable=False)
    rules: Mapped[str] = mapped_column(Text, nullable=False, default="")
    business_hours: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Widget branding — all nullable so existing agents are unaffected.
    welcome_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand_color: Mapped[str | None] = mapped_column(String(7), nullable=True)   # "#rrggbb"
    avatar_preset: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # Stores a base64 PNG data-URI ("data:image/png;base64,...") after Pillow resize.
    # NULL when no custom avatar is set. Overrides avatar_preset when present.
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Configurable pre-chat fields shown in the widget before the visitor
    # chats, e.g. [{"key": "name", "label": "Name", "type": "text", "mode":
    # "required"}, ...]. NULL/empty = lead capture is OFF (no leads, nothing asked); see lead_capture.py
    # (the classic Name/Email/Phone set) everywhere it's consumed.
    lead_capture_fields: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    # False until the owner finishes the dashboard's setup steps once. Drives
    # the agent card ("Set up agent" vs "Edit"); it never gates the agent's
    # behaviour, and agents that existed before this flag are marked True.
    setup_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    # Starter questions generated once from the agent's knowledge (used by the
    # widget only when the owner hasn't written their own quick_questions).
    # `generated_quick_questions_key` fingerprints the knowledge they were made
    # from, so they are regenerated when the knowledge changes.
    generated_quick_questions: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    generated_quick_questions_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Up to 5 suggested-question chips shown in the widget before the visitor
    # sends a message: [{"question": "...", "purpose": "..."}]. `purpose` is
    # an internal-only note, never shown to visitors or sent to the AI.
    # NULL/empty falls back to a generic default list in widget.js.
    quick_questions: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    # Bare domains ("myshop.com") the website widget may be embedded on; each
    # also covers its subdomains. NULL/empty = localhost only. See
    # widget_domains.py.
    allowed_domains: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    # Owner switch: a paused agent never calls the AI; customers get `paused_message` (or a default)
    # instead. See agent_pause.py.
    paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    paused_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Which country's phone numbers lead capture accepts (ISO code, or "ANY"). See lead_validation.PHONE_REGIONS.
    phone_region: Mapped[str] = mapped_column(String(8), nullable=False, default="IN", server_default="IN")


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    # Which embedding model produced `embedding`. NULL means the chunk predates
    # this column — run scripts/reembed_knowledge.py to backfill it. Retrieval
    # skips chunks whose vector dimension doesn't match the current query
    # embedding, so a stale model here silently drops that chunk from RAG
    # results instead of corrupting the similarity search.
    embedding_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Position of this chunk inside its source document, so "full context"
    # mode can feed the whole document to the model in its original order.
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # True = every agent of the tenant may use this chunk (a "use for all
    # channels" source), not just the agent it was uploaded to. Always still
    # scoped by tenant_id.
    is_shared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")


class KnowledgeSource(Base):
    """The original text of an uploaded knowledge source. Chunks are derived
    data; keeping the source lets us re-chunk/re-embed (reindex) after the
    chunking rules or the embedding model change, without asking the owner to
    upload the file again."""

    __tablename__ = "knowledge_sources"
    __table_args__ = (UniqueConstraint("agent_id", "source_name", name="uq_knowledge_sources_agent_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, index=True)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_shared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    text: Mapped[str] = mapped_column(Text().with_variant(LONGTEXT(), "mysql"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(50), nullable=False, default="widget")
    visitor_id: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    # Set when the AI called the request_human_agent tool. For website/WhatsApp
    # this only flags the conversation; Messenger/Instagram also pause the AI
    # (lead.stage == "Contacted") until the owner takes over.
    handoff_requested_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    handoff_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    # True while a person is handling this chat (the AI asked for one on Messenger/Instagram, or the owner
    # replied from the dashboard): the AI stays quiet until the owner clicks "Resume AI". See human_reply.py.
    human_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    human_mode_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (CheckConstraint("sender IN ('visitor', 'agent')", name="ck_messages_sender"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    sender: Mapped[str] = mapped_column(String(20), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # Microsecond precision (vs. the whole-second precision elsewhere) because
    # message order within a conversation drives what the AI provider sees as
    # chat history, and a plain DATETIME can tie multiple messages to the
    # same second under real request latency.
    created_at: Mapped[datetime] = mapped_column(MySQLDateTime(fsp=6), nullable=False, default=utcnow)
    # Ids of the knowledge chunks that were put in front of the model for this
    # reply (agent messages only) -- groundwork for a "show sources" view.
    retrieved_chunk_ids: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    # Set on replies the business wrote by hand in the dashboard (NULL for visitors and the AI).
    sent_by_user_id: Mapped[str | None] = mapped_column(String(255), nullable=True)


class TokenUsage(Base):
    __tablename__ = "token_usages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    # True for the AI call that produced a customer reply; False for the other
    # calls (query rewrite, tool rounds, lead summaries). Reporting only.
    is_reply: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class BillingTransaction(Base):
    """One prepaid credit purchase. Created as 'created' when the Razorpay
    order is opened; flipped to 'paid' exactly once (signature-verified
    checkout callback or webhook, whichever arrives first) and only then
    credited to tenants.token_balance. `tokens` and `amount_paise` are fixed
    server-side from the pack at order time -- never taken from the client.
    """

    __tablename__ = "billing_transactions"
    __table_args__ = (CheckConstraint("status IN ('created', 'paid', 'failed')", name="ck_billing_tx_status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    pack_id: Mapped[str] = mapped_column(String(50), nullable=False)
    tokens: Mapped[int] = mapped_column(BigInteger, nullable=False)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="created")
    razorpay_order_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class RazorpayPlan(Base):
    """This Razorpay account's plan id for each monthly plan (scripts/sync_razorpay_plans.py)."""

    __tablename__ = "razorpay_plans"

    code: Mapped[str] = mapped_column(String(50), primary_key=True)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    razorpay_plan_id: Mapped[str] = mapped_column(String(64), nullable=False)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class UserIdentity(Base):
    """A verified external sign-in (Google) linked to a user."""

    __tablename__ = "user_identities"
    __table_args__ = (UniqueConstraint("provider", "subject", name="uq_user_identities_provider_subject"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class OAuthLoginTransaction(Base):
    """One pending Google redirect. Only the state hash is stored; single use."""

    __tablename__ = "oauth_login_transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    state_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    nonce: Mapped[str] = mapped_column(String(64), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="login")
    business_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class OAuthLoginCode(Base):
    """Short-lived code handed to the frontend after a Google callback, exchanged once for a session."""

    __tablename__ = "oauth_login_codes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class Lead(Base):
    __tablename__ = "leads"
    __table_args__ = (
        UniqueConstraint("tenant_id", "conversation_id", name="uq_leads_tenant_conversation"),
        CheckConstraint("stage IN ('New', 'Contacted', 'Qualified', 'Won', 'Lost')", name="ck_leads_stage"),
        CheckConstraint("lead_score IS NULL OR lead_score IN ('Hot', 'Warm', 'Cold')", name="ck_leads_score"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # Every submitted pre-chat answer, keyed by the agent's lead_capture_fields
    # `key` (e.g. {"name": "Ada", "budget": "$500/mo"}) — flexible storage for
    # any custom field set, independent of the fixed name/email/phone columns
    # above (which are best-effort populated from type-matching answers for
    # convenience/back-compat).
    custom_fields: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    stage: Mapped[str] = mapped_column(String(20), nullable=False, default="New")
    # Purchase-intent classification, kept separate from `stage` (the CRM
    # pipeline stage) — re-evaluated by the AI on every inbound message. NULL
    # until enough conversation has happened to classify it.
    lead_score: Mapped[str | None] = mapped_column(String(10), nullable=True)
    lead_score_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    channel: Mapped[str] = mapped_column(String(50), nullable=False, default="widget")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    # CRM integration placeholders — kept NULL until a CRM is connected.
    # crm_synced_at: timestamp of the last successful push to the external CRM.
    # crm_external_id: the ID assigned by the external CRM (e.g. HubSpot contact ID).
    crm_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    crm_external_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    # AI-written summary of the conversation for the business owner (lead_summary.py), and how many
    # messages the conversation had when it was written -- used to decide when to refresh it.
    conversation_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_message_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # When team_alert.py sent the "new lead" WhatsApp alert; NULL = not sent yet. Claimed atomically so a lead alerts once.
    team_alert_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # When the follow-up "conversation summary" alert went out (sent once the customer goes quiet); NULL = not yet.
    team_summary_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CrmOutboxEvent(Base):
    """Durable, idempotent delivery of captured leads to the CRM's signed
    lead-push receiver (POST /api/integrations/leads). Mirrors the shape
    and retry semantics of Voice AI's crm_outbox_service.py -- write the
    event locally first, then attempt delivery; a failed/unreachable CRM
    never loses the lead, it just keeps retrying with backoff.
    """

    __tablename__ = "crm_outbox_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id"), nullable=False, index=True)
    event_key: Mapped[str] = mapped_column(String(190), nullable=False, unique=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    external_id: Mapped[str] = mapped_column(String(190), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    claim_token: Mapped[str | None] = mapped_column(String(32), nullable=True)
    claim_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class CrmCredential(Base):
    """Tenant-specific CRM delivery credentials (endpoint/api_key/signing
    secret), encrypted at rest. One row per tenant (enforced by the unique
    constraint on tenant_id). A tenant with no row here falls back to the
    shared CRM_INTEGRATION_* environment variables -- see
    crm_credentials_service.resolve_crm_credentials -- so existing
    single-CRM deployments keep working unchanged until a tenant opts into
    its own credentials.
    """

    __tablename__ = "crm_credentials"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, unique=True, index=True)
    # Fernet-encrypted (crypto_utils.py) JSON blob:
    # {"endpoint": ..., "api_key": ..., "signing_secret": ...}.
    # Never store or log any field of this in plaintext.
    credential_ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    # Last 4 characters of api_key, for a masked "configured" display only --
    # never the full secret.
    last_four: Mapped[str | None] = mapped_column(String(8), nullable=True)
    rotated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class WhatsAppOptOut(Base):
    """A visitor phone number that has asked (via a STOP-style keyword) not
    to receive further WhatsApp messages from a given tenant. Checked on
    every inbound message before any AI reply is generated or sent --
    WhatsApp Business policy requires honoring this until the visitor
    explicitly opts back in (a START-style keyword), which deletes this row.
    """

    __tablename__ = "whatsapp_opt_outs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "visitor_number", name="uq_whatsapp_opt_outs_tenant_visitor"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    visitor_number: Mapped[str] = mapped_column(String(32), nullable=False)
    opted_out_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class WhatsAppConnection(Base):
    __tablename__ = "whatsapp_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    # One WhatsApp number per agent. Unique so re-connecting overwrites
    # rather than creates a second row.
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, unique=True)
    # Meta's phone number ID is globally unique across every WhatsApp
    # Business Account on the platform — this is what the inbound webhook
    # uses to route a message to the right tenant/agent, and the DB-level
    # UNIQUE constraint here is what guarantees two tenants can never end up
    # mapped to the same number.
    phone_number_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    waba_id: Mapped[str] = mapped_column(String(64), nullable=False)
    # Fernet-encrypted (see crypto_utils.py) — never store or log in plaintext.
    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    # Fernet-encrypted secret of the customer's OWN Meta app, set only when the customer connects a
    # token from their own app: Meta signs that account's webhooks with it instead of our META_APP_SECRET.
    app_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    connected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class ProcessedWebhookEvent(Base):
    """Idempotency guard for Meta webhook deliveries (WhatsApp/Messenger/
    Instagram). Meta redelivers the same event on retry (network blips,
    slow acks), and each provider's message id is unique per provider — the
    UNIQUE constraint here lets a handler atomically "claim" an event id
    before processing it: the first delivery's INSERT succeeds, any
    redelivery's INSERT hits the constraint and is treated as a no-op
    instead of generating a second AI reply / lead / token charge.
    """

    __tablename__ = "processed_webhook_events"
    __table_args__ = (
        UniqueConstraint("provider", "event_id", name="uq_processed_webhook_events_provider_event"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    event_id: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class MessengerConnection(Base):
    __tablename__ = "messenger_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, unique=True)
    # Facebook Page IDs are globally unique. This is the webhook routing and
    # tenant-isolation boundary, equivalent to WhatsApp's phone_number_id.
    page_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    # Fernet-encrypted (see crypto_utils.py) — never store or log in plaintext.
    page_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    page_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    connected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class InstagramConnection(Base):
    __tablename__ = "instagram_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, unique=True)
    # Instagram-scoped account IDs are globally unique. This is the webhook
    # routing and tenant-isolation boundary, equivalent to Messenger's
    # page_id and WhatsApp's phone_number_id.
    ig_account_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    # Fernet-encrypted (see crypto_utils.py) — never store or log in plaintext.
    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    ig_username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    connected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class InstagramCommentRule(Base):
    """One "reel/post comment -> public reply + private DM" automation (see comment_automation.py)."""

    __tablename__ = "instagram_comment_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    # NULL = applies to every reel/post of the account; a rule for one media id wins over it.
    media_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    media_permalink: Mapped[str | None] = mapped_column(String(500), nullable=True)
    media_caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_thumbnail: Mapped[str | None] = mapped_column(Text, nullable=True)
    keywords: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)  # empty = any comment
    public_replies: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    dm_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    require_follow: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    follow_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    not_following_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    button_label: Mapped[str] = mapped_column(String(20), nullable=False, default="I'm following")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class InstagramCommentEvent(Base):
    """One handled comment. status: queued, waiting_follow, completed, unlocked, gave_up, failed."""

    __tablename__ = "instagram_comment_events"
    __table_args__ = (UniqueConstraint("comment_id", name="uq_instagram_comment_events_comment"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False, index=True)
    rule_id: Mapped[str] = mapped_column(ForeignKey("instagram_comment_rules.id"), nullable=False, index=True)
    comment_id: Mapped[str] = mapped_column(String(64), nullable=False)
    media_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    commenter_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    commenter_username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    comment_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    follow_checks: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class CrmSyncJob(Base):
    __tablename__ = "crm_sync_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    active_tenant: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    channel: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tiers_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    result_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
