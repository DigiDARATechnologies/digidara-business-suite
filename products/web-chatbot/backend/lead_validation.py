"""Validation of the details a lead gives, by the field type the owner chose.

* text   -- letters only (any language) plus spaces and . , ' - & ( ) /  -- never digits
* email  -- name@domain.tld, with a real domain and a 2+ letter ending (so "sanjay@gmail" fails)
* number -- digits only (optional decimals; thousands commas are ignored)
* phone  -- a real phone number for the business's chosen country (default India), stored as +E.164

Every place that accepts lead details (the AI's save_lead tool, the public capture endpoint and the
dashboard's lead editor) goes through `validate_field_value`, so they all behave the same.
"""
import re
import unicodedata

import phonenumbers

# Same pattern routers/auth.py uses for account signup emails.
#
# The lookahead requires the domain label right after "@" (up to the first
# dot) to contain a letter, not just the TLD -- otherwise "987654321@23.com"
# passes as "valid" despite an all-digit domain no real business would have.
_EMAIL_RE = re.compile(r"^[^@\s]+@(?=[^.\s@]*[A-Za-z])[^@\s]+\.[A-Za-z]{2,}$")

# A person's name should contain at least one letter -- used only for platform display names
# (Instagram/Messenger profiles), which may legitimately contain digits or emoji.
_HAS_LETTER_RE = re.compile(r"[A-Za-z]")

_TEXT_PUNCTUATION = set(" .,'’`-&()/")
_MAX_TEXT_CHARS = 200
_NUMBER_RE = re.compile(r"^\d+(\.\d+)?$")
_PHONE_FORMATTING_CHARS_RE = re.compile(r"[\s\-().]")
_PHONE_SHAPE_RE = re.compile(r"^\+?\d{6,15}$")

# Countries a business can accept phone numbers from. "ANY" accepts every country but then the
# number must start with + and the country code.
PHONE_REGIONS: dict[str, str] = {
    "IN": "India",
    "US": "United States",
    "CA": "Canada",
    "GB": "United Kingdom",
    "AE": "United Arab Emirates",
    "SA": "Saudi Arabia",
    "SG": "Singapore",
    "AU": "Australia",
    "NZ": "New Zealand",
    "DE": "Germany",
    "FR": "France",
    "ZA": "South Africa",
    "ANY": "Any country",
}
DEFAULT_PHONE_REGION = "IN"

# Indian mobile numbers: 10 digits starting 6-9 (landline STD numbers are not lead-capture material).
_INDIAN_MOBILE_RE = re.compile(r"^[6-9]\d{9}$")


def is_valid_email(value: str) -> bool:
    value = value.strip()
    return bool(_EMAIL_RE.match(value)) and len(value) <= 254 and ".." not in value


def is_valid_name(value: str) -> bool:
    """Loose check, for platform profile names only (see is_valid_text for what people type)."""
    return bool(_HAS_LETTER_RE.search(value))


def is_valid_text(value: str) -> bool:
    """Text field: letters (any language), spaces and common name punctuation -- no digits."""
    value = value.strip()
    if not value or len(value) > _MAX_TEXT_CHARS:
        return False
    categories = [unicodedata.category(ch) for ch in value]
    if not any(c.startswith("L") for c in categories):
        return False
    # L* = letters, M* = the combining marks Tamil/Hindi/Telugu etc. use inside words (so "அருண்" is fine).
    # Digits (Nd) and symbols/emoji are not in the allowed set.
    return all(c[0] in ("L", "M") or ch in _TEXT_PUNCTUATION for c, ch in zip(categories, value))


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


def normalize_number(value: str) -> str | None:
    """Digits only (optionally one decimal point). Thousands commas and spaces are dropped."""
    cleaned = value.strip().replace(",", "").replace(" ", "")
    return cleaned if _NUMBER_RE.match(cleaned) else None


def phone_region_label(region: str | None) -> str:
    return PHONE_REGIONS.get((region or DEFAULT_PHONE_REGION).upper(), "your country")


def phone_hint(region: str | None) -> str:
    """Short description of an acceptable phone number, for prompts and form hints."""
    region = (region or DEFAULT_PHONE_REGION).upper()
    if region == "IN":
        return "an Indian mobile number: 10 digits starting with 6, 7, 8 or 9 (a +91 prefix is fine)"
    if region == "ANY":
        return "an international number that starts with + and the country code, e.g. +44 7911 123456"
    return f"a valid {phone_region_label(region)} phone number"


def normalize_phone(value: str, region: str | None = DEFAULT_PHONE_REGION) -> str | None:
    """A phone number the visitor typed -> +E.164, or None if it is not a real number for `region`.

    Letters are never accepted. For a specific country the number must belong to that country (a
    +44 number is refused when the business accepts India only). "ANY" requires a leading +.
    """
    value = _PHONE_FORMATTING_CHARS_RE.sub("", value.strip())
    if not _PHONE_SHAPE_RE.match(value):  # digits with an optional leading + -- never letters
        return None
    region = (region or DEFAULT_PHONE_REGION).upper()
    if region not in PHONE_REGIONS:
        region = DEFAULT_PHONE_REGION
    try:
        if region == "ANY":
            if not value.startswith("+"):
                return None
            parsed = phonenumbers.parse(value, None)
        else:
            parsed = phonenumbers.parse(value, region)
    except phonenumbers.NumberParseException:
        return None

    if region == "IN":
        national = str(parsed.national_number)
        if parsed.country_code != 91 or not _INDIAN_MOBILE_RE.match(national) or len(set(national)) == 1:
            return None
    else:
        if not phonenumbers.is_valid_number(parsed):
            return None
        if region != "ANY":
            code = phonenumbers.country_code_for_region(region)
            if parsed.country_code != code:
                return None
            # +1 is shared by the US, Canada and others -- tell them apart.
            if code == 1 and phonenumbers.region_code_for_number(parsed) != region:
                return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


# Strips common formatting before checking an optional leading + and 7-15 digits. Only for numbers
# a messaging platform already verified (WhatsApp's own sender id), never for what a visitor types.
_PHONE_FORMATTING_RE = re.compile(r"[\s\-().]")
_PHONE_DIGITS_RE = re.compile(r"^\+?\d{7,15}$")


def normalize_verified_phone(value: str) -> str | None:
    cleaned = _PHONE_FORMATTING_RE.sub("", value.strip())
    return cleaned if _PHONE_DIGITS_RE.match(cleaned) else None


def validate_field_value(field_type: str, value: str, label: str, region: str | None = DEFAULT_PHONE_REGION) -> tuple[str | None, str | None]:
    """Check one answer against its field type. Returns (clean_value, None) or (None, error message).

    The error text is written for the visitor (and the AI that re-asks them), naming the field.
    """
    value = (value or "").strip()
    name = label or "This field"
    if field_type == "email":
        if not is_valid_email(value):
            return None, f"{name} must be a valid email address, like name@example.com."
        return value, None
    if field_type == "phone":
        phone = normalize_phone(value, region)
        if phone is None:
            return None, f"{name} must be a valid phone number: {phone_hint(region)}."
        return phone, None
    if field_type == "number":
        number = normalize_number(value)
        if number is None:
            return None, f"{name} must be a number: digits only, no letters or symbols."
        return number, None
    # text
    if looks_like_question(value):
        return None, f"That looked like a question rather than your {name.lower()} -- please answer with your {name.lower()}."
    if not is_valid_text(value):
        return None, f"{name} must be text only: letters, no numbers or special characters."
    return value, None
