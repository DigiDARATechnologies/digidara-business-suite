"""One app-bound limiter. Forwarded client addresses require an explicit trusted peer."""
import hashlib
import ipaddress
import os
import re

from flask import jsonify, request
from flask_limiter import Limiter


def client_address():
    peer = request.remote_addr or "unknown"
    try:
        trusted = [ipaddress.ip_network(value.strip()) for value in
                   os.environ.get("TRUSTED_PROXY_CIDRS", "").split(",") if value.strip()]
        if any(ipaddress.ip_address(peer) in network for network in trusted):
            # Nginx overwrites X-Real-IP; do not accept arbitrary X-Forwarded-For chains.
            return str(ipaddress.ip_address(request.headers.get("X-Real-IP", peer)))
    except ValueError:
        pass
    return peer


def account_key():
    data = request.get_json(silent=True) or {}
    identity = str(data.get("email", "")).strip().lower()
    return "account:" + hashlib.sha256(identity.encode()).hexdigest()


def token_identity():
    """User id from a verifiable access token, or None.

    The limiter's hook runs before the JWT middleware, so `g` is still empty when
    keys are built; the identity has to be read from the token itself.
    """
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if not token:
        return None
    try:
        import jwt
        from config import Config
        payload = jwt.decode(token, Config.JWT_SECRET, algorithms=["HS256"])
    except Exception:
        return None
    return payload.get("user_id")


def actor_key():
    """Key signed-in actions per account, not per shared proxy address."""
    user_id = token_identity()
    return "user:" + str(user_id) if user_id is not None else client_address()


def activation_recipient_key():
    """Key activation emails per (admin, recipient) so one mailbox cannot be flooded."""
    actor = actor_key()
    recipient = (request.view_args or {}).get("user_id")
    if recipient is None:
        return actor + ":activation"
    return actor + ":activation:" + str(recipient)


_WINDOW_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}
_WINDOW_PATTERN = re.compile(r"per\s+(\d+)?\s*(second|minute|hour|day)", re.IGNORECASE)


def retry_after_seconds(description):
    """Translate a limiter window such as "5 per 1 hour" into a Retry-After value."""
    match = _WINDOW_PATTERN.search(description or "")
    if not match:
        return 60
    return max(1, int(match.group(1) or 1) * _WINDOW_SECONDS[match.group(2).lower()])


def _human_seconds(seconds):
    for unit, size in (("day", 86400), ("hour", 3600), ("minute", 60)):
        if seconds >= size and seconds % size == 0:
            value = seconds // size
            return f"{value} {unit}" if value == 1 else f"{value} {unit}s"
    return f"{seconds} second" if seconds == 1 else f"{seconds} seconds"


def rate_limit_message(description):
    """Actionable wording for a breached limit, including how long to wait."""
    limit_text = (description or "").strip()
    detail = f" (current limit: {limit_text})" if limit_text else ""
    wait = _human_seconds(retry_after_seconds(limit_text))
    return f"Too many requests. Please wait about {wait} before trying again{detail}."


def rate_limit_response(error):
    """JSON 429 that tells the client what to do, instead of the raw limit string."""
    description = str(getattr(error, "description", "") or "")
    seconds = retry_after_seconds(description)
    message = rate_limit_message(description)
    response = jsonify(success=False, error=message, message=message, retry_after=seconds)
    response.status_code = 429
    response.headers["Retry-After"] = str(seconds)
    return response


def register_rate_limit_handler(app):
    """Return every rate limit breach as actionable JSON with a retry hint."""

    @app.errorhandler(429)
    def handle_rate_limit(error):
        return rate_limit_response(error)


limiter = Limiter(key_func=client_address, default_limits=["200 per minute"],
                  storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"))
