import re

# Same pattern routers/auth.py uses for account signup emails -- kept in
# sync rather than imported from there since that one lives in a router
# module for a different, authenticated flow.
#
# The lookahead requires the domain label right after "@" (up to the first
# dot) to contain a letter, not just the TLD -- otherwise "987654321@23.com"
# passes as "valid" despite an all-digit domain no real business would have,
# which is exactly the kind of mistyped/garbage value this is meant to catch.
_EMAIL_RE = re.compile(r"^[^@\s]+@(?=[^.\s@]*[A-Za-z])[^@\s]+\.[A-Za-z]{2,}$")

# Strips common formatting (spaces, dashes, parens, dots) before checking an
# optional leading + and 7-15 digits -- generous enough for real-world
# international numbers without a full phone-number library, while still
# rejecting non-numeric garbage like "letters-only-phone".
_PHONE_FORMATTING_RE = re.compile(r"[\s\-().]")
_PHONE_DIGITS_RE = re.compile(r"^\+?\d{7,15}$")

# A person's name should contain at least one letter -- catches a visitor
# mistakenly typing a phone number or other digits into a "name" field.
_HAS_LETTER_RE = re.compile(r"[A-Za-z]")


def is_valid_email(value: str) -> bool:
    return bool(_EMAIL_RE.match(value.strip()))


def is_valid_name(value: str) -> bool:
    return bool(_HAS_LETTER_RE.search(value))


def looks_like_question(value: str) -> bool:
    """Whether a lead-capture answer looks like the visitor asking something
    instead of answering -- e.g. a question sent while the bot is waiting
    for an address should be re-prompted, not silently stored as the address.
    """
    trimmed = value.strip()
    if trimmed.endswith("?"):
        return True
    first_word = trimmed.split(" ", 1)[0].lower().strip("?.,!") if trimmed else ""
    return first_word in {
        "what", "why", "how", "when", "where", "who", "which",
        "can", "could", "do", "does", "is", "are", "will", "would",
    }


def normalize_phone(value: str) -> str | None:
    """Returns a normalized phone number (formatting stripped) if `value`
    looks like a real phone number, else None."""
    cleaned = _PHONE_FORMATTING_RE.sub("", value.strip())
    return cleaned if _PHONE_DIGITS_RE.match(cleaned) else None
