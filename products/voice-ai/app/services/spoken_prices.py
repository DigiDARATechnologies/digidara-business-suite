"""Write prices the way they should be SPOKEN on a phone call.

25 Nov 2026: callers could not understand prices said by the AI voice.
Gemini Live turns text straight into speech, so a knowledge base price such
as "₹1,20,000/-" was read out with the symbol, the Indian comma grouping
and the "/-" left for the model to guess at. Prices are rewritten into
plain English number words ("one lakh twenty thousand rupees") BEFORE the
model sees them -- the business chose English number words for Tamil calls
too, as that is how prices are usually said on the phone.

Only amounts marked as money (₹, Rs, INR, ரூ, rupees, ரூபாய், /-) are touched,
so phone numbers, dates, years and counts are left exactly as written.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def _under_thousand(n: int) -> str:
    words = []
    if n >= 100:
        words.append(f"{_ONES[n // 100]} hundred")
        n %= 100
    if n >= 20:
        words.append(_TENS[n // 10] + (f"-{_ONES[n % 10]}" if n % 10 else ""))
    elif n:
        words.append(_ONES[n])
    return " ".join(words)


def number_words(n: int) -> str:
    """Indian number system in English words: 120000 -> 'one lakh twenty thousand'."""
    if n == 0:
        return "zero"
    parts = []
    for size, name in ((10_000_000, "crore"), (100_000, "lakh"), (1000, "thousand")):
        if n >= size:
            parts.append(f"{number_words(n // size)} {name}")
            n %= size
    if n:
        parts.append(_under_thousand(n))
    return " ".join(parts)


_MULTIPLIERS = {
    "k": 1000, "thousand": 1000,
    "l": 100_000, "lac": 100_000, "lacs": 100_000, "lakh": 100_000, "lakhs": 100_000,
    "cr": 10_000_000, "crore": 10_000_000, "crores": 10_000_000,
}
_PER = {"month": "month", "mo": "month", "year": "year", "yr": "year", "annum": "year",
        "day": "day", "person": "person", "head": "person", "student": "student",
        "session": "session", "hour": "hour", "hr": "hour"}

_NUM = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_MULT = r"(?:\s?(?:k|K|L|cr|Cr|thousand|lakhs?|lacs?|crores?)\b)?"
_AMOUNT = rf"(?:{_NUM}){_MULT}"
_NOT_TAMIL = r"(?<![஀-௿])"
_PREFIX = rf"(?:₹|\bRs\.?|\bINR\b|{_NOT_TAMIL}ரூ\.?)"
_SUFFIX = r"(?:/-|\s?(?:rupees?\b|Rupees?\b|ரூபாய்|Rs\b\.?|INR\b))"
_RANGE = r"\s?(?:-|–|to)\s?"
_PER_RE = r"(?:\s?(?:/|per\s)\s?(?P<per>month|mo|year|yr|annum|day|person|head|student|session|hour|hr)\b)?"

_PRICE = re.compile(
    rf"(?:{_PREFIX}\s?(?P<a>{_AMOUNT})(?:{_RANGE}(?:{_PREFIX}\s?)?(?P<b>{_AMOUNT}))?(?:/-|\s?(?:rupees?|Rupees?)\b)?"
    rf"|(?<![\w.,])(?P<c>{_AMOUNT})(?:{_RANGE}(?P<d>{_AMOUNT}))?{_SUFFIX}(?:/-)?)"
    rf"{_PER_RE}"
)


def _amount_words(text: str) -> tuple[str, bool] | None:
    """('forty-five thousand', is_one) for one amount, or None if unreadable."""
    match = re.fullmatch(rf"({_NUM})\s?([A-Za-z]+)?", text.strip())
    if not match:
        return None
    try:
        value = Decimal(match.group(1).replace(",", ""))
    except InvalidOperation:
        return None
    unit = (match.group(2) or "").lower()
    value *= _MULTIPLIERS.get(unit, 1)
    rupees = int(value)
    paise = int(((value - rupees) * 100).to_integral_value())
    words = number_words(rupees)
    if paise:
        return f"{words} rupees and {number_words(paise)} paise", False
    return words, rupees == 1


def _speak(match: re.Match) -> str:
    first, second = match.group("a") or match.group("c"), match.group("b") or match.group("d")
    low = _amount_words(first)
    high = _amount_words(second) if second else None
    if low is None or (second and high is None):
        return match.group(0)
    if high:
        spoken = f"{low[0]} to {high[0]}" + ("" if "paise" in high[0] else " rupees")
    else:
        spoken = low[0] + ("" if "paise" in low[0] else (" rupee" if low[1] else " rupees"))
    per = match.group("per")
    if per:
        spoken += f" per {_PER[per.lower()]}"
    return spoken


def spoken_prices(text: str | None) -> str:
    """Every money amount in ``text`` rewritten as spoken English words."""
    if not text:
        return text or ""
    return _PRICE.sub(_speak, text)
