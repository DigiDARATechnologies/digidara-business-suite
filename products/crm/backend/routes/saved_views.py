import json
from flask import Blueprint, jsonify, request
from extensions import db
from sqlalchemy import func
from models import SavedView
from .utils import current_tenant_id, current_user, log_activity, permission_required

bp = Blueprint("saved_views", __name__, url_prefix="/api/saved-views")


@bp.get("/")
@permission_required("leads", "view")
def list_saved_views():
    module = request.args.get("module", "leads")
    rows = SavedView.query.filter_by(tenant_id=current_tenant_id(), user_id=current_user().id, module=module).order_by(SavedView.name).all()
    return jsonify([row.to_dict() | {"filters": json.loads(row.filters or "{}")} for row in rows])


@bp.post("/")
@permission_required("leads", "view")
def create_saved_view():
    data = request.get_json() or {}
    module = str(data.get("module") or "leads").strip()
    name = str(data.get("name") or "").strip()
    if not name:
        return jsonify({"message": "Enter a saved view name"}), 400
    if len(name) > 150:
        return jsonify({"message": "Saved view names cannot exceed 150 characters"}), 400
    duplicate = SavedView.query.filter(
        SavedView.tenant_id == current_tenant_id(),
        SavedView.user_id == current_user().id,
        SavedView.module == module,
        func.lower(SavedView.name) == name.lower(),
    ).first()
    if duplicate:
        return jsonify({"message": "A saved view with this name already exists"}), 409
    view = SavedView(
        user_id=current_user().id,
        module=module,
        name=name,
        filters=json.dumps(data.get("filters") or {}),
        is_default=bool(data.get("is_default")),
        tenant_id=current_tenant_id(),
    )
    if view.is_default:
        SavedView.query.filter_by(tenant_id=view.tenant_id, user_id=view.user_id, module=view.module).update({"is_default": False})
    db.session.add(view)
    log_activity(current_user().id, "saved_view_created", view.module, None, view.name)
    db.session.commit()
    return jsonify(view.to_dict() | {"filters": json.loads(view.filters)}), 201


@bp.delete("/<int:id>")
@permission_required("leads", "view")
def delete_saved_view(id):
    view = SavedView.query.filter_by(id=id, tenant_id=current_tenant_id(), user_id=current_user().id).first_or_404()
    log_activity(current_user().id, "saved_view_deleted", view.module, None, view.name)
    db.session.delete(view)
    db.session.commit()
    return jsonify({"message": "Saved view deleted"})
