"""Production runtime validation, trusted proxy handling and safe request logs."""
import ipaddress
import logging
import re
import time
import uuid

from flask import g, request


REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
logger = logging.getLogger("people.http")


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
