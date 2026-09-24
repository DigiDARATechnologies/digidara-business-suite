import re

# Short generic words only trigger a handoff when they're the ENTIRE (trimmed)
# message -- matching them as a substring of a longer message would
# false-trigger on unrelated content ("travel agent", "my human resources
# question"). Multi-word request phrases are specific enough to safely match
# anywhere in the message instead of requiring the whole message to equal one.
EXACT_PHRASES = {"agent", "human", "representative", "support"}

REQUEST_PHRASES = [
    "talk to a human", "talk to a person", "talk to someone", "talk to an agent",
    "speak to a human", "speak to a person", "speak to someone", "speak to an agent",
    "speak with a human", "speak with a person", "speak with someone", "speak with an agent",
    "connect me to a human", "connect me to a person", "connect me to an agent",
    "connect me with a human", "connect me with a person", "connect me with an agent",
    "live agent", "real person", "human agent", "human support",
    "customer service", "customer support agent",
    "i need a human", "i need a person", "i need an agent",
]

_REQUEST_PATTERN = re.compile(r"\b(?:" + "|".join(re.escape(p) for p in REQUEST_PHRASES) + r")\b")

HANDOFF_REPLY = "Thanks — I've handed this conversation to a person. A team member will reply as soon as possible."


def requests_handoff(text: str) -> bool:
    """Whether a visitor's message is asking to talk to a human instead of
    the AI. Deliberately conservative: bare short words (EXACT_PHRASES) only
    match when they're the entire message; longer, unambiguous request
    phrases (REQUEST_PHRASES) match anywhere within it, so "Can I speak to a
    human?" matches without "I'll ask my insurance agent" false-triggering.

    Tenant-configurable handoff terms are a separate, larger follow-up (needs
    a new agent setting + dashboard UI) -- this only widens the fixed,
    built-in phrase set to cover common real phrasing.
    """
    normalized = " ".join(text.casefold().split())
    trimmed = normalized.strip(" .!?,;:")
    if trimmed in EXACT_PHRASES:
        return True
    return bool(_REQUEST_PATTERN.search(normalized))
