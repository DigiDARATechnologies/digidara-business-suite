"""Which websites may embed an agent's chat widget.

The widget's embed snippet (agent id + widget key) is public -- anyone can
copy it from a customer's page source. Without this check, a snippet could be
pasted onto any number of other sites, all running on the owner's plan and
AI budget. Each agent instead lists the domains it's licensed for, and the
public widget endpoints reject browser requests whose Origin isn't one of them.

Origin is set by the browser itself and can't be changed by page scripts, so
this reliably stops embedding on another website. A non-browser client (curl,
a script) can forge the header -- that's API abuse rather than embed sharing,
and rate limiting is the layer for it.
"""
import os
import re
from urllib.parse import urlsplit

from fastapi import HTTPException, Request, status

from models import Agent

# Until pricing plans exist, one flat cap per agent; overridable per deploy.
MAX_ALLOWED_DOMAINS = int(os.environ.get("WIDGET_MAX_ALLOWED_DOMAINS", 3))

# Local development/testing hosts always work, so a customer can try the
# widget on their own machine before going live -- a real visitor never
# arrives from these.
_ALWAYS_ALLOWED_HOSTS = {"localhost", "127.0.0.1"}

_DOMAIN_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


def normalize_domain(value: str) -> str | None:
    """Turns what a customer types ("https://www.MyShop.com/contact",
    "myshop.com", "www.myshop.com:443") into the bare domain "myshop.com".
    Returns None if it isn't a valid public domain name."""
    raw = value.strip().lower()
    if not raw:
        return None
    host = urlsplit(raw if "://" in raw else f"//{raw}").hostname or ""
    if host.startswith("www."):
        host = host[4:]
    return host if _DOMAIN_RE.match(host) else None


def _platform_hosts() -> set[str]:
    """The platform's own frontend (e.g. a dashboard preview) is always allowed."""
    hosts = set()
    for name in ("PUBLIC_APP_BASE_URL", "FRONTEND_ORIGIN"):
        host = urlsplit(os.environ.get(name, "")).hostname
        if host:
            hosts.add(host.lower())
    return hosts


def is_origin_allowed(origin: str | None, allowed_domains: list[str] | None) -> bool:
    host = (urlsplit(origin).hostname or "").lower() if origin else ""
    if not host:
        return False
    if host in _ALWAYS_ALLOWED_HOSTS or host in _platform_hosts():
        return True
    # An allowed "myshop.com" also covers www.myshop.com, shop.myshop.com, etc.
    return any(host == domain or host.endswith("." + domain) for domain in allowed_domains or [])


def enforce_widget_origin(request: Request, agent: Agent) -> None:
    if not is_origin_allowed(request.headers.get("origin"), agent.allowed_domains):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This website is not allowed to use this chatbot. Add it under Allowed websites in the dashboard.",
        )
