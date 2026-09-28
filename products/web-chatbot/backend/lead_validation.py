import re

# Same pattern routers/auth.py uses for account signup emails -- kept in
# sync rather than imported from there since that one lives in a router
# module for a different, authenticated flow.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

# Strips common formatting (spaces, dashes, parens, dots) before checking an
# optional leading + and 7-15 digits -- generous enough for real-world
# international numbers without a full phone-number library, while still
# rejecting non-numeric garbage like "letters-only-phone".
_PHONE_FORMATTING_RE = re.compile(r"[\s\-().]")
_PHONE_DIGITS_RE = re.compile(r"^\+?\d{7,15}$")


def is_valid_email(value: str) -> bool:
    return bool(_EMAIL_RE.match(value.strip()))


def normalize_phone(value: str) -> str | None:
    """Returns a normalized phone number (formatting stripped) if `value`
    looks like a real phone number, else None."""
    cleaned = _PHONE_FORMATTING_RE.sub("", value.strip())
    return cleaned if _PHONE_DIGITS_RE.match(cleaned) else None
