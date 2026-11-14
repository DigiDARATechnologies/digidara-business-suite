import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from routers.admin import router as admin_router
from routers.agents import router as agents_router
from routers.auth import router as auth_router
from routers.billing import router as billing_router
from routers.google_auth import router as google_auth_router
from routers.chat import router as chat_router
from routers.conversations import router as conversations_router
from routers.crm_credentials import router as crm_credentials_router
from routers.crm_connection import router as crm_connection_router
from routers.crm_whatsapp import router as crm_whatsapp_router
from routers.instagram import router as instagram_router
from routers.instagram_comments import router as instagram_comments_router
from routers.knowledge import router as knowledge_router
from routers.leads import router as leads_router
from routers.lead_webhook import router as lead_webhook_router
from routers.messenger import router as messenger_router
from routers.overview import router as overview_router
from routers.usage import router as usage_router
from routers.whatsapp import router as whatsapp_router
from routers.widget import router as widget_router

from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(app):
    from crm_sync_job_service import recover_jobs
    from team_alert import start_summary_worker, stop_summary_worker
    recover_jobs()
    from lead_webhook_service import start_worker, stop_worker
    start_summary_worker()
    start_worker()
    try:
        yield
    finally:
        stop_worker()
        stop_summary_worker()


app = FastAPI(title="Digidara Business Suite API", lifespan=lifespan)

# The public widget calls POST /api/chat and GET /api/widget/... from arbitrary customer websites,
# so those paths must accept any origin. All other endpoints only allow the
# known dashboard origin. We implement this as a single CORS middleware that
# inspects the path and sets the allow-origin header accordingly.
#
# Note: allow_credentials=True is incompatible with allow_origins=["*"] per
# the Fetch spec. The widget endpoints don't send credentials, so we omit
# the credential header there.
_PUBLIC_APP_BASE_URL = os.environ.get("PUBLIC_APP_BASE_URL", "http://localhost:3000").strip().rstrip("/")
_FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", _PUBLIC_APP_BASE_URL).strip().rstrip("/")

_RAW_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    _PUBLIC_APP_BASE_URL,
    _FRONTEND_ORIGIN,
]
_ALLOWED_ORIGINS = {orig for orig in _RAW_ORIGINS if orig}


class SmartCORSMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        origin = request.headers.get("origin", "")
        norm_origin = origin.strip().rstrip("/")
        path = request.url.path.rstrip("/")
        is_widget_path = (
            path in ("/api/chat", "/api/chat/history", "/api/chat/stream", "/api/chat/poll")
            or path.startswith("/api/widget")
            or path.startswith("/api/leads")
        )

        # Handle pre-flight
        if request.method == "OPTIONS":
            response = Response(status_code=204)
            if is_widget_path:
                response.headers["Access-Control-Allow-Origin"] = origin or "*"
            elif norm_origin in _ALLOWED_ORIGINS:
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            response.headers["Access-Control-Max-Age"] = "86400"
            return response

        response = await call_next(request)

        if is_widget_path:
            response.headers["Access-Control-Allow-Origin"] = origin or "*"
        elif norm_origin in _ALLOWED_ORIGINS:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"

        return response


_DOCS_PATHS = {"/docs", "/redoc", "/openapi.json"}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Standard browser hardening headers on every response. The API only
    ever returns JSON (never renders untrusted content), so the CSP is the
    strict 'default-src none' recommended for JSON APIs rather than the
    richer policy the frontend needs for scripts/styles/images -- except on
    FastAPI's own /docs and /redoc pages, which render real HTML that loads
    Swagger/ReDoc's JS and CSS from cdn.jsdelivr.net; 'default-src none'
    would silently blank those pages out, so they keep every header except
    CSP.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        if request.url.path not in _DOCS_PATHS:
            response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        # Browsers ignore this over plain HTTP, so it's safe to always send.
        response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload")
        return response


app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(SmartCORSMiddleware)

app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(google_auth_router)
app.include_router(agents_router)
app.include_router(knowledge_router)
app.include_router(chat_router)
app.include_router(conversations_router)
app.include_router(leads_router)
app.include_router(lead_webhook_router)
app.include_router(crm_credentials_router)
app.include_router(crm_connection_router)
app.include_router(crm_whatsapp_router)
app.include_router(usage_router)
app.include_router(billing_router)
app.include_router(overview_router)
app.include_router(whatsapp_router)
app.include_router(messenger_router)
app.include_router(instagram_router)
app.include_router(instagram_comments_router)
app.include_router(widget_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def free_port(port: int) -> None:
    """Terminate any stale process and its child worker processes listening on the given port."""
    import time

    try:
        import psutil

        current_pid = os.getpid()
        for conn in psutil.net_connections(kind="inet"):
            if conn.laddr and conn.laddr.port == port and conn.status == "LISTEN":
                if conn.pid and conn.pid != current_pid:
                    try:
                        parent = psutil.Process(conn.pid)
                        # Uvicorn reloader on Windows spawns multiprocessing child workers that hold the socket.
                        # We must kill all children first, then the parent.
                        for child in parent.children(recursive=True):
                            try:
                                child.kill()
                            except (psutil.NoSuchProcess, psutil.AccessDenied):
                                pass
                        parent.kill()
                        print(f"[startup] Port {port} freed (terminated PID {conn.pid} and its worker processes).")
                        time.sleep(0.5)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
    except Exception as exc:
        print(f"[startup] Warning: could not check/free port {port}: {exc}")


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    free_port(port)

    # reload_includes=[".env"] ensures editing .env automatically reloads the dev server
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=True,
        reload_includes=[".env"],
    )
