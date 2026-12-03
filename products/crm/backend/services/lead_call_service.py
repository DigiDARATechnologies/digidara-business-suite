import uuid
from datetime import datetime
from xml.etree.ElementTree import Element, SubElement, tostring
from sqlalchemy.exc import IntegrityError
from plivo.exceptions import AuthenticationError, InvalidRequestError, ValidationError, ForbiddenError, GeoPermissionError, ResourceNotFoundError
from extensions import db
from models import Lead, User
from models.lead_call import LeadCall
from services.lead_call_provider import Provider, configuration, phone, callback, max_seconds


def finish(call, outcome):
    if call.ended_at:
        return
    call.ended_at = datetime.utcnow()
    call.outcome = "completed" if call.connected_at else outcome
    call.status = call.outcome
    call.staff_status = "ended"
    if call.connected_at and not call.duration_seconds:
        call.duration_seconds = max(0, int((call.ended_at - call.connected_at).total_seconds()))
    call.active_lead_key = call.active_staff_key = None
    if not call.connected_at and not call.recording_id:
        call.recording_status = "unavailable"
        call.processing_status = "not_applicable"


def validate_assignment(lead):
    if lead.opted_out:
        raise ValueError("This lead has opted out. Calling is blocked.")
    staff = db.session.get(User, lead.assigned_to) if lead.assigned_to else None
    if not staff or staff.tenant_id != lead.tenant_id or not staff.is_active:
        raise ValueError("Assign this lead to an active staff member in this workspace first.")
    try:
        staff_number = phone(staff.phone)
    except ValueError:
        raise ValueError("Update the assigned staff member's phone number before calling.") from None
    try:
        lead_number = phone(lead.phone)
    except ValueError:
        raise ValueError("Update the lead's phone number before calling.") from None
    if staff_number == lead_number:
        raise ValueError("The staff and lead phone numbers must be different.")
    return staff, staff_number, lead_number


def start(lead, actor, key):
    try:
        uuid.UUID(key)
    except (ValueError, TypeError, AttributeError):
        raise ValueError("A valid Idempotency-Key UUID header is required.") from None
    existing = LeadCall.query.filter_by(tenant_id=lead.tenant_id, idempotency_key=key).first()
    if existing:
        if existing.lead_id != lead.id or existing.initiator_id != actor.id:
            raise ValueError("This request key belongs to a different call.")
        return existing
    _, caller = configuration(lead.tenant_id)
    staff, staff_number, lead_number = validate_assignment(lead)
    call = LeadCall(
        id=str(uuid.uuid4()), tenant_id=lead.tenant_id, lead_id=lead.id,
        staff_id=staff.id, initiator_id=actor.id, staff_name=staff.name,
        initiator_name=actor.name, lead_name=lead.name,
        staff_phone=staff_number, lead_phone=lead_number, caller_id=caller,
        idempotency_key=key, active_lead_key=f"{lead.tenant_id}:{lead.id}",
        active_staff_key=f"{lead.tenant_id}:{staff.id}", status="preparing",
    )
    db.session.add(call)
    try:
        db.session.commit()  # Durable reservation BEFORE the non-idempotent provider POST.
    except IntegrityError:
        db.session.rollback()
        same = LeadCall.query.filter_by(tenant_id=lead.tenant_id, idempotency_key=key,
                                       lead_id=lead.id, initiator_id=actor.id).first()
        if same:
            return same
        raise ValueError("This lead or assigned staff already has an active call. Reopen its status first.") from None
    try:
        identifier = Provider().start(call)
        if not identifier:
            raise RuntimeError("No request identifier")
        db.session.refresh(call)  # A callback may have arrived before the API response.
        call.staff_request_id = identifier
        if call.status == "preparing":
            call.status = "ringing_staff"
    except (AuthenticationError, InvalidRequestError, ValidationError, ForbiddenError, GeoPermissionError, ResourceNotFoundError):
        db.session.refresh(call)
        if not call.staff_call_id and not call.ended_at:
            finish(call, "failed")
            call.last_error = "Plivo rejected the call. Ask your administrator to check credentials, balance, caller ID and destination permissions."
    except Exception:
        # A timeout can mean Plivo accepted the call. Never retry the dial automatically.
        db.session.refresh(call)
        if not call.ended_at:
            call.last_error = "Call status is unconfirmed. Recheck status; do not place another call."
    db.session.commit()
    return call


def hangup_xml():
    root = Element("Response")
    SubElement(root, "Hangup")
    return tostring(root, encoding="unicode")


def bridge_xml(call):
    root = Element("Response")
    SubElement(root, "Record", {
        "startOnDialAnswer": "true", "recordChannelType": "stereo", "fileFormat": "wav",
        "callbackUrl": callback(call, "recording"), "callbackMethod": "POST",
        "maxLength": str(max_seconds()), "playBeep": "false",
    })
    dial = SubElement(root, "Dial", {
        "callerId": call.caller_id, "timeout": "40", "timeLimit": str(max_seconds()),
        "action": callback(call, "dial-end"), "method": "POST",
        "callbackUrl": callback(call, "dial"), "callbackMethod": "POST", "dialMusic": "real",
    })
    SubElement(dial, "Number").text = call.lead_phone
    SubElement(root, "Hangup")
    return tostring(root, encoding="unicode")


def outcome(value):
    value = str(value or "").lower().replace("_", "-")
    if "busy" in value:
        return "busy"
    if value in {"timeout", "no-answer", "noanswer", "no-user-response"}:
        return "no_answer"
    if "cancel" in value or "originator" in value:
        return "canceled"
    return "failed"


def on_callback(call, kind, data):
    # Caller has acquired the row lock. Terminal calls never resurrect.
    if kind == "recording":
        identifier = str(data.get("RecordingID", ""))
        try:
            duration = float(data.get("RecordingDuration", -1))
        except (ValueError, TypeError):
            duration = -1
        if identifier and len(identifier) <= 100 and duration > 0 and not call.recording_id:
            call.recording_id = identifier
            call.recording_status = "pending"
            call.processing_status = "queued"
            call.job_due_at = datetime.utcnow()
        return hangup_xml()
    if call.ended_at:
        return hangup_xml()
    aid = data.get("DialALegUUID") or data.get("CallUUID")
    if aid and call.staff_call_id and aid != call.staff_call_id:
        raise ValueError("Unexpected staff call identifier")
    if aid:
        call.staff_call_id = aid
    bid = data.get("DialBLegUUID")
    if bid and call.lead_call_id and bid != call.lead_call_id:
        raise ValueError("Unexpected lead call identifier")
    if bid:
        call.lead_call_id = bid
    if kind == "answer":
        lead = db.session.get(Lead, call.lead_id)
        staff = db.session.get(User, call.staff_id)
        if call.end_requested or not lead or lead.opted_out or not staff or not staff.is_active:
            call.end_requested = True
            call.status = "ending"
            return hangup_xml()
        if not call.staff_call_id:
            raise ValueError("Staff call identifier required")
        # Repeated requests get the same XML only before the Dial has produced a callback.
        if call.lead_status != "not_dialed" and call.staff_answered_at:
            return hangup_xml() if call.end_requested else "<Response><Wait length=\"5\"/></Response>"
        call.staff_answered_at = call.staff_answered_at or datetime.utcnow()
        call.staff_status = "answered"
        call.status = "ringing_lead"
        return bridge_xml(call)
    if kind == "ring" and not call.staff_answered_at and not call.end_requested:
        call.staff_status = "ringing"
        call.status = "ringing_staff"
    elif kind == "dial":
        action = data.get("DialAction")
        if action in {"answer", "connected"}:
            if not call.staff_answered_at:
                raise ValueError("Staff answer must precede bridging")
            call.connected_at = call.connected_at or datetime.utcnow()
            call.lead_status = "connected"
            if not call.end_requested:
                call.status = "connected"
        elif action == "hangup":
            call.lead_status = "ended"
            call.status = "ending"
        elif call.lead_status != "connected" and not call.end_requested:
            call.lead_status = "ringing"
    elif kind in {"dial-end", "fallback"}:
        call.outcome = "completed" if call.connected_at else outcome(data.get("DialStatus"))
        call.lead_status = str(data.get("DialStatus") or "failed")[:32]
        call.status = "ending"
        try:
            call.duration_seconds = max(call.duration_seconds or 0, int(data.get("DialBLegDuration") or 0))
        except (ValueError, TypeError):
            pass
        return hangup_xml()  # Plivo executes Hangup on A; Dial disconnects B.
    elif kind == "hangup":
        finish(call, "canceled" if call.end_requested else call.outcome or outcome(data.get("HangupCauseName")))
    return "<Response/>"


def end(call):
    if call.ended_at:
        return
    call.end_requested = True
    call.status = "ending"
    db.session.commit()  # Answer callbacks must see cancellation even if HTTP deletion times out.
    confirmed = Provider().terminate(call)
    if confirmed is True and not call.staff_call_id and call.staff_request_id:
        finish(call, "canceled")  # Successful provider request cancellation is affirmative evidence.
        return
    reconcile(call)


def reconcile(call):
    if call.ended_at:
        return
    if not call.staff_call_id:
        call.last_error = "Awaiting provider status. Staff request may still be ringing; contact support if it persists."
        return
    provider = Provider()
    records = []
    try:
        for identifier in filter(None, [call.staff_call_id, call.lead_call_id]):
            records.append(provider.details(identifier))
    except Exception:
        call.last_error = "Provider status unavailable. The call has not been marked ended. Retry status."
        return
    # CDR end_time is evidence of termination. A 404 is never treated as completion.
    if records and all(getattr(r, "end_time", None) for r in records):
        lead_record = records[1] if len(records) > 1 else None
        if lead_record and getattr(lead_record, "answer_time", None):
            call.connected_at = call.connected_at or datetime.utcnow()
            call.duration_seconds = int(getattr(lead_record, "call_duration", 0) or 0)
        finish(call, "canceled" if call.end_requested else call.outcome or outcome(getattr(records[0], "hangup_cause_name", "")))
        call.last_error = None
