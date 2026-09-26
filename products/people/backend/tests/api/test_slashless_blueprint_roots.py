"""Root API routes must not redirect HTTPS clients to a generated URL."""

from flask import Flask

from routes.attendance import attendance_bp
from routes.payments import payments_bp


def _rules_for(blueprint, prefix):
    app = Flask(__name__)
    app.register_blueprint(blueprint, url_prefix=prefix)
    return {
        (rule.rule, method)
        for rule in app.url_map.iter_rules()
        for method in rule.methods
        if method in {"GET", "POST"}
    }


def test_attendance_root_accepts_slashless_and_canonical_urls():
    rules = _rules_for(attendance_bp, "/api/attendance")

    assert ("/api/attendance", "GET") in rules
    assert ("/api/attendance/", "GET") in rules


def test_payments_root_accepts_slashless_and_canonical_urls():
    rules = _rules_for(payments_bp, "/api/payments")

    for method in ("GET", "POST"):
        assert ("/api/payments", method) in rules
        assert ("/api/payments/", method) in rules
