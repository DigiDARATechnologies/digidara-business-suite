"""Shared slowapi Limiter instance.

Kept in its own module (rather than defined in app/main.py) so app/api/auth.py
can import it as a decorator without a circular import, since main.py itself
imports auth_router from auth.py.

In-memory backend, keyed by client IP. This does not survive a
multi-instance deployment (each process has its own counters) -- the same
caveat app/main.py's own security-headers middleware already documents for
rate limiting in general. Move to a shared backend (e.g. Redis) only once
this app actually runs as more than one process.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
