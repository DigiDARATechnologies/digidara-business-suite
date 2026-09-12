import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from routers.agents import router as agents_router
from routers.auth import router as auth_router
from routers.chat import router as chat_router
from routers.instagram import router as instagram_router
from routers.knowledge import router as knowledge_router
from routers.leads import router as leads_router
from routers.messenger import router as messenger_router
from routers.usage import router as usage_router
from routers.whatsapp import router as whatsapp_router
from routers.widget import router as widget_router

app = FastAPI(title="Digidara Business Suite API")

# The public widget calls POST /api/chat and GET /api/widget/... from arbitrary customer websites,
# so those paths must accept any origin. All other endpoints only allow the
# known dashboard origin. We implement this as a single CORS middleware that
# inspects the path and sets the allow-origin header accordingly.
#
# Note: allow_credentials=True is incompatible with allow_origins=["*"] per
# the Fetch spec. The widget endpoints don't send credentials, so we omit
# the credential header there.
_FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:3000")


class SmartCORSMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        origin = request.headers.get("origin", "")
        path = request.url.path.rstrip("/")
        is_widget_path = path == "/api/chat" or path.startswith("/api/widget") or path.startswith("/api/leads")

        # Handle pre-flight
        if request.method == "OPTIONS":
            response = Response(status_code=204)
            if is_widget_path:
                response.headers["Access-Control-Allow-Origin"] = origin or "*"
            elif origin == _FRONTEND_ORIGIN:
                response.headers["Access-Control-Allow-Origin"] = _FRONTEND_ORIGIN
                response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            response.headers["Access-Control-Max-Age"] = "86400"
            return response

        response = await call_next(request)

        if is_widget_path:
            response.headers["Access-Control-Allow-Origin"] = origin or "*"
        elif origin == _FRONTEND_ORIGIN:
            response.headers["Access-Control-Allow-Origin"] = _FRONTEND_ORIGIN
            response.headers["Access-Control-Allow-Credentials"] = "true"

        return response


app.add_middleware(SmartCORSMiddleware)


def _crm_outbox_worker() -> None:
    import time

    from database import SessionLocal
    from crm_outbox_service import deliver_pending

    while True:
        try:
            db = SessionLocal()
            try:
                deliver_pending(db)
            finally:
                db.close()
        except Exception as exc:
            print(f"[CRM outbox] retry worker error: {type(exc).__name__}")
        time.sleep(60)


if os.environ.get("DIGIDARA_SKIP_BACKGROUND_WORKERS") != "1":
    import threading

    threading.Thread(target=_crm_outbox_worker, daemon=True).start()

app.include_router(auth_router)
app.include_router(agents_router)
app.include_router(knowledge_router)
app.include_router(chat_router)
app.include_router(leads_router)
app.include_router(usage_router)
app.include_router(whatsapp_router)
app.include_router(messenger_router)
app.include_router(instagram_router)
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
