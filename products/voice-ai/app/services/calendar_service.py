"""Tenant-isolated Google Calendar OAuth and appointment workflow.

No service-account file, global CALENDAR_ID, or global credential fallback is
used here.  OAuth secrets live only in the existing encrypted tenant
credential envelope.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import base64
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import requests

from app.services import tenant_credentials_service as credentials

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_CALENDAR_URL = "https://www.googleapis.com/calendar/v3"
SCOPES = (
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.events.freebusy",
    "https://www.googleapis.com/auth/calendar.calendarlist.readonly",
)
ACTIVE = "connected"
REAUTH_REQUIRED = "reauthorization_required"


class CalendarError(Exception):
    def __init__(self, message: str, category: str = "provider_failure"):
        super().__init__(message)
        self.category = category


def _json_response(response, message: str) -> dict[str, Any]:
    if response.status_code not in (200, 201):
        raise CalendarError(message, "provider_failure")
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError) as exc:
        raise CalendarError(message, "provider_failure") from exc
    if not isinstance(payload, dict):
        raise CalendarError(message, "provider_failure")
    return payload


def _provider_event_id(idempotency_key: str) -> str:
    # Google event IDs permit lowercase base32hex. A deterministic ID makes a
    # retry after a process crash converge on the same Google event.
    return "d" + base64.b32hexencode(hashlib.sha256(idempotency_key.encode()).digest()).decode().lower().rstrip("=")


def _oauth_config() -> tuple[str, str, str]:
    client_id = (os.getenv("GOOGLE_CALENDAR_OAUTH_CLIENT_ID") or "").strip()
    client_secret = (os.getenv("GOOGLE_CALENDAR_OAUTH_CLIENT_SECRET") or "").strip()
    redirect_uri = (os.getenv("GOOGLE_CALENDAR_OAUTH_REDIRECT_URI") or "").strip()
    if not all((client_id, client_secret, redirect_uri)):
        raise CalendarError("Google Calendar OAuth is not configured", "configuration")
    if not redirect_uri.startswith("https://") and not redirect_uri.startswith("http://localhost"):
        raise CalendarError("Calendar OAuth redirect URI must be HTTPS", "configuration")
    return client_id, client_secret, redirect_uri


def _dt(value: str, timezone_name: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise CalendarError("A valid ISO-8601 appointment time is required", "invalid_time") from exc
    try:
        tz = ZoneInfo(timezone_name)
    except Exception as exc:
        raise CalendarError("The tenant calendar timezone is invalid", "invalid_timezone") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed.astimezone(tz)


def _store(db, tenant_id: int, values: dict[str, str]) -> None:
    credentials.set_credential(db, tenant_id, "google_calendar", values)


def connection_status(db, tenant_id: int) -> dict[str, Any]:
    stored = credentials.get_credential(db, tenant_id, "google_calendar") or {}
    return {
        "connected": bool(stored.get("refresh_token") and stored.get("calendar_id") and stored.get("status") == ACTIVE),
        "calendar_id": stored.get("calendar_id"),
        "timezone": stored.get("timezone"),
        "status": stored.get("status") or "not_connected",
        "failure_reason": stored.get("failure_reason") or None,
    }


def start_oauth(db, tenant_id: int) -> str:
    client_id, _secret, redirect_uri = _oauth_config()
    state = secrets.token_urlsafe(32)
    state_hash = hashlib.sha256(state.encode()).hexdigest()
    cur = db.cursor()
    cur.execute("""INSERT INTO calendar_oauth_states (tenant_id, state_hash, expires_at)
                   VALUES (%s,%s,DATE_ADD(NOW(), INTERVAL 10 MINUTE))""", (tenant_id, state_hash))
    db.commit()
    query = urlencode({"client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
                       "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent", "state": state})
    return f"{GOOGLE_AUTH_URL}?{query}"


def finish_oauth(db, code: str, state: str) -> dict[str, Any]:
    state_hash = hashlib.sha256(state.encode()).hexdigest()
    cur = db.cursor()
    cur.execute("""SELECT id, tenant_id FROM calendar_oauth_states WHERE state_hash=%s
                   AND used_at IS NULL AND expires_at > NOW() FOR UPDATE""", (state_hash,))
    row = cur.fetchone()
    if not row:
        raise CalendarError("OAuth state is invalid or expired", "authentication_failure")
    client_id, client_secret, redirect_uri = _oauth_config()
    try:
        response = requests.post(GOOGLE_TOKEN_URL, data={"code": code, "client_id": client_id,
            "client_secret": client_secret, "redirect_uri": redirect_uri, "grant_type": "authorization_code"}, timeout=15)
        payload = _json_response(response, "Google OAuth exchange failed")
    except (requests.RequestException, CalendarError) as exc:
        cur.execute("UPDATE calendar_oauth_states SET used_at=NOW() WHERE id=%s", (row["id"],))
        db.commit()
        raise CalendarError("Google OAuth exchange failed", "authentication_failure") from exc
    refresh_token = payload.get("refresh_token")
    if not refresh_token:
        raise CalendarError("Google did not issue a refresh token; reconnect with consent", "authentication_failure")
    access_token = payload.get("access_token") or ""
    calendars = _calendar_list(access_token)
    primary = next((item for item in calendars if item.get("primary")), calendars[0] if calendars else None)
    if not primary:
        raise CalendarError("No accessible Google calendar was returned", "provider_failure")
    values = {"refresh_token": refresh_token, "access_token": access_token,
        "access_token_expires_at": (datetime.now(timezone.utc) + timedelta(seconds=int(payload.get("expires_in") or 0))).isoformat(),
        "calendar_id": primary["id"], "timezone": primary.get("timeZone") or "UTC", "status": ACTIVE,
        "scopes": " ".join(SCOPES), "failure_reason": ""}
    _store(db, row["tenant_id"], values)
    cur.execute("UPDATE calendar_oauth_states SET used_at=NOW() WHERE id=%s", (row["id"],))
    db.commit()
    return connection_status(db, row["tenant_id"])


def _calendar_list(access_token: str) -> list[dict[str, Any]]:
    try:
        response = requests.get(f"{GOOGLE_CALENDAR_URL}/users/me/calendarList", headers={"Authorization": f"Bearer {access_token}"}, timeout=15)
        return _json_response(response, "Unable to retrieve Google calendars").get("items") or []
    except requests.RequestException as exc:
        raise CalendarError("Unable to retrieve Google calendars", "provider_failure") from exc


def list_calendars(db, tenant_id: int) -> list[dict[str, str]]:
    token = _access_token(db, tenant_id)
    return [{"id": item["id"], "summary": item.get("summary") or item["id"], "timezone": item.get("timeZone") or "UTC"}
            for item in _calendar_list(token)]


def select_calendar(db, tenant_id: int, calendar_id: str, timezone_name: str) -> dict[str, Any]:
    try: ZoneInfo(timezone_name)
    except Exception as exc: raise CalendarError("Invalid IANA timezone", "invalid_timezone") from exc
    available = {item["id"] for item in list_calendars(db, tenant_id)}
    if calendar_id not in available:
        raise CalendarError("Selected calendar is not accessible to this tenant connection", "authorization")
    stored = credentials.get_credential(db, tenant_id, "google_calendar") or {}
    stored.update({"calendar_id": calendar_id, "timezone": timezone_name, "status": ACTIVE, "failure_reason": ""})
    _store(db, tenant_id, stored)
    return connection_status(db, tenant_id)


def disconnect(db, tenant_id: int) -> None:
    credentials.delete_credential(db, tenant_id, "google_calendar")


def _access_token(db, tenant_id: int) -> str:
    stored = credentials.resolve_google_calendar_credentials(db, tenant_id)
    if not stored or stored.get("status") != ACTIVE:
        raise CalendarError("Calendar is not connected for this tenant", "not_connected")
    # A connection established before the FreeBusy scope was added cannot be
    # silently reused. Force the tenant through the OAuth consent flow again.
    if not set(SCOPES).issubset(set((stored.get("scopes") or "").split())):
        stored.update({"status": REAUTH_REQUIRED, "failure_reason": "scope_reauthorization_required"})
        _store(db, tenant_id, stored)
        raise CalendarError("Calendar authorization must be reconnected for the updated scopes", "authentication_failure")
    expiry = stored.get("access_token_expires_at") or ""
    try: expires = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
    except ValueError: expires = datetime.min.replace(tzinfo=timezone.utc)
    if stored.get("access_token") and expires > datetime.now(timezone.utc) + timedelta(seconds=60):
        return stored["access_token"]
    client_id, client_secret, _redirect = _oauth_config()
    try:
        response = requests.post(GOOGLE_TOKEN_URL, data={"client_id": client_id, "client_secret": client_secret,
            "refresh_token": stored["refresh_token"], "grant_type": "refresh_token"}, timeout=15)
        data = _json_response(response, "Calendar authorization must be reconnected")
    except (requests.RequestException, CalendarError):
        stored.update({"status": REAUTH_REQUIRED, "failure_reason": "refresh_failed", "access_token": "", "access_token_expires_at": ""})
        _store(db, tenant_id, stored)
        raise CalendarError("Calendar authorization must be reconnected", "authentication_failure")
    if not data.get("access_token"):
        raise CalendarError("Calendar authorization must be reconnected", "authentication_failure")
    stored.update({"access_token": data["access_token"],
        "access_token_expires_at": (datetime.now(timezone.utc)+timedelta(seconds=int(data.get("expires_in") or 0))).isoformat(), "failure_reason": ""})
    _store(db, tenant_id, stored)
    return stored["access_token"]


def check_availability(db, tenant_id: int, start_time: str, end_time: str) -> dict[str, Any]:
    stored = credentials.resolve_google_calendar_credentials(db, tenant_id)
    if not stored: raise CalendarError("Calendar is not connected for this tenant", "not_connected")
    start, end = _dt(start_time, stored["timezone"]), _dt(end_time, stored["timezone"])
    if end <= start: raise CalendarError("Appointment end must follow start", "invalid_time")
    token = _access_token(db, tenant_id)
    try:
        response = requests.post(f"{GOOGLE_CALENDAR_URL}/freeBusy", headers={"Authorization": f"Bearer {token}"}, json={
            "timeMin": start.isoformat(), "timeMax": end.isoformat(), "timeZone": stored["timezone"], "items": [{"id": stored["calendar_id"]}]}, timeout=15)
        calendar = _json_response(response, "Google free/busy check failed").get("calendars", {}).get(stored["calendar_id"])
    except requests.RequestException as exc:
        raise CalendarError("Google free/busy check failed", "provider_failure") from exc
    if not isinstance(calendar, dict) or calendar.get("errors"):
        raise CalendarError("Google free/busy calendar access failed", "provider_failure")
    busy = calendar.get("busy", [])
    return {"available": not busy, "timezone": stored["timezone"], "start_time": start.isoformat(), "end_time": end.isoformat()}


def create_proposal(db, tenant_id: int, customer_id: int | None, call_id: int | None, purpose: str, start_time: str, end_time: str, idempotency_key: str) -> dict[str, Any]:
    stored = credentials.resolve_google_calendar_credentials(db, tenant_id)
    if not stored: raise CalendarError("Calendar is not connected for this tenant", "not_connected")
    availability = check_availability(db, tenant_id, start_time, end_time)
    if not availability["available"]: raise CalendarError("Requested slot is not available", "unavailable")
    start, end = _dt(start_time, stored["timezone"]), _dt(end_time, stored["timezone"])
    cur = db.cursor(); cur.execute("SELECT * FROM appointments WHERE tenant_id=%s AND idempotency_key=%s FOR UPDATE", (tenant_id, idempotency_key))
    existing = cur.fetchone()
    if existing:
        if existing["call_log_id"] != call_id or existing["customer_id"] != customer_id:
            raise CalendarError("Booking context does not match the existing proposal", "authorization")
        if existing["status"] == "confirmed": return {"appointment_id": existing["id"], "status": "confirmed", "duplicate": True}
        if existing["confirmation_expires_at"] and existing["confirmation_expires_at"] <= datetime.now():
            raise CalendarError("Booking confirmation has expired", "confirmation_expired")
        db.commit(); return {"appointment_id": existing["id"], "proposal_id": existing["proposal_id"], "status": existing["status"], "duplicate": True, **availability}
    proposal_id = str(uuid.uuid4())
    cur.execute("""INSERT INTO appointments (tenant_id,customer_id,call_log_id,provider,calendar_id,purpose,start_time,end_time,timezone,status,idempotency_key,proposal_id,confirmation_expires_at) VALUES (%s,%s,%s,'google_calendar',%s,%s,%s,%s,%s,'awaiting_confirmation',%s,%s,DATE_ADD(NOW(), INTERVAL 10 MINUTE))""", (tenant_id, customer_id, call_id, stored["calendar_id"], purpose[:500], start.replace(tzinfo=None), end.replace(tzinfo=None), stored["timezone"], idempotency_key, proposal_id))
    appointment_id = cur.lastrowid; db.commit()
    return {"appointment_id": appointment_id, "proposal_id": proposal_id, "status": "awaiting_confirmation", **availability}


def confirm_proposal(db, tenant_id: int, customer_id: int | None, call_id: int | None, proposal_id: str) -> dict[str, Any]:
    cur = db.cursor(); cur.execute("SELECT * FROM appointments WHERE tenant_id=%s AND proposal_id=%s FOR UPDATE", (tenant_id, proposal_id))
    row = cur.fetchone()
    if not row or row["call_log_id"] != call_id or row["customer_id"] != customer_id:
        raise CalendarError("Booking proposal does not match this call", "authorization")
    if row["status"] == "confirmed": return {"appointment_id": row["id"], "status": "confirmed", "provider_event_id": row["provider_event_id"], "duplicate": True}
    if row["status"] not in {"awaiting_confirmation", "proposed"}:
        raise CalendarError("Booking proposal is already being processed", "booking_in_progress")
    if not row["confirmation_expires_at"] or row["confirmation_expires_at"] <= datetime.now():
        cur.execute("UPDATE appointments SET status='cancelled', failure_category='confirmation_expired' WHERE id=%s", (row["id"],)); db.commit()
        raise CalendarError("Booking confirmation has expired", "confirmation_expired")
    # Claim before outbound I/O. A retry after a crash uses the same provider
    # event ID; Google returns conflict rather than creating a duplicate.
    cur.execute("UPDATE appointments SET status='proposed', updated_at=NOW() WHERE id=%s", (row["id"],)); db.commit()
    stored = credentials.resolve_google_calendar_credentials(db, tenant_id)
    if not stored: raise CalendarError("Calendar is not connected for this tenant", "not_connected")
    provider_id = _provider_event_id(row["idempotency_key"])
    token = _access_token(db, tenant_id)
    try:
        response = requests.post(f"{GOOGLE_CALENDAR_URL}/calendars/{requests.utils.quote(stored['calendar_id'], safe='')}/events", headers={"Authorization": f"Bearer {token}"}, json={"id": provider_id, "summary": row["purpose"][:200], "start": {"dateTime": row["start_time"].replace(tzinfo=ZoneInfo(stored["timezone"])).isoformat(), "timeZone": stored["timezone"]}, "end": {"dateTime": row["end_time"].replace(tzinfo=ZoneInfo(stored["timezone"])).isoformat(), "timeZone": stored["timezone"]}}, timeout=15)
        if response.status_code == 409:
            response = requests.get(f"{GOOGLE_CALENDAR_URL}/calendars/{requests.utils.quote(stored['calendar_id'], safe='')}/events/{provider_id}", headers={"Authorization": f"Bearer {token}"}, timeout=15)
        event = _json_response(response, "Google event creation failed")
    except (requests.RequestException, CalendarError) as exc:
        cur.execute("UPDATE appointments SET status='failed', failure_category='provider_failure' WHERE id=%s", (row["id"],)); db.commit()
        raise CalendarError("Google event creation failed", "provider_failure") from exc
    cur.execute("UPDATE appointments SET provider_event_id=%s,status='confirmed',failure_category=NULL,updated_at=NOW() WHERE id=%s AND tenant_id=%s", (event.get("id") or provider_id, row["id"], tenant_id)); db.commit()
    return {"appointment_id": row["id"], "status": "confirmed", "provider_event_id": event.get("id") or provider_id, "duplicate": False}
