# Phase H1 Runtime Hardening

## Runtime architecture and build contract

Nginx serves the Vite SPA and proxies `/api/` to a two-worker Gunicorn backend. MySQL stores application and durable scheduler state. Redis is the shared Flask-Limiter backend. The scheduler remains a separate single process.

The canonical Docker context is `products/people/`. Both Compose builds use that context: `backend/Dockerfile` copies `backend/` and `scripts/`, while `Dockerfile.frontend` copies the root package files, client source, and Nginx configuration. `.dockerignore` excludes environment files, Git metadata, private uploads, backups, virtual environments, caches, logs and common private-key formats.

## Production configuration

Production startup requires non-placeholder application/JWT secrets, complete MySQL settings, a shared rate-limit URI, one proxy hop, explicit trusted proxy CIDRs, a valid application timezone, and non-wildcard credentialed CORS origins. Development and tests may use the memory limiter. Optional SMTP and provider integrations do not gate core startup or readiness.

## Proxy and rate limits

Only a direct peer within `TRUSTED_PROXY_CIDRS` can supply `X-Real-IP` or forwarded scheme information. Exactly one Nginx hop is supported. Direct or malformed forwarded headers do not alter the security client address. Nginx replaces the relevant forwarding headers.

Production uses Redis through `RATELIMIT_STORAGE_URI`; configuration validation refuses process-local memory storage. Existing account keys remain SHA-256 digests rather than raw email addresses. Redis failure causes limiter operations to fail instead of silently switching to per-process counters.

## Liveness, readiness, migrations and scheduler

`GET /api/health` is lightweight process liveness. `GET /api/ready` checks MySQL connectivity, the migration ledger, and the deterministic latest migration and returns 503 with a safe category when unavailable.

`scripts/start-backend.sh` is the sole Compose migration owner: it runs the migration runner successfully before execing Gunicorn. Web requests perform no DDL. The scheduler depends on backend readiness and independently verifies DB/schema readiness before registering or executing jobs. Existing F1 durable claims remain authoritative and Gunicorn workers do not start schedulers.

## SMTP, logging and errors

SMTP has a ten-second connection timeout and returns the actual delivery result. Contact submission reports business acceptance separately from `notification_sent`; mail failure does not roll back submitted business state. Logs contain fixed outcome categories and do not include passwords, tokens, OTPs or message bodies.

Every request receives a server-generated random request ID, returned as `X-Request-ID` and logged with internal tenant/user IDs, method, matched route, status and duration. Client-supplied request IDs are ignored. Unhandled errors log only request ID and exception type; clients receive the existing generic response without stack traces or exception text.

## HTTP boundary

Flask retains explicit credentialed CORS origins. Production wildcard origins are rejected. Flask and Nginx provide content-type, frame and referrer protections; Nginx adds a compatible `frame-ancestors`, `object-src` and `base-uri` policy. HSTS is omitted because TLS termination is not established in this repository.

## Validation and limitations

Focused H1 tests cover production configuration, shared rate limiting, proxy spoofing and malformed headers, readiness states, scheduler gating, server-generated request IDs, SMTP timeout, build context and packaging exclusions. Disposable MySQL is used for migration/readiness validation; no optional or live provider is contacted.

The Redis service is intentionally non-persistent because rate-limit counters are ephemeral. Highly available Redis topology, metrics export, centralized log transport, MySQL driver consolidation, broad documentation/CI modernization, dependency policy, final security matrix and release checklist are deferred to H2.
