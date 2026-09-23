"""Rate-limit identity keying and the JSON 429 contract (no DB required).

Regression coverage for the activation-resend failure where the limit was keyed
by the shared proxy address (one bucket for every operator behind one office IP)
and Flask-Limiter's raw window text ("5 per 1 hour") reached the UI toast.
"""
import jwt
from flask import abort
from flask_limiter.errors import RateLimitExceeded
from werkzeug.exceptions import TooManyRequests

from config import Config
from rate_limits import (activation_recipient_key, actor_key, rate_limit_message,
                         rate_limit_response, register_rate_limit_handler,
                         retry_after_seconds)


def _auth(user_id):
    token = jwt.encode({"user_id": user_id}, Config.JWT_SECRET, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def test_retry_after_seconds_translates_limiter_windows():
    assert retry_after_seconds("5 per 1 hour") == 3600
    assert retry_after_seconds("10 per minute") == 60
    assert retry_after_seconds("30 per hour") == 3600
    assert retry_after_seconds("200 per day") == 86400
    assert retry_after_seconds("unparseable") == 60


def test_rate_limit_message_explains_the_wait():
    message = rate_limit_message("5 per 1 hour")
    assert message.startswith("Too many requests.")
    assert "wait about 1 hour" in message
    assert "5 per 1 hour" in message
    assert "wait about 1 minute" in rate_limit_message("10 per minute")


def test_rate_limit_response_is_actionable_json(context_app):
    with context_app.test_request_context("/api/credentials/17/resend-activation", method="POST"):
        response = rate_limit_response(TooManyRequests("5 per 1 hour"))

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "3600"
    payload = response.get_json()
    assert payload["success"] is False
    assert payload["retry_after"] == 3600
    assert payload["error"] == payload["message"]
    assert "wait about 1 hour" in payload["message"]


def test_limit_breaches_render_through_the_registered_handler(context_app):
    # Flask-Limiter raises a TooManyRequests subclass, so a handler bound to 429
    # must win over the app-wide catch-all Exception handler.
    assert issubclass(RateLimitExceeded, TooManyRequests)
    register_rate_limit_handler(context_app)

    @context_app.route("/api/credentials/<int:user_id>/resend-activation", methods=["POST"])
    def breached_resend(user_id):
        abort(429, description="5 per 1 hour")

    @context_app.errorhandler(Exception)
    def catch_all(error):
        return {"success": False, "error": "catch-all"}, 500

    breach = context_app.test_client().post("/api/credentials/17/resend-activation")

    assert breach.status_code == 429
    assert breach.headers["Retry-After"] == "3600"
    assert "wait about 1 hour" in breach.get_json()["message"]


def test_actor_key_prefers_the_signed_in_account_over_the_peer_address(context_app):
    @context_app.route("/api/credentials/whoami", methods=["POST"])
    def whoami():
        return {"key": actor_key()}

    client = context_app.test_client()

    assert client.post("/api/credentials/whoami", headers=_auth(7)).get_json()["key"] == "user:7"
    assert client.post("/api/credentials/whoami", headers=_auth(9)).get_json()["key"] == "user:9"
    # An unverifiable token must not be trusted, so the peer address applies.
    forged = {"Authorization": "Bearer not-a-real-token"}
    assert client.post("/api/credentials/whoami", headers=forged).get_json()["key"] == "127.0.0.1"
    assert client.post("/api/credentials/whoami").get_json()["key"] == "127.0.0.1"


def test_activation_key_is_scoped_to_admin_and_recipient(context_app):
    @context_app.route("/api/credentials/<int:user_id>/resend-activation", methods=["POST"])
    def resend(user_id):
        return {"key": activation_recipient_key()}

    client = context_app.test_client()
    admin, other_admin = _auth(7), _auth(9)

    def key(user_id, headers=None):
        return client.post(f"/api/credentials/{user_id}/resend-activation", headers=headers).get_json()["key"]

    assert key(17, admin) == "user:7:activation:17"
    assert key(18, admin) == "user:7:activation:18"
    assert key(17, other_admin) == "user:9:activation:17"
    # One operator's volume never consumes another operator's hourly budget.
    assert key(17, admin) != key(17, other_admin)
    # Unauthenticated callers still fall back to the peer address.
    assert key(17) == "127.0.0.1:activation:17"
