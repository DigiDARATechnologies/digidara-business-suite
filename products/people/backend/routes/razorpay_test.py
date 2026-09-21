import time

from flask import Blueprint, g, jsonify, request

from authorization import require_permission
from services import razorpay_test_service as razorpay

razorpay_test_bp = Blueprint("razorpay_test", __name__)


def _error(exc):
    return jsonify(success=False, error=str(exc), message=str(exc)), exc.status


@razorpay_test_bp.route("/config", methods=["GET"])
@require_permission("tenant.settings.update")
def config():
    return jsonify(success=True, data=razorpay.status())


@razorpay_test_bp.route("/order", methods=["POST"])
@require_permission("tenant.settings.update")
def create_order():
    data = request.get_json(silent=True) or {}
    try:
        amount = razorpay.normalize_amount_paise(data.get("amount_paise"))
        order = razorpay.create_order(amount, f"people_test_{g.user_id}_{int(time.time())}")
    except razorpay.RazorpayTestError as exc:
        return _error(exc)
    return jsonify(success=True, data=order), 201


@razorpay_test_bp.route("/verify", methods=["POST"])
@require_permission("tenant.settings.update")
def verify():
    data = request.get_json(silent=True) or {}
    order_id = str(data.get("razorpay_order_id") or "")
    payment_id = str(data.get("razorpay_payment_id") or "")
    signature = str(data.get("razorpay_signature") or "")
    if not razorpay.verify_payment_signature(order_id, payment_id, signature):
        return jsonify(success=False, error="Signature verification failed", data={"verified": False}), 400
    return jsonify(success=True, data={"verified": True, "payment": razorpay.fetch_payment_summary(payment_id)})
