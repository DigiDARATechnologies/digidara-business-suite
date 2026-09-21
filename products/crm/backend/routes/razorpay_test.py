import json
import time

from flask import Blueprint, jsonify, request

from extensions import db
from services import razorpay_test_service as razorpay
from .utils import admin_required, current_user, log_activity

bp = Blueprint("razorpay_test", __name__, url_prefix="/api/razorpay-test")


def _error(exc):
    return jsonify({"message": str(exc)}), exc.status


@bp.get("/config")
@admin_required
def config():
    return jsonify(razorpay.status())


@bp.post("/order")
@admin_required
def create_order():
    data = request.get_json(silent=True) or {}
    user = current_user()
    try:
        amount = razorpay.normalize_amount_paise(data.get("amount_paise"))
        order = razorpay.create_order(amount, f"crm_test_{user.id}_{int(time.time())}")
    except razorpay.RazorpayTestError as exc:
        return _error(exc)
    log_activity(user.id, "razorpay_test_order", "razorpay_order", None, order["order_id"], json.dumps({"amount_paise": amount}))
    db.session.commit()
    return jsonify(order), 201


@bp.post("/verify")
@admin_required
def verify():
    data = request.get_json(silent=True) or {}
    order_id = str(data.get("razorpay_order_id") or "")
    payment_id = str(data.get("razorpay_payment_id") or "")
    signature = str(data.get("razorpay_signature") or "")
    verified = razorpay.verify_payment_signature(order_id, payment_id, signature)
    payload = {"verified": verified}
    if verified:
        payload["payment"] = razorpay.fetch_payment_summary(payment_id)
        log_activity(current_user().id, "razorpay_test_verified", "razorpay_payment", None, payment_id)
        db.session.commit()
    return jsonify(payload), 200 if verified else 400
