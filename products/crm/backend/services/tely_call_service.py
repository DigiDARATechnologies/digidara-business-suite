"""Tely IVR calls stored as CRM call records (lead_calls rows).

Tely places and records the call itself; the CRM only mirrors it. Each Tely
call becomes one LeadCall row (caller_id == TELY_MARKER) so the lead timeline,
transcript/analysis display and authenticated playback are shared with the
CRM's own calls. Tely rows are never reconciled or ended through Plivo.

The recording is copied into the CRM's private recording storage by the
lead-call worker (process_tely_downloads), never inside the webhook request,
so a slow download cannot make Tely time out and retry.
"""
import ipaddress
import json
import mimetypes
import os
import socket
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

import requests
from flask import current_app
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Lead, User
from models.lead_call import LeadCall
from services.lead_call_provider import setting

TELY_MARKER = "tely"
TELY_NAMESPACE = uuid.UUID("5b0f8f8e-6c1e-4d1a-9a57-7e1f0c7a7e11")
MAX_RECORDING_BYTES = 128_000_000
MAX_DOWNLOAD_ATTEMPTS = 6
AUDIO_TYPES = {
    "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/wav": ".wav", "audio/x-wav": ".wav",
    "audio/wave": ".wav", "audio/ogg": ".ogg", "audio/webm": ".webm", "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a", "audio/aac": ".aac", "audio/flac": ".flac",
}
STATUS_BY_EVENT = {
    "call.started": "ringing_staff", "call.ringing": "ringing_lead", "call.answered": "connected",
}
TERMINAL_EVENTS = {"call.completed", "call.ended", "call.missed", "call.failed"}
RECORDING_KEYS = ("recording_url", "recording", "audio_url", "url")
ANALYSIS_LABELS = (
    ("overall_score", "Call score"), ("conversion_score", "Conversion score"),
    ("lead_temperature", "Lead temperature"), ("sentiment", "Sentiment"),
    ("next_action", "Next action"), ("objections", "Objections"),
    ("strengths", "Strengths"), ("improvements", "Coaching tips"),
)


def is_tely(call):
    return call is not None and call.caller_id == TELY_MARKER


def recording_root():
    return Path(setting("CRM_CALL_RECORDING_DIR", str(Path(current_app.instance_path) / "lead-call-recordings"))).resolve()


def stored_recording(call):
    """Local file of a downloaded Tely recording, only if it is inside private storage."""
    if not is_tely(call) or call.recording_status != "ready" or not call.recording_path:
        return None
    path = Path(call.recording_path).resolve()
    root = recording_root()
    if root not in path.parents or not path.is_file():
        return None
    return path


def recording_mimetype(path):
    return mimetypes.guess_type(str(path))[0] or "application/octet-stream"


def _text(value, limit):
    return str(value or "").strip()[:limit]


def _call_row_id(tenant_id, tely_call_id):
    return str(uuid.uuid5(TELY_NAMESPACE, f"{tenant_id}:{tely_call_id}"))


def _staff_for(tenant_id, data, fallback=None):
    for key in ("staff_email", "agent_email", "user_email"):
        email = _text(data.get(key), 255).lower()
        if email:
            user = User.query.filter(User.tenant_id == tenant_id, db.func.lower(User.email) == email).first()
            if user:
                return user
    if fallback is not None:
        return fallback
    return User.query.filter_by(tenant_id=tenant_id, role="admin").order_by(User.id).first()


def get_or_create(lead, tely_call_id, data=None, staff=None):
    """Return the CRM row mirroring one Tely call, creating it on first sight."""
    data = data or {}
    tely_call_id = _text(tely_call_id, 80)
    row_id = _call_row_id(lead.tenant_id, tely_call_id)
    call = db.session.get(LeadCall, row_id)
    if call:
        return call
    assigned = db.session.get(User, lead.assigned_to) if lead.assigned_to else None
    if assigned is not None and assigned.tenant_id != lead.tenant_id:
        assigned = None
    staff = staff or _staff_for(lead.tenant_id, data, fallback=assigned)
    if staff is None:
        return None
    call = LeadCall(
        id=row_id, tenant_id=lead.tenant_id, lead_id=lead.id,
        staff_id=staff.id, initiator_id=staff.id,
        staff_name=_text(data.get("agent_name") or staff.name or staff.email, 200),
        initiator_name=staff.name or staff.email, lead_name=lead.name or "Lead",
        staff_phone=_text(data.get("staff_phone") or staff.phone, 20),
        lead_phone=_text(lead.phone or data.get("to"), 20),
        caller_id=TELY_MARKER, idempotency_key=f"tely:{tely_call_id}"[:64],
        staff_request_id=tely_call_id, status="ringing_staff", staff_status="ringing",
        recording_status="pending", processing_status="awaiting_recording",
    )
    db.session.add(call)
    try:
        with db.session.begin_nested():
            db.session.flush()
    except IntegrityError:
        call = db.session.get(LeadCall, row_id)
    return call


def _duration(data):
    for key in ("duration", "duration_seconds", "talk_time", "billsec"):
        try:
            value = int(float(data.get(key)))
        except (TypeError, ValueError):
            continue
        if value >= 0:
            return value
    return None


def _recording_url(data):
    for key in RECORDING_KEYS:
        value = data.get(key)
        if isinstance(value, dict):
            value = value.get("url")
        if isinstance(value, str) and value.strip().lower().startswith("https://"):
            return value.strip()
    return None


def _transcript(data):
    value = data.get("transcript")
    segments = value if isinstance(value, list) else data.get("segments")
    if isinstance(segments, list):
        lines = []
        for segment in segments:
            if isinstance(segment, dict) and segment.get("text"):
                speaker = str(segment.get("speaker") or "").strip().title()
                lines.append(f"{speaker}: {segment['text']}" if speaker else str(segment["text"]))
            elif isinstance(segment, str):
                lines.append(segment)
        return "\n".join(lines).strip() or None
    return value.strip() if isinstance(value, str) and value.strip() else None


def _analysis(data, previous):
    result = dict(previous or {})
    if data.get("summary"):
        result["summary"] = str(data["summary"]).strip()
    for key, label in ANALYSIS_LABELS:
        value = data.get(key)
        if value in (None, "", []):
            continue
        if isinstance(value, list):
            result[label] = [str(item) for item in value if item not in (None, "")]
        elif key == "lead_temperature":
            result[label] = str(value).title()
        else:
            result[label] = str(value)
    if result and "summary" not in result:
        result["summary"] = "Tely AI analysis"
    return result


def apply_event(call, event, data):
    """Update the mirrored call from one signed Tely event (idempotent per event)."""
    now = datetime.utcnow()
    if event in STATUS_BY_EVENT and call.ended_at is None:
        call.status = STATUS_BY_EVENT[event]
    if event == "call.answered":
        call.staff_answered_at = call.staff_answered_at or now
        call.connected_at = call.connected_at or now
        call.staff_status = "answered"
        call.lead_status = "connected"
    duration = _duration(data)
    if duration is not None:
        call.duration_seconds = max(call.duration_seconds or 0, duration)
    if event in TERMINAL_EVENTS or (event in {"recording.ready", "ai.completed"} and call.ended_at is None):
        missed = event in {"call.missed", "call.failed"} or (event == "call.ended" and not call.connected_at and not duration)
        if missed:
            call.outcome = call.status = "no_answer" if event == "call.missed" else "failed"
        else:
            call.connected_at = call.connected_at or now
            call.outcome = call.status = "completed"
        call.ended_at = call.ended_at or now
        call.staff_status = "ended"
        call.active_lead_key = call.active_staff_key = None
        if missed and call.recording_status == "pending" and not call.recording_id:
            call.recording_status = "unavailable"
            call.processing_status = "not_applicable"

    url = _recording_url(data)
    if url and call.recording_status != "ready":
        call.recording_id = _text(data.get("recording_id") or call.staff_request_id, 100)
        call.recording_path = url  # Source URL until the worker stores the private copy.
        call.recording_status = "pending"
        call.processing_attempts = 0
        call.job_due_at = now

    transcript = _transcript(data)
    if transcript:
        call.transcript = transcript
    if event == "ai.completed" or data.get("summary") or data.get("overall_score") is not None:
        previous = json.loads(call.analysis_json) if call.analysis_json else None
        analysis = _analysis(data, previous)
        if analysis:
            call.analysis_json = json.dumps(analysis, ensure_ascii=False)
            call.processing_status = "completed"
    elif call.processing_status == "awaiting_recording" and call.ended_at and not url and call.recording_status == "unavailable":
        call.processing_status = "not_applicable"
    if call.processing_status == "awaiting_recording" and call.ended_at:
        call.processing_status = "awaiting_tely_ai"
    return call


# --------------------------------------------------------------------------
# Recording download (lead-call worker)
# --------------------------------------------------------------------------

def _public_https_url(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Recording URL must be a plain HTTPS URL")
    allowed = {h.strip().lower() for h in str(setting("TELY_RECORDING_HOSTS", "")).split(",") if h.strip()}
    host = parsed.hostname.lower()
    if allowed and host not in allowed and not any(host.endswith("." + h) for h in allowed):
        raise ValueError("Recording host is not approved")
    for info in socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP):
        address = ipaddress.ip_address(info[4][0])
        if not address.is_global:
            raise ValueError("Recording host resolves to a private address")
    return parsed


def download(call):
    url = call.recording_path or ""
    parsed = _public_https_url(url)
    headers = {}
    tely_host = urlsplit(str(setting("TELY_CALLS_URL", "https://tely.bizdara.com/api/v1/calls"))).hostname
    if parsed.hostname == tely_host and setting("TELY_API_KEY"):
        headers["X-API-Key"] = setting("TELY_API_KEY")  # Only ever sent to Tely itself.
    payload = bytearray()
    with requests.get(url, headers=headers, timeout=(5, 60), stream=True, allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError(f"Recording download returned HTTP {response.status_code}")
        content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        for chunk in response.iter_content(65536):
            payload.extend(chunk)
            if len(payload) > MAX_RECORDING_BYTES:
                raise ValueError("Recording exceeds the size limit")
    if not payload:
        raise ValueError("Recording is empty")
    suffix = AUDIO_TYPES.get(content_type) or Path(parsed.path).suffix.lower()
    if suffix not in set(AUDIO_TYPES.values()):
        raise ValueError("Recording is not a supported audio file")
    root = recording_root()
    path = root / f"tely-{uuid.UUID(call.id)}{suffix}"
    root.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{uuid.uuid4()}.tmp")
    try:
        with open(temp, "xb") as output:
            os.chmod(temp, 0o600)
            output.write(payload)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    call.recording_path = str(path)
    call.recording_status = "ready"
    call.job_due_at = None
    if call.last_error and call.last_error.startswith("Recording"):
        call.last_error = None


def process_tely_downloads(limit=5):
    """Copy pending Tely recordings into private storage. Returns rows handled."""
    now = datetime.utcnow()
    calls = LeadCall.query.filter(
        LeadCall.caller_id == TELY_MARKER, LeadCall.recording_status == "pending",
        LeadCall.recording_path.like("https://%"), LeadCall.job_due_at <= now,
        or_(LeadCall.job_lease_until.is_(None), LeadCall.job_lease_until < now),
    ).order_by(LeadCall.job_due_at).limit(limit).all()
    handled = 0
    for call in calls:
        token = str(uuid.uuid4())
        claimed = LeadCall.query.filter_by(id=call.id).filter(
            or_(LeadCall.job_lease_until.is_(None), LeadCall.job_lease_until < now),
        ).update({"job_token": token, "job_lease_until": now + timedelta(minutes=10),
                  "processing_attempts": LeadCall.processing_attempts + 1}, synchronize_session=False)
        db.session.commit()
        if not claimed:
            continue
        call = db.session.get(LeadCall, call.id)
        db.session.refresh(call)
        try:
            download(call)
        except Exception as exc:  # Generic log only: never the URL, which may carry a token.
            current_app.logger.warning("Tely recording download failed for call %s: %s", call.id, type(exc).__name__)
            if call.processing_attempts >= MAX_DOWNLOAD_ATTEMPTS:
                call.recording_status = "failed"
                call.job_due_at = None
                call.last_error = "Recording could not be copied from Tely."
            else:
                call.job_due_at = datetime.utcnow() + timedelta(seconds=30 * 2 ** call.processing_attempts)
        call.job_lease_until = None
        db.session.commit()
        handled += 1
    return handled
