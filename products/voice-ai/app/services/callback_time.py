"""Read a callback day/time out of what the caller said (Tamil, Tanglish, English).

Call 318 (9 Oct 2026): the caller said "செவ்வாய் 10 மணி" (Tuesday 10 AM)
twice. The agent first called it unclear, then confirmed "Sunday morning" and
refused Sunday -- the model mixed up the Tamil weekday. The day and time are
now parsed here and handed to the model as a fact it must repeat exactly.
"""

from __future__ import annotations

import re
import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Optional

IST = timezone(timedelta(hours=5, minutes=30))

_WEEKDAYS = (
    # (weekday index, English name, Tamil name, spellings)
    (0, "Monday", "திங்கள்கிழமை", ("monday", "திங்கள்", "திங்கட்", "மண்டே", "மன்டே")),
    (1, "Tuesday", "செவ்வாய்க்கிழமை", ("tuesday", "செவ்வாய்", "டியூஸ்டே", "ட்யூஸ்டே", "டியூஸ்டே")),
    (2, "Wednesday", "புதன்கிழமை", ("wednesday", "புதன்", "வெட்னஸ்டே", "வென்ஸ்டே")),
    (3, "Thursday", "வியாழக்கிழமை", ("thursday", "வியாழன்", "வியாழக்", "தர்ஸ்டே", "தேர்ஸ்டே")),
    (4, "Friday", "வெள்ளிக்கிழமை", ("friday", "வெள்ளி", "பிரைடே", "ஃப்ரைடே", "ப்ரைடே")),
    (5, "Saturday", "சனிக்கிழமை", ("saturday", "சனிக்கிழமை", "சனி ", "சாட்டர்டே", "சேட்டர்டே")),
    (6, "Sunday", "ஞாயிற்றுக்கிழமை", ("sunday", "ஞாயிறு", "ஞாயிற்று", "சண்டே")),
)
_RELATIVE = (
    (2, ("day after tomorrow", "நாளை மறுநாள்", "நாளன்னைக்கு")),
    (1, ("tomorrow", "நாளைக்கு", "நாளை", "நாளைக்")),
    (0, ("today", "இன்னைக்கு", "இன்று", "இன்னிக்கு", "இந்நிக்கு", "இன்னக்கி", "இன்னைக்கி", "இன்னைக்கே", "innaiku", "inniku")),
)
_TAMIL_NUMBERS = {
    "ஒரு": 1, "ஒன்று": 1, "ரெண்டு": 2, "இரண்டு": 2, "மூணு": 3, "மூன்று": 3,
    "நாலு": 4, "நான்கு": 4, "அஞ்சு": 5, "ஐந்து": 5, "ஆறு": 6, "ஏழு": 7,
    "எட்டு": 8, "ஒன்பது": 9, "பத்து": 10, "பதினொரு": 11, "பதினொன்று": 11,
    "பன்னிரண்டு": 12,
}
_EVENING = ("evening", "afternoon", "night", "மாலை", "சாயங்காலம்", "மதியம்", "ராத்திரி", "இரவு", "ஈவினிங்")
_MORNING = ("morning", "காலை", "மார்னிங்")
_TIME_RE = re.compile(
    r"(\d{1,2})(?:[:.](\d{2}))?\s*(மணி|o'?clock|am(?![a-z])|pm(?![a-z])|a\.m|p\.m)", re.IGNORECASE,
)
_WORD_TIME_RE = re.compile(r"(" + "|".join(_TAMIL_NUMBERS) + r")\s*மணி")
_MONTH_NAMES = {
    name.casefold(): month for month in range(1, 13)
    for name in (calendar.month_name[month], calendar.month_abbr[month])
}
_MONTH_NAMES.update({name: month for month, name in enumerate((
    "ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை",
    "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்",
), 1)})


def _calendar_day(value: str, year: int) -> Optional[date]:
    months = "|".join(re.escape(name) for name in sorted(_MONTH_NAMES, key=len, reverse=True))
    for pattern in (
        rf"(?<!\w)({months})\s+(\d{{1,2}})(?:st|nd|rd|th|ஆம்|ம்)?(?:\s+(20\d{{2}}))?",
        rf"(?<!\w)(\d{{1,2}})(?:st|nd|rd|th|ஆம்|ம்)?\s+({months})(?:\s+(20\d{{2}}))?",
    ):
        found = re.search(pattern, value)
        if found:
            a, b, supplied_year = found.groups()
            month, day = (_MONTH_NAMES[a], int(b)) if a in _MONTH_NAMES else (_MONTH_NAMES[b], int(a))
            try:
                return date(int(supplied_year or year), month, day)
            except ValueError:
                return None
    return None


@dataclass(frozen=True)
class CallbackSlot:
    day: Optional[date]
    hour: Optional[int]
    minute: int = 0
    part_of_day: Optional[str] = None  # "morning" / "evening" when no hour

    def english(self) -> str:
        parts = []
        if self.day:
            parts.append(self.day.strftime("%A %d %b"))
        if self.hour is not None:
            h12 = self.hour % 12 or 12
            parts.append(f"{h12}:{self.minute:02d} {'AM' if self.hour < 12 else 'PM'}")
        elif self.part_of_day:
            parts.append(self.part_of_day)
        return ", ".join(parts)

    def tamil(self) -> str:
        parts = []
        if self.day:
            parts.append(_WEEKDAYS[self.day.weekday()][2])
        if self.hour is not None:
            h12 = self.hour % 12 or 12
            when = "காலை" if self.hour < 12 else ("மதியம்" if self.hour < 16 else "மாலை")
            parts.append(f"{when} {h12}" + (f":{self.minute:02d}" if self.minute else "") + " மணி")
        elif self.part_of_day:
            parts.append("காலை" if self.part_of_day == "morning" else "மாலை")
        return " ".join(parts)


def parse_callback_slot(text: str, now: Optional[datetime] = None) -> Optional[CallbackSlot]:
    value = f" {(text or '').lower()} "
    today = (now or datetime.now(IST)).astimezone(IST).date()

    day = None
    for offset, words in _RELATIVE:
        if any(word in value for word in words):
            day = today + timedelta(days=offset)
            break
    if day is None:
        for index, _en, _ta, words in _WEEKDAYS:
            if any(word in value for word in words):
                ahead = (index - today.weekday()) % 7
                day = today + timedelta(days=ahead or 7)
                break
    if day is None:
        day = _calendar_day(value, today.year)

    hour = minute = None
    suffix = ""
    match = _TIME_RE.search(value)
    if match:
        hour, minute = int(match.group(1)), int(match.group(2) or 0)
        suffix = match.group(3).replace(".", "")
    else:
        word = _WORD_TIME_RE.search(value)
        if word:
            hour, minute = _TAMIL_NUMBERS[word.group(1)], 0
    evening = any(w in value for w in _EVENING)
    evening = evening or suffix == "pm"
    morning = suffix == "am" or any(w in value for w in _MORNING)
    if hour is not None:
        if not 0 <= hour <= 23 or not 0 <= (minute or 0) <= 59:
            hour = minute = None
        elif hour < 12 and (evening or (not morning and 1 <= hour <= 6)):
            hour += 12

    if day is None and hour is None:
        return None
    part = None if hour is not None else ("evening" if evening else "morning" if morning else None)
    return CallbackSlot(day=day, hour=hour, minute=minute or 0, part_of_day=part)


def resolve_callback_slot(text: str, now: Optional[datetime] = None,
                          conversation_history=()) -> Optional[CallbackSlot]:
    slot = parse_callback_slot(text, now)
    # Only retain caller-provided values from the latest callback exchange.
    # Never mine travel/event dates or another call's memory for callback slots.
    prior = None
    callback_exchange = False
    for line in list(conversation_history)[-24:]:
        if not isinstance(line, str) or not line.startswith(("user: ", "assistant: ")):
            continue
        words = line.split(": ", 1)[1]
        if line.startswith("user: ") and words == text:
            continue
        callback_mentioned = bool(re.search(
            r"callback|call back|call me|follow.up|கால்பேக்|கால்ப்|கால்.*(?:பண்ண|செய்)",
            words, re.IGNORECASE,
        ))
        if callback_mentioned:
            callback_exchange = True
        elif line.startswith("assistant: ") and "?" in words and not re.search(
            r"^(?:what time|which (?:day|date)|what day|எந்த நாள்|எந்த நேரம்|எத்தனை மணி)",
            words.strip(), re.IGNORECASE,
        ):
            callback_exchange = False
            prior = None
        if callback_exchange and line.startswith("user: "):
            heard = parse_callback_slot(words, now)
            if heard:
                prior = CallbackSlot(
                    day=heard.day or (prior.day if prior else None),
                    hour=heard.hour if heard.hour is not None else (prior.hour if prior and not heard.part_of_day else None),
                    minute=heard.minute if heard.hour is not None else (prior.minute if prior else 0),
                    part_of_day=heard.part_of_day or (prior.part_of_day if prior else None),
                )
            elif not callback_mentioned and len(words.split()) > 5:
                callback_exchange = False
                prior = None
    if slot and prior and callback_exchange:
        slot = CallbackSlot(
            day=slot.day or prior.day,
            hour=slot.hour if slot.hour is not None else (None if slot.part_of_day else prior.hour),
            minute=slot.minute if slot.hour is not None else prior.minute,
            part_of_day=slot.part_of_day or prior.part_of_day,
        )
    return slot


def callback_slot_instruction(text: str, language: str, now: Optional[datetime] = None,
                              conversation_history=()) -> str:
    slot = resolve_callback_slot(text, now, conversation_history)
    if slot is None:
        return ""
    current = (now or datetime.now(IST)).astimezone(IST)
    if slot.day and (slot.day < current.date() or (
        slot.day == current.date() and slot.hour is not None
        and (slot.hour, slot.minute) <= (current.hour, current.minute)
    )):
        return ("The requested callback time has already passed in Asia/Kolkata. "
                "Do not confirm, save or promise that past slot, and do not silently move it to tomorrow. "
                "Ask once for a future day and time; keep the callback time unconfirmed until answered.")
    heard = slot.tamil() if language == "tamil" else slot.english()
    rule = (
        f"CALLBACK TIME HEARD: the caller just said \"{heard}\" ({slot.english()}). "
        "Use exactly this day and time; never change or translate the day into "
        "another day. "
    )
    if slot.day and (slot.hour is not None or slot.part_of_day):
        rule += "Confirm it as the caller's preference in one short sentence and do not ask for the time again. Do not announce a booking disclaimer."
    elif slot.day:
        rule += "Ask once for the time on that day."
    else:
        rule += "Ask once which day."
    return rule


def callback_preference_ack(text: str, language: str, conversation_history=(),
                            now: Optional[datetime] = None, previous_answer: str = "") -> Optional[str]:
    """Fast, grounded TTS for a pure callback preference, never an end gate.

    Mixed questions, corrections, refusals and unsupported language fall back
    to the model. No knowledge retrieval or live LLM is needed to repeat a
    complete date/time the caller just supplied.
    """
    if "?" in text:
        return None
    if len(_TIME_RE.findall(text)) + len(_WORD_TIME_RE.findall(text)) > 1:
        return None
    if sum(any(word in text.casefold() for word in words) for _, words in _RELATIVE) > 1:
        return None  # Ambiguous/multiple dates need model clarification.
    if not re.search(r"callback|call back|call me|கால்பேக்|கால்ப்|கால்.*(?:பண்ண|செய்)",
                     text + " " + previous_answer, re.IGNORECASE):
        return None
    tokens = re.findall(r"[a-z]+|[\u0b80-\u0bff]+", text.casefold())
    allowed = {
        "call", "me", "back", "callback", "please", "at", "on", "the", "to",
        "team", "ask", "tell", "okay", "ok", "yes", "sure", "pm", "am",
        "evening", "morning", "afternoon", "today", "tomorrow", "innaiku", "inniku",
        "சரி", "ஓகே", "கால்", "கால்பண்ண", "பண்ண", "பண்ணுங்க", "பண்ணணும்",
        "சொல்லுங்க", "இன்னைக்கு", "இந்நிக்கு", "இன்னிக்கு", "இன்று", "நாளை", "நாளைக்கு",
        "மாலை", "காலை", "மணிக்கு", "மணி", "க்கு", "இன்னைக்கி", "இன்னக்கி",
    }
    allowed.update(w for _, words in _RELATIVE for w in words if " " not in w)
    allowed.update(w for _, _, _, words in _WEEKDAYS for w in words if " " not in w)
    allowed.update(_MONTH_NAMES)
    if not tokens or any(t not in allowed for t in tokens):
        return None
    slot = resolve_callback_slot(text, now, conversation_history)
    if not slot or not slot.day or slot.hour is None:
        return None
    current = (now or datetime.now(IST)).astimezone(IST)
    if (slot.day, slot.hour, slot.minute) <= (current.date(), current.hour, current.minute):
        return None  # Let the model clarify a past callback preference.
    if language == "tamil":
        return f"{slot.tamil()} பேசணும்னு கேட்டிருக்கீங்க, குறிச்சுக்கிட்டேன். அந்த நேரத்துல பேச தயாரா இருங்க."
    if language == "english":
        return f"Your preferred callback time is noted: {slot.english()}. Please be available then."
    return None
