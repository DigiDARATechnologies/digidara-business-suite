"""One app-bound limiter. Forwarded client addresses require an explicit trusted peer."""
import hashlib
import ipaddress
import os

from flask import request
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


limiter = Limiter(key_func=client_address, default_limits=["200 per minute"],
                  storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"))
