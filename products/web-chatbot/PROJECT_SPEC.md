# Digidara Business Suite — Project Spec

## What this is
A multi-tenant SaaS platform: businesses sign up, configure an AI agent (name,
tone, rules, knowledge base), connect channels (website widget first, then
WhatsApp, then Messenger/Instagram), and view incoming conversations as leads
in a shared CRM pipeline (New -> Contacted -> Qualified -> Won/Lost).

Every business that signs up is a "tenant." One shared codebase, one shared
database, isolated by a `tenant_id` column on every table. Do NOT create a
separate database per tenant.

## Tech stack (fixed — do not substitute without asking)
- Frontend: Next.js (React) + Tailwind CSS
- Backend: Python + FastAPI (separate service from the frontend, communicates
  over REST)
- Database: MySQL (managed — Railway, PlanetScale, or AWS RDS)
- ORM: SQLAlchemy + Alembic for migrations (standard FastAPI pairing)
- Auth: self-hosted email/password auth, no third-party auth provider.
  FastAPI owns signup/login, hashes passwords (PBKDF2-SHA256, stdlib only),
  and issues its own signed session JWT (HS256) on signup/login. Every
  authenticated request carries that JWT as a bearer token; FastAPI verifies
  it and resolves `tenant_id` from the DB-mapped user, never from the
  request. Next.js calls the FastAPI auth endpoints directly and stores the
  token client-side.
- AI provider: OpenAI only, for both chat replies (`gpt-4o-mini` by default,
  overridable via `CHAT_MODEL`) and knowledge-base embeddings
  (`text-embedding-3-small`, overridable via `EMBEDDING_MODEL`). Groq was
  used during early development but has been fully removed.
- Knowledge base / RAG: NO separate vector database for now. Store each
  knowledge chunk's text + its embedding (as a JSON column) directly in
  MySQL. At MVP scale (a handful of tenants, modest knowledge bases), compute
  cosine similarity in Python (numpy) at query time. This avoids running a
  second database. Revisit only if a tenant's knowledge base grows large
  enough that in-app similarity search becomes slow (thousands of chunks).
- Hosting: Vercel (frontend) + Railway or Render (FastAPI backend + MySQL)
- Billing: Stripe (NOT part of MVP — add in Phase 2)

## Data model (MVP)
- `tenants` (id, name, plan, created_at)
- `users` (id, tenant_id, email, password_hash, role)
- `password_reset_tokens` (id, user_id, token_hash, expires_at, used_at)
- `agents` (id, tenant_id, name, tone, rules, business_hours)
- `knowledge_chunks` (id, agent_id, tenant_id, source_name, text, embedding JSON)
- `conversations` (id, tenant_id, agent_id, channel, visitor_id, created_at)
- `messages` (id, conversation_id, sender ['visitor'|'agent'], text, created_at)
- `leads` (id, tenant_id, conversation_id, name, email, phone, stage, channel, created_at)
- `token_usages` (id, tenant_id, agent_id, conversation_id, provider, input_tokens, output_tokens, created_at) — one row per chat reply, for the dashboard's monthly token usage display

Every table except `tenants` itself has a `tenant_id` column. Every query
must filter by `tenant_id` — never trust a request without it.

## MVP scope (build this first, nothing else)
1. Sign up / log in (self-hosted email+password) — creates a `tenants` row +
   first `users` row directly in the signup handler.
2. Dashboard: "Create agent" flow — name, tone, rules, business hours.
3. Knowledge upload: accept a pasted FAQ/text block or a PDF, chunk it,
   generate embeddings via Anthropic/OpenAI embeddings API, store in
   `knowledge_chunks`.
4. Preview/test chat inside the dashboard (calls the same backend the widget
   will use).
5. Embed script (`widget.js`): a small script tag the customer pastes into
   their site. It opens a chat box, calls `POST /api/chat`, gets back the
   agent's reply.
6. Backend `POST /api/chat` (FastAPI route): given agent_id + visitor
   message, retrieve the most relevant knowledge_chunks (cosine similarity in
   Python), call Claude with that context + the tone/rules, save the message,
   return the reply.
7. Leads list: every conversation the widget starts creates/updates a row in
   `leads`. A simple table view in the dashboard — no drag-and-drop pipeline
   yet, just a stage dropdown per row.

## Explicitly OUT of scope for now (do not build yet)
- WhatsApp, Messenger, Instagram integrations
- Stripe billing / plan limits
- Website crawling for knowledge base (manual paste/upload only)
- Team seats / multiple users per tenant beyond the first
- Analytics dashboards

## Repo layout
Two folders in this project: `/frontend` (Next.js) and `/backend` (FastAPI).
They run as two separate local processes during development
(`npm run dev` and `uvicorn main:app --reload`), talking over HTTP.

## Working agreement for Codex
- Always filter every DB query by `tenant_id` from the authenticated session
  — never by a value passed in the request body/query string.
- Keep the widget's backend endpoint public (no login) but tied to a
  per-tenant `widget_key`, not the internal tenant_id, so the key can be
  safely embedded in public website HTML.
- Ask before adding any new dependency not listed in the tech stack above.
- After each phase, leave the app in a runnable state (both
  `npm run dev` in /frontend and `uvicorn main:app --reload` in /backend
  work) before moving to the next phase.
