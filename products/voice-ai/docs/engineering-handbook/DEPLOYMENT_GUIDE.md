# DigiDARA — Deployment Guide

## Current State (Honest Baseline)

DigiDARA today runs as a single developer-operated local environment: a local MySQL 8 instance, the FastAPI backend run directly via `uvicorn` against a Python virtual environment, the Vite dev server for the frontend, and a Cloudflare Quick Tunnel (`cloudflared tunnel --url http://localhost:8000`) providing the public HTTPS/WSS hostname that Plivo's webhooks and audio stream connect to. GitHub Actions verifies backend tests and the frontend build, but there is no Docker image, automated deployment pipeline, or infrastructure-as-code. This section documents that reality precisely so a new engineer does not assume production infrastructure exists where it doesn't; the target state further below is the near-term direction, not a description of what exists today.

## Development

1. Clone the repository; copy `.env.example` to `.env` and fill in real values (DB credentials, `OPENAI_API_KEY`, Plivo credentials, a generated `JWT_SECRET`/`DATA_ENCRYPTION_KEY` — generate these with `python -c "import secrets; print(secrets.token_urlsafe(48))"`, never reuse the placeholder text from `.env.example`).
2. Create and activate a Python virtual environment; install dependencies (see the note below — no pinned manifest exists yet, so this currently means installing the packages listed in [ARCHITECTURE_DECISION_RECORD.md](#) ADR-010 / [TECHNICAL_DEBT.md](#) manually, or from whatever manifest closes that gap once it exists).
3. `npm install` for the frontend.
4. Ensure a MySQL 8 instance is reachable with the credentials in `.env`; apply `schema.sql` and anything under `migrations/`.
5. Run `python seed.py` to create the initial admin account (uses `ADMIN_BOOTSTRAP_KEY`-independent direct seeding, distinct from the `/auth/bootstrap-admin` API path — verify which one your environment actually uses and rotate the resulting credentials before anything but local use).
6. Start the backend: `uvicorn app.main:app --reload` (or the project's documented equivalent).
7. Start the frontend: `npm run dev`.
8. Start a public tunnel for Plivo webhooks: `cloudflared tunnel --url http://localhost:8000`, then copy the generated `https://<random>.trycloudflare.com` hostname into `.env`'s `WEBHOOK_BASE_URL` and `PLIVO_STREAM_BASE_URL` (the latter with `wss://` implied — the codebase derives the WebSocket scheme from the HTTPS one). **This hostname changes every time the tunnel process restarts** — a stale hostname in `.env` after a tunnel restart is the single most common cause of a live call failing with a Plivo `ValidationError` during development; always confirm the tunnel is currently running and `.env` matches its current hostname before debugging a call-creation failure as anything more exotic.
9. If testing bulk-calling / Google Sheets write-back, provision a Google service account (see "Google Sheets Credential Provisioning" below) and either paste its key JSON into `GOOGLE_SHEETS_CREDENTIALS_JSON` in `.env` (recommended) or place a `credentials.json` file in the repository root (never commit it — it is `.gitignore`d).
10. Open workspace registration works with no further setup — disposable-email blocking is always on, and CAPTCHA verification is a deliberate no-op until you provision a site key/secret (see "Signup CAPTCHA Provisioning" below); do this before any public, unauthenticated signup exposure.

### Administrator seeding safety

Do not run the old zero-input seed flow. Set `ADMIN_NAME`, `ADMIN_EMAIL`, and
a unique `ADMIN_PASSWORD`, then run `python seed.py --non-interactive`. The
seed script has no fallback credentials and refuses to reset an existing
administrator unless `--reset-existing` is explicitly supplied.

## Google Sheets Credential Provisioning

Bulk-campaign write-back (call-outcome columns written back to the source sheet) needs a real Google service account -- read access alone degrades gracefully to a public CSV export without one, but writing requires authenticated access. This was previously only possible on whichever one developer's machine happened to already have a `credentials.json` file sitting in the repo root, with no documented way to provision a fresh environment (2026-09-11, closing the gap tracked in [TECHNICAL_DEBT.md](#)). To provision a new environment:

1. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project, then go to **IAM & Admin > Service Accounts > Create Service Account**. Any name/ID is fine (e.g. `digidara-voice-sheets`); no project-level IAM role is needed -- access is granted per-sheet in step 3, not at the project level.
2. Open the new service account > **Keys > Add Key > Create new key > JSON**. This downloads a JSON file -- treat it as a secret exactly like `JWT_SECRET`, never commit it.
3. Open the target Google Sheet, click **Share**, and add the service account's `client_email` (from the downloaded JSON, looks like `name@project-id.iam.gserviceaccount.com`) as an **Editor**. Without this step, authentication will succeed but every read/write against that specific sheet will fail with a permissions error -- the service account is a distinct Google identity with no access to any sheet until explicitly shared with it, same as inviting any other collaborator.
4. Enable the **Google Sheets API** and **Google Drive API** for the project (Cloud Console > APIs & Services > Library) if not already enabled -- `gspread` needs both.
5. Set `GOOGLE_SHEETS_CREDENTIALS_JSON` in that environment's `.env` to the downloaded file's raw JSON content (paste it as one line). This works identically in local dev, Docker, or any cloud host -- no file needs to exist on disk. `GOOGLE_APPLICATION_CREDENTIALS`/a `credentials.json` file is still supported as a fallback for compatibility with the existing local setup, checked only if the env var is unset.

Each environment (a developer's machine, staging, production) can either share one service account or be issued its own -- a shared one is simplest today given there is only ever one tenant's sheets involved; revisit if this ever needs to be per-tenant.

## Signup CAPTCHA Provisioning

Open workspace registration (`POST /auth/workspaces`) has disposable-email blocking on unconditionally (a static domain blocklist, no setup needed), but CAPTCHA verification is a deliberate no-op (logs a warning, does not block signup) until a real site key/secret pair is provisioned -- this is an external account only whoever owns the Google Cloud / Cloudflare account can create (2026-09-11, closing part of the gap tracked in [TECHNICAL_DEBT.md](#); rate limiting, per-tenant isolation, RBAC, and billing entitlements were already done before this). To turn it on, pick **one** of:

- **Google reCAPTCHA** (v2 checkbox or v3 score-based): register a site at the [reCAPTCHA admin console](https://www.google.com/recaptcha/admin), which gives you a site key (goes in the frontend widget) and a secret key. Set `RECAPTCHA_SECRET_KEY` in `.env` to the secret key.
- **Cloudflare Turnstile**: register a widget in the Cloudflare dashboard under Turnstile, which similarly gives a site key and a secret key. Set `TURNSTILE_SECRET_KEY` in `.env` to the secret key.

Set at most one -- if both are present, `RECAPTCHA_SECRET_KEY` takes priority. Either way, the backend only ever sees a `captcha_token` field on the registration request and posts it to the matching provider's verification endpoint; the frontend widget itself (rendering the checkbox/challenge and producing that token) is a small follow-up once a real site key exists to render it against -- there is no way to build or test that widget without one.

## Testing

Run the backend test suite with `python -m unittest discover -s tests -q` (not `pytest` — it is not installed; see [TESTING_STRATEGY.md](#)). Run the frontend type-check/build with `tsc -b && vite build` to catch TypeScript errors before considering a frontend change complete; there is currently no separate frontend unit-test runner configured.

## Production (pm2, no Docker) — 2026-08-28

The first real (non-local, non-tunnel) deployment target: a single Linux server the operator provisions and manages themselves (SSH, reverse proxy, TLS), running the backend under pm2. This is a real step beyond the "Current State" above, but it is not the containerized "Target State" further below — no Docker image exists yet; this is `uvicorn` under a process manager on a bare server.

1. On the server: clone the repo, create a venv at `venv/`, `venv/bin/pip install -r app/requirements.txt`.
2. Copy `.env.example` to `.env` and fill in real values. Two things must change from local dev:
   - `WEBHOOK_BASE_URL` / `PLIVO_STREAM_BASE_URL` must be this server's real public HTTPS/WSS address (behind the operator's own nginx+TLS setup) — **not** a Cloudflare Quick Tunnel hostname. Quick Tunnels are local-dev-only and are not part of this deployment.
   - If the database is a managed provider (RDS, PlanetScale, Aiven, ...) rather than a local MySQL instance, set `DB_HOST`/`DB_PORT`/`DB_USER`/`DB_PASSWORD`/`DB_NAME` to that provider's values, and set `DB_SSL_REQUIRED=true` (or `DB_SSL_CA=/path/to/provider-ca.pem` if the provider issues its own CA bundle) — most managed MySQL providers reject a plaintext connection outright.
3. Apply schema: run `python -c "from app.database.db import init_db; init_db()"` (or the project's documented migration path) against the target database before starting the app.
4. `npm install && npm run build` for the frontend; serve the resulting `dist/` as static files from the operator's own reverse proxy (nginx or equivalent) rather than the Vite dev server.
5. Start the backend under pm2: `pm2 start ecosystem.config.js`. This runs a single `uvicorn` process (deliberately not `--workers N` / cluster mode — the live call path keeps per-tenant state in-process, e.g. the BM25 knowledge-base cache in `app/livekit_agent/memory_kb.py`, which does not survive being split across workers). `pm2 logs digidara-backend` is where every `print()` in the app surfaces, including the `[CallStartLatency]`/`[TurnLatency]` checkpoints added for latency diagnosis.
6. Point the reverse proxy at `127.0.0.1:8000` for both the HTTP webhook routes and the `/ws/plivo/media` WebSocket upgrade (the proxy must forward `Upgrade`/`Connection` headers for the stream to work at all).
7. Verify end-to-end with one real test call before considering the deploy done, same as any other deploy — a stale webhook URL or an unproxied WebSocket upgrade both fail silently until an actual call is placed.

## Production (Target State — Not Yet Implemented)

The following is the recommended production shape, sequenced in [ENGINEERING_ROADMAP.md](#) Epic G, not a description of an existing environment:

- **Containerization:** a backend Docker image (Python base, pinned dependencies baked in once a manifest exists) and a frontend static build served behind a standard web server or CDN — no Dockerfile exists in the repository today.
- **Stable ingress:** a real domain with a managed TLS certificate and a persistent reverse proxy or load balancer in front of the backend, replacing the Cloudflare Quick Tunnel entirely for any non-local environment. Quick Tunnels are explicitly designed to be ephemeral and are not a supported production ingress mechanism.
- **Managed MySQL:** a managed database instance with automated backups, rather than a local unmanaged instance, once any real customer data exists outside a developer's machine.
- **Secrets:** environment variables injected by the deployment platform's secret store, never a committed `.env` file, with `credentials.json`-equivalent provisioning handled per-environment (see [ENGINEERING_ROADMAP.md](#) Epic D).

## Docker

Not yet present. When introduced, the backend image should:

- Install dependencies from the pinned manifest ([TECHNICAL_DEBT.md](#) closes the prerequisite gap for this).
- Run as a non-root user.
- Read all configuration from environment variables, with no local-path assumptions — `GOOGLE_SHEETS_CREDENTIALS_JSON` (2026-09-11) already gives Google Sheets credentials a container-appropriate path with no mounted file needed at all; `find_credentials_file()`'s local-directory search remains only as a fallback for compatibility with the existing local setup.

## Environment Variables

Every variable the backend reads should be documented in `.env.example`, including its purpose, units, and default if any — this is already the standard the codebase holds itself to (e.g., the transcription cost-rate variables added during this engineering pass are documented with an explicit note to "verify against OpenAI's current pricing and override here if they drift"). Key variables by concern:

- **Database:** `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and for a managed provider requiring TLS, `DB_SSL_REQUIRED` (uses certifi's public CA bundle) or `DB_SSL_CA` (an explicit provider CA bundle path, takes priority if both are set).
- **Auth:** `JWT_SECRET`, `DATA_ENCRYPTION_KEY`, `ADMIN_BOOTSTRAP_KEY`.
- **OpenAI:** `OPENAI_API_KEY`, model selection variables, `OPENAI_TRANSCRIBE_AUDIO_INPUT_USD_PER_M` / `OPENAI_TRANSCRIBE_TEXT_OUTPUT_USD_PER_M` (transcription billing rates), `OPENAI_SERVER_VAD_SILENCE_MS_ENGLISH`, and `OPENAI_VAD_EAGERNESS_TAMIL`.
- **Plivo:** `PLIVO_AUTH_ID`, `PLIVO_AUTH_TOKEN`, `PLIVO_STREAM_TOKEN_SECRET` (falls back to `PLIVO_AUTH_TOKEN` then `JWT_SECRET` if unset — set it explicitly in any real environment rather than relying on the fallback chain), `PLIVO_VALIDATE_SIGNATURES` (default `true`; do not set `false` outside local development), `WEBHOOK_BASE_URL`, `PLIVO_STREAM_BASE_URL`.
- **Google Sheets:** `GOOGLE_SHEETS_CREDENTIALS_JSON` (recommended -- the service account key's raw JSON content, see "Google Sheets Credential Provisioning" above), or `GOOGLE_APPLICATION_CREDENTIALS` (path override for a `credentials.json` file, checked only if the JSON env var is unset).
- **Signup CAPTCHA:** `RECAPTCHA_SECRET_KEY` or `TURNSTILE_SECRET_KEY` (see "Signup CAPTCHA Provisioning" above) -- workspace registration allows signup with no CAPTCHA challenge at all until one of these is set.
- **Environment mode:** `ENVIRONMENT` (`development` relaxes signature-validation defaults; any other value should be treated as production-grade and does not allow that relaxation).

## Configuration

Configuration is entirely environment-variable-driven with in-code defaults for non-secret values (e.g., `TAMIL_TTS_SPEAKER` defaults to `"Kore"` if unset). There is no separate configuration-file layer (no `config.yaml`/`settings.toml`) — this is an appropriate level of complexity for the current single-environment deployment and should remain env-var-driven rather than introducing a config-file layer with no current second-environment need to justify it.

## Deployment Flow (Target)

1. Merge to the main branch triggers CI (test suite + frontend build) — see [TESTING_STRATEGY.md](#) and [ENGINEERING_ROADMAP.md](#) Epic B.
2. On green CI, build and tag a container image.
3. Apply any pending database migrations (additive-first, per [DATABASE_ARCHITECTURE.md](#)'s migration strategy) before rolling out the new application version.
4. Roll out the new image behind the stable ingress, with health checks gating traffic cutover.
5. Verify: run a synthetic test call (or, at minimum, confirm webhook signature validation succeeds against the new deployment) before considering the deploy complete — a silent webhook-validation misconfiguration would otherwise only surface when a real customer call fails.

## Rollback Strategy (Target)

No automated rollback tooling exists today. At minimum, before any production deployment exists, define:

- **Application rollback:** redeploy the previous container image/tag; since configuration is environment-variable-driven rather than baked into the image, this should be a fast, low-risk operation once containerization exists.
- **Schema rollback:** additive-first migrations (new nullable columns/tables) minimize the need for a destructive rollback; any migration that is not purely additive should ship with an explicit, tested rollback script, not just "restore from backup" as the only option.
- **Prompt/behavior rollback:** because `conversation_policy_service.py` changes are behavior changes with production impact (see [AI_PLATFORM.md](#)), treat a bad prompt deploy with the same rollback urgency as a bad code deploy — revert the specific prompt-builder change, re-run the token-budget and content tests, and redeploy, rather than attempting a live hotfix mid-incident.
