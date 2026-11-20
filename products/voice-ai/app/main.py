import asyncio
import os
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.database.db import get_db, init_db
from app.services.rate_limiter import limiter
from app.api import customer, campaign, lead_score
from app.api.data_privacy import router as data_privacy_router
from app.api.platform_admin import router as platform_admin_router
from app.api.call import router as call_router
from app.api.chat import assistant_router, router as chat_router
from app.api.notifications import router as notifications_router
from app.api.rag import router as rag_router
from app.api.openai_realtime import router as openai_realtime_router
from app.api.gemini_live import router as gemini_live_router
from app.api.plivo import router as plivo_router
from app.api.insights import router as insights_router
from app.api.auth import router as auth_router
from app.api.integrations import router as integrations_router
from app.api.provisioning import router as provisioning_router
from app.api.tenant_knowledge import router as tenant_knowledge_router
from app.api.billing import router as billing_router
from app.api.receptionists import router as receptionists_router
from app.api.calendar import router as calendar_router
from app.api.request_limits import MaxBodySizeMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Initialize MySQL database, tables, and auto-migrate any new columns.
    init_db()

    # Hand this request-handling event loop to realtime_prewarm so the
    # (synchronous, thread-pool-executed) call-placement endpoint can
    # schedule an OpenAI Realtime connect onto it while a call is still
    # ringing -- see realtime_prewarm.py for why.
    from app.services import realtime_prewarm
    realtime_prewarm.bind_event_loop(asyncio.get_running_loop())

    # CRM delivery is manual-trigger-only, by design: nothing pushes to CRM
    # on its own. A completed call still enqueues a durable, local outbox
    # row (crm_outbox_service.enqueue_completed_call, called from
    # call_log_service.py), but actually sending it requires a click on
    # CRM's "Sync Voice AI" button -- POST /integrations/crm/sync with the
    # service key (see app/api/integrations.py). There is deliberately no background worker here
    # anymore; do not reintroduce one without checking this is still
    # wanted.

    # 2. Bootstrap the RAG knowledge base in a background thread so a slow
    #    embedding-model download on first run doesn't block the server from
    #    accepting requests. If the download fails (e.g. restricted network),
    #    rag_service.is_available() will return False and all RAG calls will
    #    degrade gracefully instead of crashing the live call loop.
    def _init_rag():
        try:
            from app.services import rag_service
            rag_service.ensure_seeded()
            if rag_service.is_available():
                print("[Startup] RAG knowledge base ready.")
            else:
                print(
                    f"[Startup] RAG unavailable — assistant will run without "
                    f"retrieved context. Error: {rag_service.last_error()}"
                )
        except Exception as e:
            print(f"[Startup] RAG init failed: {e}")

    import threading
    threading.Thread(target=_init_rag, daemon=True).start()

    # 3. Pre-cache legacy Tamil fallback phrases only when a legacy engine is
    #    selected. GPT-Realtime streams its own audio and needs no WAV cache.
    def _cache_tamil_fallbacks():
        try:
            from app.api.call import ensure_tamil_fallback_audio_cache
            cached = ensure_tamil_fallback_audio_cache()
            print(f"[Startup] Tamil fallback audio cache ready ({len(cached)} files).")
        except Exception as e:
            print(f"[Startup] Tamil fallback audio cache failed: {e}")

    # GPT-Realtime is the only active call engine; legacy Gemini fallback WAVs
    # must never be generated during startup.

    # 4. Pre-load in-memory knowledge base and build BM25 index (~3ms).
    # English ConversationRelay calls use this — no ChromaDB, no network.
    def _init_memory_kb():
        try:
            from app.livekit_agent.memory_kb import get_index
            get_index(lang="en")
            get_index(lang="ta")
            print("[Startup] In-memory knowledge base ready (BM25 index built).")
        except Exception as e:
            print(f"[Startup] In-memory KB init failed: {e}")

    threading.Thread(target=_init_memory_kb, daemon=True).start()

    # 5. Keep Plivo's own copy of the inbound webhook URLs (answer/fallback/
    #    hangup) pointed at the current WEBHOOK_BASE_URL. Plivo stores these
    #    on its Application resource, set once at provisioning time -- .env
    #    changing (e.g. a new Cloudflare Quick Tunnel hostname after a
    #    restart) never reaches Plivo by itself, so without this inbound
    #    calls silently fail against a dead hostname. See TECHNICAL_DEBT.md
    #    "Ephemeral development ingress".
    def _sync_plivo_inbound_urls():
        try:
            from app.services.plivo_provisioning_service import sync_inbound_webhook_urls
            result = sync_inbound_webhook_urls()
            if result is None:
                print("[Startup] Plivo inbound webhook URL sync skipped (not fully configured).")
            elif result["changed"]:
                print(
                    f"[Startup] Plivo inbound webhook URLs updated to match "
                    f"WEBHOOK_BASE_URL (application {result['app_id']})."
                )
            else:
                print("[Startup] Plivo inbound webhook URLs already in sync.")
        except Exception as e:
            print(f"[Startup] Plivo inbound webhook URL sync failed: {e}")
        try:
            from app.database.db import get_db_connection
            from app.services.plivo_provisioning_service import sync_all_tenant_inbound_applications
            db = get_db_connection()
            try:
                for outcome in sync_all_tenant_inbound_applications(db):
                    print(f"[Startup] Tenant inbound application: {outcome}")
            finally:
                db.close()
        except Exception as e:
            print(f"[Startup] Tenant inbound application sync failed: {e}")
        try:
            from app.database.db import get_db_connection
            from app.services.usage_cost_service import backfill_tts_characters
            db = get_db_connection()
            try:
                fixed = backfill_tts_characters(db)
                if fixed:
                    print(f"[Startup] Voice usage re-counted in characters for {fixed} calls")
            finally:
                db.close()
        except Exception as e:
            print(f"[Startup] Voice usage backfill failed: {e}")

    threading.Thread(target=_sync_plivo_inbound_urls, daemon=True).start()

    # Outgoing lead webhooks: retry failed automatic deliveries once a minute.
    # Only touches workspaces that switched automatic sending on; DigiDARA CRM
    # delivery is unaffected and stays manual (CRM's Sync Voice AI button).
    def _webhook_retry_loop():
        import time as _time

        from app.database.db import get_db_connection
        from app.services import webhook_service

        while True:
            _time.sleep(60)
            try:
                conn = get_db_connection()
                try:
                    webhook_service.retry_due(conn)
                finally:
                    conn.close()
            except Exception as err:
                print(f"[Webhook] retry pass failed: {type(err).__name__}")

    threading.Thread(target=_webhook_retry_loop, daemon=True).start()

    # Dedicated numbers: remind owners before a manual slot lapses, end lapsed
    # slots and release numbers that have no paid slot left. Hourly.
    def _number_slot_loop():
        import time as _time

        from app.database.db import get_db_connection
        from app.services import number_slot_service

        while True:
            _time.sleep(3600)
            try:
                conn = get_db_connection()
                try:
                    result = number_slot_service.run_daily_upkeep(conn)
                    if result["reminded"] or result["ended"] or result["released"]:
                        print(f"[Numbers] upkeep: {result}")
                finally:
                    conn.close()
            except Exception as err:
                print(f"[Numbers] upkeep failed: {type(err).__name__}")

    threading.Thread(target=_number_slot_loop, daemon=True).start()

    yield


app = FastAPI(
    title="DigiDara AI Voice Assistant API",
    version="2.0.0",
    description=(
        "FastAPI backend for the DigiDara AI Voice Calling Agent. "
        "Includes Plivo calling, OpenAI Realtime audio, RAG-grounded "
        "conversation, structured lead extraction, and persistent customer memory."
    ),
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Browser API access is explicitly allow-listed. Plivo server-to-server
# webhooks do not require CORS.
cors_origins = [x.strip() for x in os.getenv(
    "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if x.strip()]
app.add_middleware(MaxBodySizeMiddleware)  # BUG-008: bound every request body
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
)

@app.middleware("http")
async def production_security_headers(request: Request, call_next):
    """Baseline browser hardening and request correlation.

    Authentication, tenant authorization and rate limiting must also be
    enforced at the route/service layer in multi-instance production.
    """
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), geolocation=(), payment=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    if os.getenv("ENVIRONMENT", "development").lower() == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.middleware("http")
async def bypass_localtunnel(request: Request, call_next):
    """Add bypass-tunnel-reminder header so localtunnel never shows its
    interstitial warning page (which breaks provider webhooks)."""
    try:
        response = await call_next(request)
    except Exception as e:
        if request.url.path in {"/voice/welcome", "/voice/respond"}:
            print(f"[Voice middleware] Recovered from route error on {request.url.path}: {e}")
            import html
            redirect_url = html.escape(str(request.url), quote=True)
            twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say voice="Polly.Aditi" language="en-IN">Sorry, I had a small issue. Could you please repeat that?</Say>
    <Redirect method="POST">{redirect_url}</Redirect>
</Response>"""
            response = Response(content=twiml, media_type="application/xml")
            response.headers["bypass-tunnel-reminder"] = "digidara"
            return response
        raise
    response.headers["bypass-tunnel-reminder"] = "digidara"
    return response


# Register routers
app.include_router(customer.router, tags=["Customers"])
app.include_router(campaign.router, tags=["Campaigns"])
app.include_router(chat_router)
app.include_router(assistant_router)
app.include_router(notifications_router)
app.include_router(lead_score.router)
app.include_router(call_router)
app.include_router(rag_router)
app.include_router(openai_realtime_router)
app.include_router(gemini_live_router)  # opt-in test path, see GEMINI_LIVE_TENANT_IDS
app.include_router(plivo_router)
app.include_router(insights_router)
app.include_router(auth_router)
app.include_router(integrations_router)
app.include_router(provisioning_router)
app.include_router(tenant_knowledge_router)
app.include_router(billing_router)
app.include_router(receptionists_router)
app.include_router(calendar_router)
app.include_router(data_privacy_router)
app.include_router(platform_admin_router)


@app.get("/health", include_in_schema=False)
def health():
    """Unauthenticated liveness probe with no dependency on MySQL."""
    return {"status": "ok"}


@app.get("/readyz", include_in_schema=False)
def readyz(db=Depends(get_db)):
    """Readiness probe: only report ready after a lightweight DB round trip."""
    db.cursor().execute("SELECT 1")
    return {"status": "ready"}


@app.get("/")
def read_root():
    return {
        "message": "DigiDara AI Voice Assistant API is running",
        "version": "2.0.0",
        "docs": "/docs",
    }
