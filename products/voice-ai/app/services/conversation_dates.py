"""Explicit past-date checks for a turn; no relative-date guessing."""
import re
import calendar
from datetime import date
from datetime import datetime
from zoneinfo import ZoneInfo

def past_date_mentions(text, *, today=None):
    today=today or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    past = []
    patterns=[(r"\b\d{4}-\d{2}-\d{2}\b","%Y-%m-%d"),
              (r"\b\d{1,2}/\d{1,2}/\d{4}\b","%d/%m/%Y"),
              (r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b","%d %B %Y")]
    for pattern,fmt in patterns:
        for match in re.finditer(pattern,text or "",re.I):
            try: day=datetime.strptime(match.group(),fmt).date()
            except ValueError:continue
            if day < today:
                past.append(day.isoformat())
    months = {name.casefold(): m for m in range(1,13)
              for name in (calendar.month_name[m], calendar.month_abbr[m])}
    months.update({name: m for m,name in enumerate((
        "ஜனவரி","பிப்ரவரி","மார்ச்","ஏப்ரல்","மே","ஜூன்","ஜூலை",
        "ஆகஸ்ட்","செப்டம்பர்","அக்டோபர்","நவம்பர்","டிசம்பர்"),1)})
    pattern = r"(?<!\w)(" + "|".join(re.escape(x) for x in sorted(months,key=len,reverse=True)) + r")\s+(20\d{2})(?!\d)"
    for match in re.finditer(pattern,text or "",re.I):
        month,year=months[match[1].casefold()],int(match[2])
        if date(year,month,calendar.monthrange(year,month)[1]) < today:
            past.append(f"{year:04d}-{month:02d}")
    return list(dict.fromkeys(past))


def past_date_instruction(text, *, today=None):
    today=today or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    past = past_date_mentions(text,today=today)
    if not past:
        return ""
    return (f"DATE VALIDATION: {past[0]} is in the past relative to {today.isoformat()}. "
            "For an upcoming trip/event or callback, explain this briefly and ask ONLY which future date was intended. "
            "Do not ask passenger count or another qualification question in the same reply. "
            "Never offer two past years as choices, accept the date as bookable, or silently change the year. "
            "If already explained and the caller repeats it, ask once whether this concerns a past booking "
            "or a new trip; do not loop on the same year question. If clearly discussing a past booking/complaint, "
            "preserve it as historical only.")
