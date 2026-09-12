# Voice AI

Bilingual (English/Tamil) AI voice sales-calling platform. It places and
receives phone calls via Plivo telephony, holds the live conversation through
OpenAI's Realtime API (speech-to-speech), and logs every call, transcript,
lead score, and campaign outcome for a sales team to review from a web
dashboard.

Backend: FastAPI + raw SQL over MySQL (PyMySQL, no ORM). Frontend: React +
TypeScript + Vite. This product was migrated here from its own standalone
repository, carrying over its current file state as of the source
`elevenlabs-integration-2026-09-01` branch; see
[`docs/AI_WORK_SESSION_LOG.md`](docs/AI_WORK_SESSION_LOG.md) and
[`docs/engineering-handbook/`](docs/engineering-handbook/MASTER_INDEX.md) for
the full engineering history and architecture docs carried over with it.

## Structure

```text
products/voice-ai/
  app/            FastAPI backend (api/, services/, models/, schemas/, database/)
  src/            React/TypeScript frontend (Vite)
  tests/          Backend unittest suite
  migrations/     Versioned SQL migrations (paired *_up.sql / *_down.sql)
  schema.sql      Full current MySQL schema (source of truth for a fresh DB)
  docs/           Engineering handbook and work session log
  docker-compose.yml, Dockerfile.backend, Dockerfile.frontend, nginx.conf
```

All commands below are run with this directory (`products/voice-ai/`) as the
working directory, not the Business Suite repository root.

## Local setup

Requirements: Python 3.11+, Node 20+, MySQL 8+.

```powershell
Copy-Item .env.example .env
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r app\requirements.txt
npm install
```

Create the database from `schema.sql` (or let `app/main.py` provision tables
itself on startup), then edit `.env` with real values, then:

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
npm run dev
```

Open `http://localhost:5173`. Placing a real outbound call additionally
requires a Plivo account/number, an OpenAI API key, and a public HTTPS/WSS URL
that Plivo can reach for call control and media streaming (a local tunnel such
as Cloudflare's is fine for development, not for production).

### Required environment variables (safe example names — see `.env.example` for the full, documented list)

```dotenv
ENVIRONMENT=development
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your-local-mysql-password
DB_NAME=digidara_voice_ai
JWT_SECRET=generate-a-long-random-secret
DATA_ENCRYPTION_KEY=generate-a-long-random-secret
TELEPHONY_PROVIDER=plivo
PLIVO_AUTH_ID=your-plivo-auth-id
PLIVO_AUTH_TOKEN=your-plivo-auth-token
PLIVO_FROM_NUMBER=+910000000000
WEBHOOK_BASE_URL=https://your-public-host
PLIVO_STREAM_BASE_URL=wss://your-public-host
OPENAI_API_KEY=your-openai-api-key
```

Never commit a real `.env` — it is gitignored. `RAZORPAY_*`, `SARVAM_API_KEY`,
`ELEVENLABS_API_KEY`, and `GOOGLE_OAUTH_CLIENT_ID` are optional, feature-gated
integrations; see `.env.example` for the complete set and inline notes on
each.

## Tests

The backend suite uses Python's built-in `unittest`, not `pytest` (`pytest` is
not a project dependency):

```powershell
python -m unittest discover -s tests -q
```

Frontend build/typecheck:

```powershell
npm run build
```

Provider-facing tests mock the Plivo/OpenAI/ElevenLabs/Sarvam clients and
never place a real call or incur provider cost.

## Docker

`docker-compose.yml` builds and runs the backend and frontend as two
containers. It intentionally has no MySQL service — the backend connects to
an already-running MySQL instance (`DB_HOST`, defaulting to
`host.docker.internal` from inside the container on Docker Desktop) so real
existing data is never orphaned in an empty containerized database:

```powershell
docker compose up --build
```

`.env` is reused as-is via `env_file` and is never baked into either image
(see `.dockerignore`). `VITE_API_BASE_URL` / `VITE_GOOGLE_CLIENT_ID` are
passed as frontend build args in `docker-compose.yml`.

## CI

`.github/workflows/voice-ai-ci.yml` (at the Business Suite repository root,
scoped to this product's path and branch) runs the backend test suite, the
frontend build, and a Docker image build with a regression check on every
push/PR touching `products/voice-ai/**` on the `product/voice-ai` branch.
