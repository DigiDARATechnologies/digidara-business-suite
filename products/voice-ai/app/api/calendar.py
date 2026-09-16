"""Admin-only lifecycle controls for a tenant Google Calendar connection."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.auth import current_admin
from app.database.db import get_db
from app.services import calendar_service

router = APIRouter(prefix="/calendar", tags=["Calendar"])

class CalendarSelection(BaseModel):
    calendar_id: str = Field(min_length=1, max_length=255)
    timezone: str = Field(min_length=1, max_length=100)

def _error(exc: calendar_service.CalendarError):
    code = 401 if exc.category == "authentication_failure" else 409 if exc.category in {"unavailable", "not_connected"} else 422
    raise HTTPException(code, str(exc)) from exc

@router.get("/connection")
def get_connection(admin=Depends(current_admin), db=Depends(get_db)):
    return calendar_service.connection_status(db, admin["tenant_id"])

@router.post("/connect")
def connect(admin=Depends(current_admin), db=Depends(get_db)):
    try: return {"authorization_url": calendar_service.start_oauth(db, admin["tenant_id"])}
    except calendar_service.CalendarError as exc: _error(exc)

@router.get("/oauth/callback")
def oauth_callback(code: str = Query(min_length=1), state: str = Query(min_length=1), db=Depends(get_db)):
    try: return calendar_service.finish_oauth(db, code, state)
    except calendar_service.CalendarError as exc: _error(exc)

@router.get("/calendars")
def calendars(admin=Depends(current_admin), db=Depends(get_db)):
    try: return {"calendars": calendar_service.list_calendars(db, admin["tenant_id"])}
    except calendar_service.CalendarError as exc: _error(exc)

@router.put("/connection")
def choose_calendar(selection: CalendarSelection, admin=Depends(current_admin), db=Depends(get_db)):
    try: return calendar_service.select_calendar(db, admin["tenant_id"], selection.calendar_id, selection.timezone)
    except calendar_service.CalendarError as exc: _error(exc)

@router.delete("/connection")
def remove_connection(admin=Depends(current_admin), db=Depends(get_db)):
    calendar_service.disconnect(db, admin["tenant_id"])
    return {"message": "Google Calendar disconnected"}
