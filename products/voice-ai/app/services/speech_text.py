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


# Scripts the calls never use: other Indian scripts (Devanagari, Bengali,
# Gurmukhi, Gujarati, Oriya, Telugu, Kannada, Malayalam, Sinhala), Arabic,
# Cyrillic, Thai and CJK/Japanese/Korean. Tamil (U+0B80-0BFF) and Latin stay.
_FOREIGN_SCRIPT_RE = re.compile(
    "[Ѐ-ӿ؀-ۿऀ-୿ఀ-෿฀-๿"
    "　-ヿ㐀-鿿가-힯豈-﫿＀-￯]+"
)


def strip_foreign_scripts(text: str) -> str:
    """Drop words in scripts other than Tamil/English before they are spoken.

    ClickUp (Harini): Tamil calls occasionally contained Chinese or Hindi
    words -- the model's slip, which the Tamil voice then read out."""
    if not text or not _FOREIGN_SCRIPT_RE.search(text):
        return text
    return re.sub(r"[ 	]{2,}", " ", _FOREIGN_SCRIPT_RE.sub(" ", text)).strip()


# Spoken Tamil numbers for counts said with a Tamil unit (months, weeks...).
_TAMIL_NUMBERS = {
    1: "ஒரு", 2: "ரெண்டு", 3: "மூணு", 4: "நாலு", 5: "அஞ்சு", 6: "ஆறு",
    7: "ஏழு", 8: "எட்டு", 9: "ஒன்பது", 10: "பத்து", 11: "பதினொரு", 12: "பன்னிரண்டு",
}
_ENGLISH_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
_TAMIL_UNIT = r"(?:மாசம்|மாசங்கள்|மாதம்|மாதங்கள்|வாரம்|வாரங்கள்|நாள்|நாட்கள்|வருஷம்|வருடம்|மணி\s*நேரம்)"
_NUMBER_BEFORE_TAMIL_UNIT_RE = re.compile(
    r"\b(\d{1,2}|" + "|".join(_ENGLISH_NUMBERS) + r")\s+(?=" + _TAMIL_UNIT + ")",
    re.IGNORECASE,
)


def _tamil_count(match: re.Match) -> str:
    raw = match.group(1).lower()
    number = int(raw) if raw.isdigit() else _ENGLISH_NUMBERS[raw]
    return f"{_TAMIL_NUMBERS[number]} " if number in _TAMIL_NUMBERS else match.group(0)


def tamil_counts(text: str) -> str:
    """"3 மாசம்" / "three மாசம்" -> "மூணு மாசம்".

    ClickUp (Janani): the Tamil voice said "three maasam" -- an English
    number in front of a Tamil unit. Spoken Tamil uses a Tamil number there."""
    return _NUMBER_BEFORE_TAMIL_UNIT_RE.sub(_tamil_count, text) if text else text


# Calls 295-298: "DigiDARA Technologies Pvt.ltd" was read out as "பப்லிக் எல்டிடி".
_COMPANY_SUFFIX_RE = re.compile(r"\b(?:Pvt\.?\s*Ltd|Pvt\.?\s*Limited|Private\s*Ltd)\.?(?=$|[\s,.;:!?)])", re.IGNORECASE)
_LTD_RE = re.compile(r"\b(?:Pvt|Ltd|LLP)\b\.?", re.IGNORECASE)


def spoken_company_suffix(text: str) -> str:
    """"Pvt.ltd" / "Pvt. Ltd." / "Pvt Ltd" -> "Private Limited" (and bare Pvt/Ltd/LLP)."""
    if not text:
        return text
    text = _COMPANY_SUFFIX_RE.sub("Private Limited", text)
    return _LTD_RE.sub(lambda m: {"pvt": "Private", "ltd": "Limited", "llp": "L L P"}[m.group(0).rstrip(".").lower()], text)


# Call 300: the model wrote "support@digidaratechnologies. com" (a space after the
# dot), so it was not recognised as an email and was read out as gibberish.
_BROKEN_EMAIL_RE = re.compile(r"(@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)\.\s+(com|in|org|net|co|io|ai)\b", re.IGNORECASE)


def to_speakable(text: str) -> str:
    """Rewrite phone numbers, emails and links for speech."""
    if not text:
        return text
    text = strip_foreign_scripts(text)
    text = spoken_company_suffix(text)
    text = _BROKEN_EMAIL_RE.sub(r"\1.\2", text)
    text = tamil_counts(text)
    text = _WHATSAPP_LINK_RE.sub("WhatsApp on the same number", text)
    text = _FORM_LINK_RE.sub("the registration form we can share with you", text)
    text = _EMAIL_RE.sub(lambda m: f"{m.group(1)} at {_say_domain(m.group(2))}", text)
    text = _URL_RE.sub(_say_url, text)
    text = _PHONE_RE.sub(_say_phone, text)
    return re.sub(r"[ \t]{2,}", " ", text)
