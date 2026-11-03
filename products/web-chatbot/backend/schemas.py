import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AgentChannel = Literal["website", "whatsapp", "messenger", "instagram"]
LeadFieldMode = Literal["required", "optional", "hidden"]
LeadFieldType = Literal["text", "email", "phone", "number"]

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

VALID_PRESETS = {"chat", "star", "heart", "zap", "bell", "globe"}

DEFAULT_LEAD_CAPTURE_FIELDS = [
    {"key": "name", "label": "Name", "type": "text", "mode": "required"},
    {"key": "email", "label": "Email", "type": "email", "mode": "required"},
    {"key": "phone", "label": "Phone", "type": "phone", "mode": "required"},
]

MAX_LEAD_CAPTURE_FIELDS = 8
MAX_QUICK_QUESTIONS = 5


class LeadCaptureField(BaseModel):
    """One configurable pre-chat field. `key` is a stable identifier chosen by
    the dashboard (not shown to visitors) that answers are stored against —
    it must stay constant even if the label is edited later, or existing
    submitted lead data would orphan.
    """

    key: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=100)
    type: LeadFieldType = "text"
    mode: LeadFieldMode = "required"


class QuickQuestion(BaseModel):
    """A suggested-question chip shown in the widget. `question` is the text
    sent as the chat message when clicked; `purpose` is an internal-only note
    for the business owner (never shown to visitors or sent to the AI).
    """

    question: str = Field(min_length=1, max_length=200)
    purpose: str | None = Field(default=None, max_length=200)


def _clean_lead_fields(v: list[LeadCaptureField] | None) -> list[LeadCaptureField] | None:
    if v is None:
        return v
    cleaned = [f for f in v if f.label.strip()]
    seen_keys: set[str] = set()
    deduped = []
    for f in cleaned:
        if f.key in seen_keys:
            continue
        seen_keys.add(f.key)
        deduped.append(f)
    return deduped[:MAX_LEAD_CAPTURE_FIELDS] or None


def _clean_quick_questions(v: list[QuickQuestion] | None) -> list[QuickQuestion] | None:
    if v is None:
        return v
    cleaned = [q for q in v if q.question.strip()]
    return cleaned[:MAX_QUICK_QUESTIONS] or None


def _clean_allowed_domains(v: list[str] | None) -> list[str] | None:
    if v is None:
        return None
    from widget_domains import MAX_ALLOWED_DOMAINS, normalize_domain

    cleaned: list[str] = []
    for entry in v:
        domain = normalize_domain(entry)
        if domain is None:
            raise ValueError(f"'{entry}' is not a valid website domain (example: myshop.com)")
        if domain not in cleaned:
            cleaned.append(domain)
    if len(cleaned) > MAX_ALLOWED_DOMAINS:
        raise ValueError(f"You can add up to {MAX_ALLOWED_DOMAINS} websites per chatbot")
    return cleaned


class AgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    channel: AgentChannel = "website"
    tone: str = Field(min_length=1, max_length=255)
    rules: str = ""
    business_hours: dict | None = None
    welcome_message: str | None = None
    brand_color: str | None = None
    avatar_preset: str | None = None
    lead_capture_fields: list[LeadCaptureField] | None = None
    quick_questions: list[QuickQuestion] | None = None
    allowed_domains: list[str] | None = None

    @field_validator("allowed_domains")
    @classmethod
    def validate_allowed_domains(cls, v: list[str] | None) -> list[str] | None:
        return _clean_allowed_domains(v)

    @field_validator("brand_color")
    @classmethod
    def validate_color(cls, v: str | None) -> str | None:
        if v is not None and not _HEX_RE.match(v):
            raise ValueError("brand_color must be a 6-digit hex colour like #4f46e5")
        return v

    @field_validator("avatar_preset")
    @classmethod
    def validate_preset(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_PRESETS:
            raise ValueError(f"avatar_preset must be one of: {', '.join(sorted(VALID_PRESETS))}")
        return v

    @field_validator("lead_capture_fields")
    @classmethod
    def validate_lead_capture_fields(cls, v: list[LeadCaptureField] | None) -> list[LeadCaptureField] | None:
        return _clean_lead_fields(v)

    @field_validator("quick_questions")
    @classmethod
    def validate_quick_questions(cls, v: list[QuickQuestion] | None) -> list[QuickQuestion] | None:
        return _clean_quick_questions(v)


class AgentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    channel: AgentChannel | None = None
    tone: str | None = Field(default=None, min_length=1, max_length=255)
    rules: str | None = None
    business_hours: dict | None = None
    welcome_message: str | None = None
    brand_color: str | None = None
    avatar_preset: str | None = None
    # Only allowed to be set to None here (clears a custom avatar).
    # To upload a new avatar, use POST /api/agents/{id}/avatar.
    avatar_url: str | None = None
    lead_capture_fields: list[LeadCaptureField] | None = None
    quick_questions: list[QuickQuestion] | None = None
    allowed_domains: list[str] | None = None
    setup_completed: bool | None = None
    paused: bool | None = None
    # Country whose phone numbers lead capture accepts (e.g. "IN", "US", or "ANY").
    phone_region: str | None = None
    # Shown to customers while paused. Empty / null falls back to the default message.
    paused_message: str | None = Field(default=None, max_length=600)

    @field_validator("phone_region")
    @classmethod
    def validate_phone_region(cls, v: str | None) -> str | None:
        from lead_validation import PHONE_REGIONS

        if v is None:
            return v
        v = v.strip().upper()
        if v not in PHONE_REGIONS:
            raise ValueError("Unsupported phone country")
        return v

    @field_validator("paused_message")
    @classmethod
    def clean_paused_message(cls, v: str | None) -> str | None:
        return (v or "").strip() or None

    @field_validator("allowed_domains")
    @classmethod
    def validate_allowed_domains(cls, v: list[str] | None) -> list[str] | None:
        return _clean_allowed_domains(v)

    @field_validator("brand_color")
    @classmethod
    def validate_color(cls, v: str | None) -> str | None:
        if v is not None and not _HEX_RE.match(v):
            raise ValueError("brand_color must be a 6-digit hex colour like #4f46e5")
        return v

    @field_validator("avatar_preset")
    @classmethod
    def validate_preset(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_PRESETS:
            raise ValueError(f"avatar_preset must be one of: {', '.join(sorted(VALID_PRESETS))}")
        return v

    @field_validator("lead_capture_fields")
    @classmethod
    def validate_lead_capture_fields(cls, v: list[LeadCaptureField] | None) -> list[LeadCaptureField] | None:
        return _clean_lead_fields(v)

    @field_validator("quick_questions")
    @classmethod
    def validate_quick_questions(cls, v: list[QuickQuestion] | None) -> list[QuickQuestion] | None:
        return _clean_quick_questions(v)

    @field_validator("avatar_url")
    @classmethod
    def no_raw_avatar_url(cls, v: str | None) -> str | None:
        if v is not None:
            raise ValueError("To set a custom avatar use POST /api/agents/{id}/avatar. Send null to clear.")
        return v


class SetupItem(BaseModel):
    """One thing an agent needs to be fully set up. `id` is also the dashboard step that fixes it."""

    id: str
    label: str
    action: str
    done: bool


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    name: str
    channel: str
    tone: str
    rules: str
    business_hours: dict | None
    welcome_message: str | None
    brand_color: str | None
    avatar_preset: str | None
    avatar_url: str | None
    lead_capture_fields: list[LeadCaptureField] | None
    quick_questions: list[QuickQuestion] | None
    allowed_domains: list[str] | None
    setup_completed: bool = False
    paused: bool = False
    paused_message: str | None = None
    phone_region: str = "IN"
    # True when the agent can actually receive customers: always for the website widget, and for
    # WhatsApp / Messenger / Instagram only once the account is linked. Computed, not stored.
    channel_connected: bool = False
    # What is done / still missing, so the dashboard can say what to finish. Computed, not stored.
    setup_checklist: list[SetupItem] = []


class ChatRequest(BaseModel):
    agent_id: str
    visitor_id: str = Field(min_length=1, max_length=255)
    message: str = Field(min_length=1, max_length=4000)
    # Public widget calls identify their tenant with this (never the internal
    # tenant_id). Authenticated dashboard "test chat" calls omit it and use
    # the caller's own tenant instead.
    widget_key: str | None = None
    # Dashboard "Test chat" only: which channel to simulate (prompt style, lead
    # behaviour). Ignored for public widget calls, which always use the agent's own channel.
    simulate_channel: Literal["website", "whatsapp", "instagram", "messenger"] | None = None


class ToolCallOut(BaseModel):
    name: str
    arguments: dict
    result: dict


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    # Only populated for dashboard test chats (simulated tool calls + how knowledge was used).
    tool_calls: list[ToolCallOut] | None = None
    knowledge_mode: str | None = None


class ChatHistoryMessage(BaseModel):
    sender: Literal["visitor", "agent"]
    text: str
    id: str | None = None
    # True for replies a person at the business typed in the dashboard (the widget tracks these for live delivery).
    human: bool = False
    created_at: datetime | None = None


class ChatPollMessage(BaseModel):
    id: str
    text: str
    created_at: datetime


class ChatPollResponse(BaseModel):
    """Human replies the widget has not shown yet, plus whether a person has taken over the chat."""

    messages: list[ChatPollMessage]
    human_mode: bool = False


class ChatHistoryResponse(BaseModel):
    """Returned by the public GET /api/chat/history endpoint the widget uses
    to redraw a returning visitor's conversation after a page reload."""

    messages: list[ChatHistoryMessage]


class AgentUsageOut(BaseModel):
    agent_id: str
    agent_name: str
    tokens_this_month: int


class UsageSummaryOut(BaseModel):
    agents: list[AgentUsageOut]
    total_tokens_this_month: int


class TenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    plan: str
    widget_key: str
    created_at: datetime


class WidgetConfigOut(BaseModel):
    """Returned by the public GET /api/widget/{agent_id}/config endpoint."""

    bot_name: str
    welcome_message: str | None
    brand_color: str | None
    avatar_preset: str | None
    avatar_url: str | None  # base64 data-URI, or null
    lead_capture_fields: list[LeadCaptureField]
    quick_questions: list[QuickQuestion] | None
    # When true the widget shows `paused_message` and takes no input.
    paused: bool = False
    paused_message: str | None = None
    # Lead capture is opt-in. `lead_capture_fields` holds only visible fields; `required` means the widget
    # shows the details form before the chat can start.
    lead_capture_enabled: bool = False
    lead_capture_required: bool = False
    phone_region: str = "IN"


class LeadCaptureRequest(BaseModel):
    """Body for the public POST /api/leads/capture endpoint.

    `answers` maps each configured field's `key` (from the agent's
    lead_capture_fields) to the visitor's submitted value — flexible enough
    for any custom field set, not just the classic name/email/phone.
    """

    agent_id: str
    widget_key: str
    visitor_id: str = Field(min_length=1, max_length=255)
    answers: dict[str, str] = Field(default_factory=dict)


class LeadCaptureResponse(BaseModel):
    conversation_id: str


class LeadOut(BaseModel):
    """A dashboard-safe view of a captured lead.

    The access token and message history never form part of this response.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    name: str | None
    email: str | None
    phone: str | None
    custom_fields: dict | None
    stage: str
    channel: str
    lead_score: str | None
    lead_score_reason: str | None
    conversation_summary: str | None = None
    # Messages the visitor sent. None = not counted for this response; 0 = lead was added without a chat.
    message_count: int | None = None
    created_at: datetime


class LeadPageOut(BaseModel):
    """One page of leads plus the counts the dashboard tiles need."""

    items: list[LeadOut]
    total: int  # leads matching the current filters
    counts: dict[str, int]  # Hot / Warm / Cold / All, for the selected channel


LEAD_STAGES = ("New", "Contacted", "Qualified", "Won", "Lost")
LEAD_SCORES = ("Hot", "Warm", "Cold")


class LeadUpdate(BaseModel):
    """Body for PATCH /api/leads/{id} -- lets the business owner fix a
    mistyped or corrected detail directly, without waiting for the visitor
    to mention it again in conversation."""

    name: str | None = Field(default=None, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    stage: str | None = None
    lead_score: str | None = None
    custom_fields: dict[str, str] | None = None

    @field_validator("lead_score")
    @classmethod
    def validate_score(cls, v: str | None) -> str | None:
        if v is not None and v not in LEAD_SCORES:
            raise ValueError(f"lead_score must be one of: {', '.join(LEAD_SCORES)}")
        return v

    @field_validator("stage")
    @classmethod
    def validate_stage(cls, v: str | None) -> str | None:
        if v is not None and v not in LEAD_STAGES:
            raise ValueError(f"stage must be one of: {', '.join(LEAD_STAGES)}")
        return v


class CrmCredentialUpdate(BaseModel):
    """Body for PUT /api/crm-credentials.

    A partial update: an omitted/blank field keeps whatever this tenant
    already had stored for it (so rotating just api_key doesn't blank out
    a previously-saved endpoint). At least one field must be non-blank.
    """

    endpoint: str | None = None
    api_key: str | None = None
    signing_secret: str | None = None


class CrmCredentialStatus(BaseModel):
    """Masked status only -- never the endpoint/api_key/signing_secret
    themselves."""

    configured: bool
    last_four: str | None = None
    rotated_at: str | None = None


class WhatsAppConnectRequest(BaseModel):
    """Body for POST /api/agents/{id}/whatsapp/connect.

    Two mutually exclusive ways to supply credentials:
    - `code`: the authorization code returned by Meta's Embedded Signup popup
      (production path) — exchanged server-side for a long-lived token.
    - `access_token`: a token obtained directly from the Meta dashboard
      (e.g. a test number's temporary token, or a System User token) — the
      manual/dev path used before whatsapp_business_management is approved.
    """

    code: str | None = None
    access_token: str | None = None
    phone_number_id: str = Field(min_length=1, max_length=64)
    waba_id: str = Field(min_length=1, max_length=64)
    display_phone_number: str | None = Field(default=None, max_length=32)
    # Only for a manual token that belongs to the customer's OWN Meta app: its app secret lets us
    # verify the webhooks Meta signs with it, and tells us to route the account's messages to us.
    app_secret: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def check_exactly_one_credential(self) -> "WhatsAppConnectRequest":
        if not self.code and not self.access_token:
            raise ValueError("Provide either 'code' (Embedded Signup) or 'access_token' (manual/test).")
        if self.code and self.access_token:
            raise ValueError("Provide only one of 'code' or 'access_token', not both.")
        if self.app_secret and not self.access_token:
            raise ValueError("'app_secret' only applies together with a manual 'access_token'.")
        return self


class WhatsAppConnectionOut(BaseModel):
    connected: bool
    display_phone_number: str | None = None
    phone_number_id: str | None = None
    waba_id: str | None = None
    connected_at: datetime | None = None


class MessengerConnectRequest(BaseModel):
    code: str | None = None
    access_token: str | None = None
    # From POST /messenger/pages: the customer picked page_id from that list.
    selection_token: str | None = None
    page_id: str = Field(min_length=1, max_length=64)
    page_name: str | None = Field(default=None, max_length=255)
    redirect_uri: str | None = None

    @model_validator(mode="after")
    def check_exactly_one_credential(self) -> "MessengerConnectRequest":
        provided = [value for value in (self.code, self.access_token, self.selection_token) if value]
        if len(provided) != 1:
            raise ValueError(
                "Provide exactly one of 'selection_token' (Page picker), 'code' (Facebook Login) "
                "or 'access_token' (manual/test)."
            )
        return self


class MessengerPagesRequest(BaseModel):
    code: str = Field(min_length=1)
    redirect_uri: str | None = None


class MessengerPageOption(BaseModel):
    id: str
    name: str | None = None


class MessengerPagesOut(BaseModel):
    selection_token: str
    pages: list[MessengerPageOption]


class MessengerConnectionOut(BaseModel):
    connected: bool
    page_id: str | None = None
    page_name: str | None = None
    connected_at: datetime | None = None


class InstagramConnectRequest(BaseModel):
    code: str | None = None
    access_token: str | None = None
    ig_account_id: str | None = Field(default=None, max_length=64)
    redirect_uri: str | None = None

    @model_validator(mode="after")
    def check_exactly_one_credential(self) -> "InstagramConnectRequest":
        if not self.code and not self.access_token:
            raise ValueError("Provide either 'code' (Instagram Login) or 'access_token' (manual/test).")
        if self.code and self.access_token:
            raise ValueError("Provide only one of 'code' or 'access_token', not both.")
        if self.access_token and not self.ig_account_id:
            raise ValueError("'ig_account_id' is required when connecting with a manual access_token.")
        return self


class InstagramConnectionOut(BaseModel):
    connected: bool
    ig_account_id: str | None = None
    ig_username: str | None = None
    connected_at: datetime | None = None
