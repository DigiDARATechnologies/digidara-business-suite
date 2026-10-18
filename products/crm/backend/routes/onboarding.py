import json
from datetime import datetime

from flask import Blueprint, jsonify, request

from extensions import db
from .utils import current_user, login_required


bp = Blueprint("onboarding", __name__, url_prefix="/api/onboarding")
VERSION = 1
ALLOWED_STEPS = {
    "company_profile", "lead_customization", "first_lead", "email_setup",
    "whatsapp_setup", "team_setup", "dashboard_review", "staff_workspace",
    "assigned_leads", "tasks_review",
}


def default_state():
    return {
        "version": VERSION,
        "welcome_seen": False,
        "dismissed": False,
        "completed_steps": [],
    }


def state_for(user, initialize=False):
    raw = user.onboarding_state_json
    if not raw and not initialize:
        return None
    try:
        state = json.loads(raw) if raw else default_state()
    except (TypeError, json.JSONDecodeError):
        state = default_state()
    if not isinstance(state, dict):
        state = default_state()
    completed = state.get("completed_steps")
    state["version"] = VERSION
    state["welcome_seen"] = bool(state.get("welcome_seen"))
    state["dismissed"] = bool(state.get("dismissed"))
    state["completed_steps"] = [step for step in completed if step in ALLOWED_STEPS] if isinstance(completed, list) else []
    return state


def payload(user, state):
    return {
        "eligible": state is not None,
        "role": "admin" if user.role == "admin" else "staff",
        "state": state or default_state(),
        "completed_at": user.onboarding_completed_at.isoformat() if user.onboarding_completed_at else None,
    }


@bp.get("")
@login_required
def get_onboarding():
    user = current_user()
    return jsonify(payload(user, state_for(user)))


@bp.patch("")
@login_required
def update_onboarding():
    user = current_user()
    data = request.get_json(silent=True) or {}
    state = state_for(user, initialize=True)

    if "welcome_seen" in data:
        state["welcome_seen"] = bool(data["welcome_seen"])
    if "dismissed" in data:
        state["dismissed"] = bool(data["dismissed"])
    if "completed_steps" in data:
        if not isinstance(data["completed_steps"], list):
            return jsonify({"message": "Completed steps must be a list."}), 400
        state["completed_steps"] = list(dict.fromkeys(
            step for step in data["completed_steps"] if step in ALLOWED_STEPS
        ))

    completed = bool(data.get("completed"))
    if completed:
        state["dismissed"] = True
        state["welcome_seen"] = True
        user.onboarding_completed_at = datetime.utcnow()
    elif data.get("restart"):
        state = default_state()
        state["welcome_seen"] = True
        user.onboarding_completed_at = None

    user.onboarding_state_json = json.dumps(state, separators=(",", ":"))
    db.session.commit()
    return jsonify(payload(user, state))
