"""Explicit past-date checks for a turn; no relative-date guessing."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

def past_date_instruction(text, *, today=None):
    today=today or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    patterns=[(r"\b\d{4}-\d{2}-\d{2}\b","%Y-%m-%d"),
              (r"\b\d{1,2}/\d{1,2}/\d{4}\b","%d/%m/%Y"),
              (r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b","%d %B %Y")]
    for pattern,fmt in patterns:
        for match in re.finditer(pattern,text or "",re.I):
            try: day=datetime.strptime(match.group(),fmt).date()
            except ValueError:continue
            if day < today:
                return (f"DATE VALIDATION: {day.isoformat()} is in the past relative to {today.isoformat()}. "
                        "For an upcoming trip/event or callback, ask which future date was intended before discussing packages; "
                        "do not accept it or silently change the year. If clearly discussing a past booking/complaint, preserve it as historical only.")
    return ""
