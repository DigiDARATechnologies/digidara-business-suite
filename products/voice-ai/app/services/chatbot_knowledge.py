"""Chatbot Knowledge: the static "how to use this app" reference for the
floating dashboard assistant ("Ask DigiDara" widget).

Deliberately named and kept distinct from the *business* knowledge base
pages/data — "Knowledge Base" (DigiDARA's own seed content,
`knowledge_base.py`/`knowledge_base_ta.py`) and "My Knowledge Base" (each
tenant's own uploaded `knowledge_chunks`). Those power the outbound
calling AI's answers about a business's products/courses/pricing. Chatbot
Knowledge powers a different, generic surface: platform-usage questions
("how do I create a calling number", "how do I launch a campaign") for any
tenant's users. Grounding the widget in a tenant's or DigiDARA's own
business content would be the wrong knowledge for that job, and would leak
one tenant's content into another's in-app help answers — so this file
describes only the app's own UI/workflow, never any tenant's
business.
"""

from __future__ import annotations

CHATBOT_KNOWLEDGE_TOPICS: dict[str, str] = {
    "Overview": (
        "The Overview page (home) shows live totals for your organization only: "
        "total calls, answered calls, qualified leads, average AI response latency, "
        "language split, and per-campaign performance. All numbers come straight "
        "from your own call data, no sample records."
    ),
    "Customers": (
        "Customers page: click 'Add customer' to create one (name, email, phone, "
        "and preferred language). Per row: the phone icon starts a call immediately "
        "(choose a campaign first), the clock icon shows that customer's call "
        "history, the pencil edits their details, and the trash icon deletes them."
    ),
    "Campaigns": (
        "Campaigns page lists existing campaigns; 'New campaign' opens the builder. "
        "A campaign needs three things: a campaign name, an objective (what the "
        "call should accomplish), and an AI prompt (the sales script/instructions). "
        "AI disclosure, Tamil/English delivery, and factual safeguards are applied "
        "automatically — the prompt should describe the objective and any real "
        "offer facts, not invent fees or guarantees."
    ),
    "Live Calls": (
        "Live Calls shows calls currently in progress, refreshing every couple of "
        "seconds — live two-sided transcript, language, and response latency for "
        "each active call."
    ),
    "Call History": (
        "Call History lists every past call with status, duration, the full "
        "transcript, and an AI-generated summary; click a row for full call detail "
        "including recording and token/cost usage."
    ),
    "Bulk Calling": (
        "Bulk Calling starts a batch of calls from either a Google Sheet URL "
        "(results write back to the same sheet automatically) or an uploaded "
        "Excel/CSV file of customers — for an uploaded file, use the 'Download "
        "results' button after the batch finishes to get call outcomes as a file, "
        "since there's no live sheet to reopen for that path."
    ),
    "Leads": (
        "Leads (pipeline and lead scoring) are computed automatically from real "
        "call content and outcomes — hot/warm/cold tiers and a numeric score, no "
        "manual scoring needed."
    ),
    "Analytics": (
        "Analytics shows conversion rate, answer rate, qualified leads, and "
        "estimated provider spend, plus a per-campaign and per-customer breakdown."
    ),
    "Knowledge Base": (
        "Knowledge Base (DigiDARA's own workspace only) manages DigiDARA's own "
        "seed business content used on DigiDARA's outbound calls."
    ),
    "My Knowledge Base": (
        "My Knowledge Base is where your organization uploads its own product/"
        "business content — this is what your AI voice agent references on your "
        "own live calls to answer customer questions accurately. It's separate "
        "per organization; nothing you upload here is shared with other tenants."
    ),
    "Branches": (
        "My Knowledge Base also has a Branches card: add each office/branch "
        "(name, address, phone, timings). The voice agent always knows these, "
        "so callers asking 'where is your office?' get the right branch."
    ),
    "Playground": (
        "Playground lets you test a campaign by chatting with its AI before any "
        "real call. Pick a campaign (and optionally a customer for context), "
        "choose English or Tamil, then type what a customer would say. It uses "
        "the same campaign prompt and knowledge as live calls and remembers the "
        "test conversation; 'Clear chat' starts over. Each reply shows its "
        "response time in ms."
    ),
    "Inbound calls": (
        "To answer incoming calls, create a campaign with direction 'Inbound' "
        "(or 'Both') and pick your phone number from the dropdown. Calls to "
        "that number are answered by the AI with that campaign's prompt and "
        "knowledge. 'Outbound' campaigns are used for calling customers."
    ),
    "Ask DigiDara assistant": (
        "The Ask DigiDara button (bottom right) is this assistant. It explains "
        "how to use the app and answers questions about your own workspace "
        "data: calls (today, this week, by campaign/direction), leads, "
        "customers, campaigns, usage and billing. It is read-only. Admins see "
        "customer details; admins choose in Settings whether other roles can "
        "too. 'New chat' starts a fresh conversation."
    ),
    "Sign in & password": (
        "Sign in with your workspace ID, email and password. 'Forgot password?' "
        "on the sign-in page emails a one-time reset link (valid for a short "
        "time); resetting signs you out on every device."
    ),
    "Integrations": (
        "Integrations shows which external services (Plivo, OpenAI, Google "
        "Sheets, etc.) are configured for your account."
    ),
    "Calling Number": (
        "To get your own dedicated outbound calling number: first submit your "
        "business KYC details (business name, registered address, GST/"
        "registration documents) for Plivo's compliance approval. Once approved, "
        "pick a specific number from the 080 (Bangalore) or 022 (Mumbai) prefix — "
        "these read as trusted local landlines so customers are more likely to "
        "answer, which is why the choice is limited to those two prefixes."
    ),
    "Team & Roles": (
        "Team & Roles: 'Add team member' creates an account with full name, "
        "email, a temporary password, and a role — Agent (day-to-day access to "
        "customers, campaigns, calls, and leads) or Administrator (also gets "
        "billing, integrations, and security settings)."
    ),
    "Usage & Billing": (
        "Usage & Billing shows your plan/subscription and cache-aware OpenAI cost "
        "estimates plus recorded Plivo costs, broken down by customer. Provider "
        "invoices remain the authoritative billing record."
    ),
    "Security": "Security Center shows runtime security configuration status without exposing secrets.",
    "Audit Logs": "Audit Logs lists security-relevant account events (admin creation, org renames, etc.).",
    "Settings": (
        "Settings covers your organization's display name, the light/dark "
        "theme toggle (the sun/moon button in the top bar, saved per browser), "
        "and (admins) which roles may see customer details in the assistant."
    ),
}


def build_chatbot_knowledge() -> str:
    """A compact reference covering every page, for the assistant prompt.

    Returned as one block (not filtered to the current page) because a user
    may ask about a different feature than the page they're currently on.
    """
    return "\n".join(f"- {title}: {text}" for title, text in CHATBOT_KNOWLEDGE_TOPICS.items())
