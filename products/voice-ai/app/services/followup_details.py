"""Validate post-call callback details without creating appointments."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

def validate_followup_details(analysis, *, now=None, timezone="Asia/Kolkata"):
    result={"date":None,"time":None,"timezone":timezone,"status":None}
    if analysis.get("callback_requested") is False:
        return result
    if not (analysis.get("callback_requested") is True or analysis.get("lead_status")=="callback_requested" or ("callback_requested" not in analysis and analysis.get("followup_date") not in (None,"","N/A"))):
        return result
    result["status"]="requested"
    try:
        zone=ZoneInfo(timezone)
        now=now or datetime.now(zone)
        if now.tzinfo is None:now=now.replace(tzinfo=zone)
        day=datetime.strptime(str(analysis.get("followup_date") or ""),"%Y-%m-%d").date()
        if day < now.astimezone(zone).date():return result
        result["date"]=day.isoformat()
        clock=str(analysis.get("followup_time") or "")
        if re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",clock):
            due=datetime.fromisoformat(day.isoformat()+"T"+clock).replace(tzinfo=zone)
            if due >= now:
                result["time"]=clock
    except (ValueError,TypeError,KeyError):pass
    return result
