"""Turn reply text into something a phone voice can say naturally.

Text-to-speech engines read "+91-95004-06945" and "https://wa.me/919500406945"
literally; on call 228 (2026-10-01) the caller heard "1991-9500-406945" and a
character-by-character link. Only the audio is rewritten: transcripts keep the
original text.
"""

import re

_DIGIT_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]

_WHATSAPP_LINK_RE = re.compile(
    r"(?:\bWhatsApp\s+(?:us\s+)?(?:(?:via|at|on|using)\s+)?)?"
    r"\b(?:https?://)?(?:wa\.me|api\.whatsapp\.com)/[^\s<>()]*?(?=[.,;:!?)]*(?:\s|$))",
    re.IGNORECASE,
)
_FORM_LINK_RE = re.compile(
    r"\b(?:https?://)?(?:docs\.google\.com/forms|forms\.gle)/[^\s<>()]*?(?=[.,;:!?)]*(?:\s|$))",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"\b(?:https?://|www\.)[^\s<>()]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-]+)@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)\b")
# 10+ digits, optionally with a leading + and space/dash/dot separators.
_PHONE_RE = re.compile(r"(?<![\w+])\+?\d(?:[\s.-]?\d){9,14}(?!\w)")
_TRAILING_PUNCT = ".,;:!?)"


def _say_digits(digits: str) -> str:
    return " ".join(_DIGIT_WORDS[int(d)] for d in digits)


def _say_phone(match: re.Match) -> str:
    raw = match.group(0)
    groups = [g for g in re.split(r"[\s.-]+", raw.lstrip("+")) if g]
    if len(groups) == 1:
        digits = groups[0]
        # Indian numbers: country code, then 5 + 5 digits, read in groups.
        if len(digits) == 12 and digits.startswith("91"):
            groups = [digits[:2], digits[2:7], digits[7:]]
        elif len(digits) == 10:
            groups = [digits[:5], digits[5:]]
    spoken = ", ".join(_say_digits(g) for g in groups)
    return ("plus " if raw.startswith("+") else "") + spoken


def _say_domain(domain: str) -> str:
    return " dot ".join(part for part in domain.lower().split(".") if part)


def _say_url(match: re.Match) -> str:
    url = match.group(0)
    trailing = ""
    while url and url[-1] in _TRAILING_PUNCT:
        trailing = url[-1] + trailing
        url = url[:-1]
    rest = re.sub(r"^(?:https?://)?(?:www\.)?", "", url, flags=re.IGNORECASE)
    host, _, path = rest.partition("/")
    spoken = _say_domain(host)
    first_segment = path.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if first_segment and re.fullmatch(r"[A-Za-z-]{2,30}", first_segment):
        spoken += " slash " + first_segment.replace("-", " ")
    return spoken + trailing


def speakable_links(text: str) -> str:
    """Rewrite only links and emails, keeping digits as written.

    For knowledge text given to the model itself: English calls use OpenAI's
    own voice, with no text step for to_speakable to run on, so a raw
    "https://wa.me/919500406945" in the knowledge base was read out character
    by character (call 235, 2026-10-04) despite the prompt saying not to.
    """
    if not text:
        return text
    text = _WHATSAPP_LINK_RE.sub("WhatsApp on the same number", text)
    text = _FORM_LINK_RE.sub("the registration form we can share with you", text)
    text = _EMAIL_RE.sub(lambda m: f"{m.group(1)} at {_say_domain(m.group(2))}", text)
    text = _URL_RE.sub(_say_url, text)
    return re.sub(r"[ 	]{2,}", " ", text)


def to_speakable(text: str) -> str:
    """Rewrite phone numbers, emails and links for speech."""
    if not text:
        return text
    text = _WHATSAPP_LINK_RE.sub("WhatsApp on the same number", text)
    text = _FORM_LINK_RE.sub("the registration form we can share with you", text)
    text = _EMAIL_RE.sub(lambda m: f"{m.group(1)} at {_say_domain(m.group(2))}", text)
    text = _URL_RE.sub(_say_url, text)
    text = _PHONE_RE.sub(_say_phone, text)
    return re.sub(r"[ \t]{2,}", " ", text)
