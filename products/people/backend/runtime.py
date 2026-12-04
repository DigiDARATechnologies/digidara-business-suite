"""Production runtime validation, trusted proxy handling, log redaction, and safe error responses."""
import ipaddress
import logging
import re
import time
import uuid

from flask import g, jsonify, request


REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
logger = logging.getLogger("people.http")

_LOG_REDACTION_PATTERNS = (
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"((?:password|secret|token|otp|pan|bank_account|authorization|cookie)\s*[=:]\s*)([^\s,;\"']+)", re.IGNORECASE), r"\1[REDACTED]"),
)


class RedactingLogFilter(logging.Filter):
    """Scrub tokens, passwords, OTPs, and PII patterns from log records (F-16)."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            redacted = msg
            for pattern, repl in _LOG_REDACTION_PATTERNS:
                redacted = pattern.sub(repl, redacted)
            if redacted != msg:
                record.msg = redacted
                record.args = ()
        except Exception:
            pass
        return True


def install_log_redaction() -> None:
    root_logger = logging.getLogger()
    if not any(isinstance(f, RedactingLogFilter) for f in root_logger.filters):
        root_logger.addFilter(RedactingLogFilter())


def register_error_handlers(app):
    """Global exception handler preventing stack-trace / SQL error leakage (F-03)."""

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc):
        from werkzeug.exceptions import HTTPException
        if isinstance(exc, HTTPException):
            return exc
        req_id = getattr(g, "request_id", None) or uuid.uuid4().hex
        logger.exception("unhandled_exception request_id=%s", req_id)
        return jsonify({
            "success": False,
            "error": "An internal error occurred.",
            "code": "INTERNAL_ERROR",
            "request_id": req_id,
        }), 500


def trusted_networks(value):
    networks=[]
    for item in str(value or "").split(","):
        if item.strip(): networks.append(ipaddress.ip_network(item.strip()))
    return tuple(networks)


class TrustedProxyMiddleware:
    """Apply exactly one proxy hop only when the TCP peer is trusted."""
    def __init__(self, app, networks, hops=1):
        self.app, self.networks, self.hops = app, trusted_networks(networks), int(hops)

    def __call__(self, environ, start_response):
        try: trusted=any(ipaddress.ip_address(environ.get("REMOTE_ADDR","")) in n for n in self.networks)
        except ValueError: trusted=False
        if trusted and self.hops == 1:
            real=environ.get("HTTP_X_REAL_IP")
            try: environ["REMOTE_ADDR"]=str(ipaddress.ip_address(real)) if real else environ["REMOTE_ADDR"]
            except ValueError: pass
            proto=environ.get("HTTP_X_FORWARDED_PROTO","").split(",")[-1].strip().lower()
            if proto in ("http","https"): environ["wsgi.url_scheme"]=proto
        return self.app(environ,start_response)


def register_request_observability(app):
    @app.before_request
    def begin_request():
        g.request_id=uuid.uuid4().hex
        g.request_started=time.monotonic()

    @app.after_request
    def finish_request(response):
        response.headers["X-Request-ID"]=g.request_id
        logger.info("request_complete request_id=%s tenant_id=%s user_id=%s method=%s route=%s status=%s duration_ms=%s",
                    g.request_id,getattr(g,"tenant_id",None),getattr(g,"user_id",None),request.method,
                    request.url_rule.rule if request.url_rule else "unmatched",response.status_code,
                    round((time.monotonic()-g.request_started)*1000))
        return response
