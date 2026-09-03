"""DigiDARA Technologies Pvt Ltd company holidays (Trichy office).

Holiday calendar period: April 2026 through March 2027.
"""

from datetime import date, datetime


COMPANY_HOLIDAYS = [
    {
        "date": "2026-04-14",
        "name": "Tamil New Year",
        "type": "National + State",
    },
    {
        "date": "2026-05-01",
        "name": "International Labour Day (May Day)",
        "type": "National",
    },
    {
        "date": "2026-08-15",
        "name": "Independence Day",
        "type": "National",
    },
    {
        "date": "2026-09-14",
        "name": "Vinayagar Chaturthi (Ganesh Chaturthi)",
        "type": "Tamil Nadu Festival",
    },
    {
        "date": "2026-10-02",
        "name": "Gandhi Jayanti",
        "type": "National",
    },
    {
        "date": "2026-10-20",
        "name": "Ayudha Puja / Saraswati Puja",
        "type": "Tamil Nadu Festival",
    },
    {
        "date": "2026-11-08",
        "name": "Deepavali / Diwali (Observed - Nov 1 falls on Sunday)",
        "type": "Major Festival",
    },
    {
        "date": "2026-12-25",
        "name": "Christmas Holiday",
        "type": "National",
    },
    {
        "date": "2027-01-01",
        "name": "New Year Day",
        "type": "National",
    },
    {
        "date": "2027-01-14",
        "name": "Thai Pongal",
        "type": "Tamil Nadu State Holiday",
    },
    {
        "date": "2027-01-26",
        "name": "Republic Day",
        "type": "National",
    },
]


def as_date(value):
    """Convert supported date values to a date without timezone side effects."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value:
        try:
            return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return None
    return None


def get_company_holiday(value):
    """Return the declared company holiday for a date, if one exists."""
    target = as_date(value)
    if not target:
        return None
    for holiday in COMPANY_HOLIDAYS:
        if as_date(holiday.get("date")) == target:
            return {
                **holiday,
                "day": target.strftime("%A"),
                "is_working_day": False,
            }
    return None


def get_company_holidays(start_date=None, end_date=None):
    """Return declared holidays in an optional inclusive date range."""
    start = as_date(start_date)
    end = as_date(end_date)
    holidays = []
    for holiday in COMPANY_HOLIDAYS:
        holiday_date = as_date(holiday.get("date"))
        if not holiday_date:
            continue
        if start and holiday_date < start:
            continue
        if end and holiday_date > end:
            continue
        holidays.append({
            **holiday,
            "day": holiday_date.strftime("%A"),
            "is_working_day": False,
        })
    return sorted(holidays, key=lambda item: item["date"])


def company_holiday_dates(start_date=None, end_date=None):
    return {
        as_date(holiday["date"])
        for holiday in get_company_holidays(start_date, end_date)
    }
