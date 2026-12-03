from datetime import datetime
from flask import Blueprint, jsonify, request, Response, abort, send_file
from extensions import db
from models import Lead
from models.lead_call import LeadCall
from permissions import has_permission
from routes.utils import current_user, current_tenant_id, permission_required
from services import lead_call_service as service
from services.lead_call_provider import signed
from services.lead_call_analysis import audio_path
from services import tely_call_service as tely_calls

bp = Blueprint("lead_calls", __name__, url_prefix="/api")


def accessible_lead(identifier):
    user = current_user()
    if not has_permission(user, "leads", "view"):
        abort(403)
    query = Lead.query.filter_by(id=identifier, tenant_id=current_tenant_id())
    if user.role != "admin":
        query = query.filter_by(assigned_to=user.id)
    return query.first_or_404()


def accessible_call(lead_id, identifier):
    lead = accessible_lead(lead_id)
    return LeadCall.query.filter_by(id=identifier, lead_id=lead.id, tenant_id=lead.tenant_id).first_or_404()


@bp.post("/leads/<int:lead_id>/calls")
@permission_required("communication", "send")
def create(lead_id):
    lead = accessible_lead(lead_id)
    if request.get_json(silent=True):
        return jsonify(message="Call destinations are resolved from the assigned staff and lead. Do not supply phone numbers."), 400
    try:
        call = service.start(lead, current_user(), request.headers.get("Idempotency-Key"))
    except ValueError as exc:
        return jsonify(message=str(exc)), 409
    return jsonify(call.public()), 202


@bp.get("/leads/<int:lead_id>/calls/active")
@permission_required("leads", "view")
def active(lead_id):
    lead = accessible_lead(lead_id)
    call = LeadCall.query.filter_by(lead_id=lead.id, tenant_id=lead.tenant_id, ended_at=None).filter(
        LeadCall.caller_id != tely_calls.TELY_MARKER).first()
    return jsonify(call=call.public() if call else None)


@bp.get("/leads/<int:lead_id>/calls/<identifier>")
@permission_required("leads", "view")
def status(lead_id, identifier):
    return jsonify(accessible_call(lead_id, identifier).public())


@bp.post("/leads/<int:lead_id>/calls/<identifier>/<action>")
@permission_required("communication", "send")
def action(lead_id, identifier, action):
    call = accessible_call(lead_id, identifier)
    if tely_calls.is_tely(call):
        return jsonify(message="Tely calls are managed in Tely."), 409
    if action == "end":
        service.end(call)
    elif action == "reconcile":
        service.reconcile(call)
    elif action == "retry-analysis":
        if not call.recording_id or call.processing_status != "failed":
            return jsonify(message="Only failed recording analysis can be retried."), 409
        call.processing_status = "queued"
        call.processing_attempts = 0
        call.job_due_at = datetime.utcnow()
    else:
        abort(404)
    db.session.commit()
    return jsonify(call.public())


@bp.get("/leads/<int:lead_id>/calls/<identifier>/recording")
@permission_required("leads", "view")
def recording(lead_id, identifier):
    call = accessible_call(lead_id, identifier)
    if tely_calls.is_tely(call):
        path = tely_calls.stored_recording(call)
        if path is None:
            abort(404)
        mimetype = tely_calls.recording_mimetype(path)
    else:
        path = audio_path(call)
        if call.recording_status != "ready" or not path.is_file():
            abort(404)
        mimetype = "audio/wav"
    response = send_file(path, mimetype=mimetype, conditional=True)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@bp.post("/call-webhooks/<identifier>/<kind>")
def webhook(identifier, kind):
    if kind not in {"answer", "ring", "hangup", "fallback", "dial", "dial-end", "recording"}:
        abort(404)
    call = LeadCall.query.filter_by(id=identifier).with_for_update().first_or_404()
    if not signed(call, kind, request.form, request.headers):
        db.session.rollback()
        abort(403)
    try:
        result = service.on_callback(call, kind, request.form)
    except ValueError:
        db.session.rollback()
        abort(400)
    db.session.commit()
    return Response(result, mimetype="application/xml")
