# Voice AI — Common Architecture Alignment

**Date:** 2026-09-05
**Stage:** Common Architecture Stabilization (per the Business Suite roadmap: Existing Products → CI/CD → Docker → **Common Architecture** → Business Suite Integration → Common SaaS Platform → Product Development → AI Manager → Scale)
**Scope:** This document assesses Voice AI's existing, real, production-grade SaaS implementation against `docs/architecture/digidara-common-architecture.md`, extracts which of its patterns are candidates for a future Common SaaS Platform, and documents what remains Voice AI-specific. **Nothing in Voice AI's architecture was rebuilt, replaced, or rewritten.** No second tenant model, no centralized SaaS platform, no duplicate billing, and no AI Manager were added.

**Verification method:** Every claim below was checked directly against code (not `CLAUDE.md`'s or any doc's word alone) — including a fresh, independent re-read of every router's authorization pattern (all 17 files), and a fresh test/build/Docker run in this session. Where this document's findings differ from what `CLAUDE.md` claims, that is called out explicitly.

**Result of this stabilization pass: no code changes were required.** Unlike the other two active products audited in this same engagement (CRM needed a stale-documentation fix only; People had two confirmed, currently-exploitable cross-tenant bugs that were fixed), Voice AI's tenant/authorization boundary was independently re-verified route-by-route and found to be consistently enforced, with no analogous gap. This document is therefore documentation-only, as the task anticipated ("Voice AI already has a strong working SaaS-oriented implementation... do not rebuild it").

---

## Update (2026-09-05, later same day): Tenant terminology alignment

The paragraph above describes the *first* Common Architecture stabilization pass, whose finding — no code change required — remains accurate for everything it covers (authorization pattern, isolation enforcement, billing/entitlement correctness). It predates a separate, subsequent Business Suite architecture decision made later the same day: **`tenant`/`tenant_id`/`tenant_memberships`** is the canonical cross-product isolation concept, superseding Voice AI's own `organization`/`organization_id`/`organizations` naming used throughout the rest of this document as originally written (and consequently now rewritten throughout, below, to say "tenant").

This second pass **did** change code — a rename, not a redesign. See [`docs/engineering-handbook/ARCHITECTURE_DECISION_RECORD.md`](../docs/engineering-handbook/ARCHITECTURE_DECISION_RECORD.md) ADR-011 for the full decision record, [`docs/engineering-handbook/DATABASE_ARCHITECTURE.md`](../docs/engineering-handbook/DATABASE_ARCHITECTURE.md) for the updated schema reference, and [`docs/AI_WORK_SESSION_LOG.md`](../docs/AI_WORK_SESSION_LOG.md)'s 2026-09-05 entry for the complete file-by-file change list and verification performed (migration tested against a real scratch MySQL instance in both directions, full test suite, frontend build, Docker builds). In brief:

- `organizations` table → `tenants`; `organization_id` → `tenant_id` on every tenant-owned table (renamed via `RENAME TABLE`/`RENAME COLUMN`, not drop-and-recreate — no data was ever at risk, and this was verified for real against seeded test data before touching any application code).
- New, additive `tenant_memberships` table (backfilled 1:1 from `app_users`), making a user belonging to multiple tenants representable later — matching People's own membership design — without changing today's actual single-tenant-per-user behavior at all.
- User-facing product copy ("Organization name", "workspace") was deliberately **not** renamed — see ADR-011 for why the architecture-vocabulary audience and the end-customer-copy audience are allowed to differ.
- Every finding elsewhere in this document (RBAC, billing, credentials, onboarding, security gaps, integration readiness) is **unchanged in substance** — only the word "organization" became "tenant" throughout, since that is literally what this update is.

---

## 1. Product Boundary

**VOICE AI OWNS**
- Campaigns, calls, call logs, call events, call outcomes, lead qualifications, customer records, follow-up reminders
- Voice AI configuration (conversation policy, TTS provider selection, greeting/prompt behavior)
- Telephony configuration and per-tenant Plivo number provisioning
- Voice-specific knowledge (tenant knowledge base documents, chunked/indexed for live-call retrieval)
- Call/realtime usage tracking
- Its own team/RBAC (admin/agent roles), audit log, and — notably, ahead of CRM and People — its own real billing/subscription/entitlement system

**COMMON PLATFORM (candidate, not implemented as shared today)**
- Identity that spans products (today, Voice AI's identity is entirely its own)
- Tenant/tenant definition itself, if a future shared platform introduces a canonical `tenants` concept above individual products
- Cross-product access control ("does this org have Voice AI enabled")
- Platform-level administration (cross-tenant support/ops tooling) — does not exist in Voice AI today; its admin role is scoped to one tenant only

**Boundary verdict**: Voice AI's product boundary is clean. Nothing in its code reaches into another Business Suite product's data (confirmed by repo-wide search in an earlier pass this engagement — zero references to CRM, People, or any other product anywhere in `products/voice-ai/`).

## 2. Current SaaS Implementation (what's real, verified against code)

- **Tenant model**: `tenants` is the FK root (`ON DELETE CASCADE`) for nearly every business table — `app_users`, `campaigns`, `customers`, `call_logs`, `audit_logs`, `api_credentials`, `subscriptions`, `suppression_list`, `campaign_qa_pairs`, `knowledge_chunks`. A dedicated historical migration (`migrations/20260806_tenant_isolation_up.sql`) converted a global-unique `customers.email` index to a per-tenant `(tenant_id, email)` index — direct evidence this was a real, applied migration, not just a schema design.
- **Identity**: `app_users` table, `tenant_id` FK. Passwords via PBKDF2-HMAC-SHA256 (310,000 iterations). Google Sign-In supported (`verify_google_id_token`, real `google.oauth2.id_token` library call, checks `email_verified`).
- **Membership**: implicit in `app_users.tenant_id` — there is no separate multi-tenant-per-user membership table (a user belongs to exactly one tenant). This is simpler than People's explicit `tenant_memberships` join table (which supports future multi-org membership per user); Voice AI's model is adequate for its current single-org-per-user reality but would need a membership table added if multi-org-per-user is ever required.
- **RBAC**: two roles, `admin` and `agent` (`role_code` column). `current_admin`/`current_user` FastAPI dependency functions (`app/api/auth.py`) both re-derive the user from the database on every request via the bearer token (never trust stale JWT role claims), and reject if the role doesn't match. Enforcement is applied two ways across the 17 routers, **both verified real in this pass**: (a) router-level `APIRouter(dependencies=[Depends(current_user)])` (used by `campaign.py`, `customer.py`, `lead_score.py`, `chat.py`, `insights.py` — every route in these files is gated with no possibility of an accidentally-unguarded route), and (b) parameter-level `admin=Depends(current_admin)` injected per-route (used by `billing.py`, `integrations.py`, `provisioning.py`, `auth.py`'s admin-only routes) — confirmed by reading every route in these files individually, not just their router declaration line.
- **Audit**: real `audit_logs` table, written to directly in route handlers (e.g., `auth.py::update_tenant` logs `tenant_renamed` on every org rename).
- **Provider credentials**: `tenant_credentials_service.py` — real Fernet-encrypted (`DATA_ENCRYPTION_KEY`) per-tenant storage for Plivo/OpenAI credentials, with a working fallback to shared `.env` defaults when an tenant hasn't configured its own.
- **Subscriptions/billing**: real Razorpay SDK integration (`razorpay_service.py`), HMAC-SHA256 webhook signature verification, idempotent webhook handling (unique `razorpay_event_id` constraint on `payment_webhook_events`).
- **Entitlements/usage**: `entitlement_service.py::check_call_quota` — real per-call quota enforcement against `tenants.monthly_call_limit`, counting `call_logs` in the current billing period.
- **Onboarding/provisioning**: **genuine self-service** — `POST /auth/workspaces` (rate-limited 5/min) creates a new tenant and its first admin in one call (`workspace_service.create_workspace_with_admin`). This is a materially different, more advanced pattern than CRM (admin-provisioned only, no self-service signup) and People (self-service signup exists but is hardcoded to a single legacy tenant slug). A separate `POST /auth/bootstrap-admin` route exists too, but it is a narrow, one-time, whole-deployment bootstrap mechanism (creates the very first admin ever, before any tenant has one, gated by a count check plus a bootstrap key) — not a per-tenant onboarding path, and not to be confused with the real self-service workspace flow.

## 3. Reusable Common SaaS Patterns

| Pattern | Classification | Reasoning |
|---|---|---|
| `tenants` as the FK root for all business tables, with `ON DELETE CASCADE` | **REUSABLE COMMON PATTERN** | Simple, consistently applied, verified by an actual historical migration that tightened isolation (not just initial design) |
| Self-service tenant creation (`/auth/workspaces`) | **REUSABLE COMMON PATTERN** | The most mature onboarding flow among the three active products — a real candidate for what a common platform's signup flow should look like |
| Token-to-DB re-validation on every request (never trust stale JWT role/org claims) | **REUSABLE COMMON PATTERN** | Directly matches best practice and is more robust than a pattern that trusts JWT claims at face value |
| Router-level `dependencies=[Depends(current_user)]` gating an entire file at once | **REUSABLE COMMON PATTERN** | Structurally prevents the exact class of bug found in this same engagement's People audit (a route accidentally shipped with no permission check) — this is a genuinely stronger pattern than CRM's or People's per-route-decorator style, worth recommending as a convention for any future shared platform code |
| Fernet-encrypted per-tenant provider credentials with shared-default fallback | **REUSABLE COMMON PATTERN** | Directly generalizable — any product needing per-tenant external credentials could reuse this exact approach |
| Razorpay billing + webhook + entitlement service | **NEEDS MODIFICATION BEFORE COMMON USE** | Real and working, but Voice AI-specific quota semantics (`monthly_call_limit`, counting `call_logs`) are hardcoded to calls. A common platform's entitlement service would need to generalize "usage" to an abstract countable unit per product, not calls specifically |
| Single-tenant-per-user identity model (`app_users.tenant_id`, no separate membership table) | **VOICE-AI-SPECIFIC** (or needs modification) | Simpler than People's explicit membership table; adequate for Voice AI today but would need a membership-table addition to support a user belonging to multiple tenants, which a common platform likely needs |
| Campaign/call/telephony domain model | **VOICE-AI-SPECIFIC** | Not a SaaS pattern at all — this is product business logic |
| `memory_kb.py`'s per-tenant BM25 knowledge retrieval | **VOICE-AI-SPECIFIC** | An AI/product feature, not a platform pattern, though its per-org corpus-isolation technique (cache keyed by `(tenant_id, lang)`, hard fallback boundary) is a nice small pattern if any other product needs per-tenant AI context isolation |

**Do not assume Voice AI's implementation should become the final Common SaaS architecture wholesale** — per the task's explicit instruction. In particular, People's `tenant_memberships` design (supporting multi-tenant membership per user) is architecturally more general than Voice AI's single-tenant-per-user model, even though Voice AI's *enforcement* patterns (router-level gating, token-to-DB re-validation) are more robust. A future common platform should likely combine People's membership generality with Voice AI's enforcement rigor and onboarding maturity — not pick one product's implementation outright.

## 4. Data Ownership

| Table | Classification |
|---|---|
| `tenants` | Platform candidate (this is precisely the entity a common platform would own centrally) |
| `app_users` | Platform candidate for the identity portion; `role_code` (admin/agent) is Voice-AI-specific |
| `plans`, `subscriptions`, `payment_webhook_events` | Platform candidate (billing/subscription lifecycle), with Voice-AI-specific quota fields needing generalization (see §8) |
| `api_credentials` | Platform candidate pattern (the encryption/storage mechanism), Voice-AI-specific content (Plivo/OpenAI keys) |
| `audit_logs` | Platform candidate pattern, Voice-AI-specific today (not shared with any other product) |
| `campaigns`, `customers`, `call_logs`, `call_events`, `lead_qualifications`, `followup_reminders`, `conversations`, `assistant_chat_messages`, `customer_memory`, `suppression_list`, `campaign_qa_pairs` | Tenant-owned Voice AI data |
| `knowledge_documents` (+ chunked knowledge base) | Tenant-owned Voice AI data (tenant-specific AI knowledge) |
| `realtime_usage` | Tenant-owned Voice AI data / audit-adjacent (per-call usage metering) |
| `user_sessions` | User-owned |
| `system_settings` | System/global configuration |
| `provider_callback_events` | Audit/system data (raw provider webhook/callback log) |

No tables were moved or redesigned, per the task's explicit constraint.

## 5. API Boundary

| Voice AI API (internal today) | Future Business Suite exposure candidate |
|---|---|
| Campaign start/status (`app/api/campaign.py`) | CRM (campaign outcomes feeding CRM lead records), AI Manager (orchestrating a campaign as part of a broader workflow) |
| Call outcome / lead qualification (`app/api/call.py`, `lead_score.py`) | CRM (qualified leads becoming CRM leads/customers), Common SaaS (usage-driven billing events) |
| Call analytics (`app/api/insights.py`) | AI Manager (business search/analysis), Common SaaS (usage reporting) |
| Tenant rename (`PATCH /tenants/me`) | Common SaaS, if tenant identity becomes centrally managed — this endpoint would likely be deprecated in favor of a platform-level one |

**APIs Voice AI would eventually consume from Common SaaS**: centralized identity/SSO, cross-product entitlement checks, platform-level tenant administration. None of this exists yet; no new integration API layer was built in this task, per its explicit constraint.

## 6. Event Boundary (documented, not implemented)

| Event | Trigger | Payload | Tenant context | Consumers | Retry/idempotency |
|---|---|---|---|---|---|
| `CampaignStarted` | `campaign.py` campaign launch | campaign id, tenant id, audience size | Required | CRM (future), analytics | Idempotent by campaign id |
| `CampaignCompleted` | Campaign queue exhausted | campaign id, completed/failed counts | Required | CRM (future) | Idempotent by campaign id |
| `CallStarted` | `call.py::start_outbound_call` / inbound answer | call id, tenant id, customer id | Required | Analytics, AI Manager (future) | Idempotent by call id (already has a real reconciliation mechanism for missed terminal callbacks — `call_events`/`provider_callback_events`) |
| `CallCompleted` | Call termination (`end_call` tool or provider callback) | call id, outcome, duration | Required | CRM (lead qualification), billing/entitlement (already consumes this internally via `call_logs` counting) | Same reconciliation mechanism |
| `LeadQualified` | `lead_score.py` / qualification logic in `call.py` | lead/customer id, qualification result | Required | CRM (future) | Idempotent by lead/call id |
| `CallFailed` | Provider callback indicating failure | call id, failure cause | Required | Analytics, alerting (future) | Already has real handling — confirmed in this engagement's test run: `"[Call reconciliation] recovered missed terminal callback | call=call-45 status=failed cause=Error Reaching Answer URL"` is genuine, tested reconciliation logic, not aspirational |

No event bus was built. This table documents where these events already occur in the code, for a future integration layer to hook into.

## 7. Billing / Entitlement Separation

**COMMON (candidate for central platform extraction)**:
- Subscription lifecycle state machine (active/cancelled/past-due) — `subscriptions` table structure is generic enough to generalize.
- Payment webhook handling pattern (signature verification, idempotent event application) — directly reusable.
- The general shape of an entitlement check ("is this tenant allowed to consume more of X this period") — reusable as a pattern, not as literal code, since "X" is call-specific today.
- Product access concept (does this tenant have this product enabled) — not implemented anywhere yet, would be new common-platform work.

**VOICE AI (stays local)**:
- Calls consumed, call duration, campaign-level usage, telephony-specific quota fields (`monthly_call_limit`).
- The specific Razorpay plan definitions Voice AI sells today.

**What should eventually move to the central platform**: the subscription/payment-webhook mechanics themselves (so every product doesn't reimplement Razorpay integration and webhook-signature verification independently), with each product supplying its own "usage unit" definition to a shared entitlement-checking interface. **Not recommended to move yet** — no second product has a comparable billing need today (CRM has none; People's is planned/undesigned), so there is nothing yet to generalize against. Moving this now would mean guessing at the abstraction shape from a single example.

## 8. Configuration / Credential Ownership

| Item | Owner |
|---|---|
| `DATA_ENCRYPTION_KEY` (Fernet key for per-org credential encryption) | **Common platform security requirement, if a shared credential-storage service is ever built** — today, Voice AI product responsibility |
| Plivo/OpenAI/TTS credentials, per-tenant | Voice AI product responsibility (via `tenant_credentials_service.py`), with shared `.env` fallback defaults also Voice AI's responsibility today |
| `JWT_SECRET` (Voice AI's own token signing) | Voice AI product responsibility — would be superseded by a common identity service's signing key if centralized identity is ever built |
| Razorpay API keys | Voice AI product responsibility |
| Global configuration (`system_settings` table, `.env` non-tenant values) | Voice AI product responsibility |

**Common platform security requirement to flag now, even though not implemented**: if a shared platform ever manages credentials for multiple products, it must use an equivalent-or-stronger encryption approach to what `tenant_credentials_service.py` already does — this is the one piece of Voice AI's design most directly worth mandating as a baseline requirement rather than merely "reusable." No centralization was performed in this task, per its explicit constraint.

## 9. Auth / RBAC

- **User identity**: `app_users`, one tenant per user, email + bcrypt-class password hash (PBKDF2-SHA256, 310k iterations) or Google Sign-In.
- **Tenant identity**: `tenant_id` on every authenticated user; re-validated against the database on every request, not merely trusted from the token payload.
- **Admin/agent roles**: real, two-value `role_code`, enforced via `current_admin`/`current_user` dependencies as described in §2.
- **Account lockout**: real, implemented in `auth_service.py::authenticate_user`, DB-persisted failed-attempt counter with configurable lockout duration.
- **Rate limiting**: real, `slowapi`, IP-keyed — `/auth/login` 20/min, `/auth/workspaces` 5/min (confirmed by reading the decorators directly in this pass, matching the earlier verification).
- **Tenant claim validation**: confirmed — `_authenticated_user()` (the shared internal function both `current_admin` and `current_user` call) re-fetches the user row from the database using the token's identity, so a stale or forged `tenant_id` claim in an old token cannot grant access after an admin changes a user's tenant or role.

**REUSABLE COMMON PATTERNS**: token-to-DB re-validation, router-level dependency gating, account lockout with DB-persisted attempt counting, IP-based rate limiting on auth endpoints.
**VOICE-AI-SPECIFIC**: the two-role (admin/agent) model itself — People's four-role model (`PLATFORM_SUPER_ADMIN`, `COMPANY_ADMIN`, `HR_ADMIN`, `EMPLOYEE`) and CRM's page/action permission matrix are both more granular; a common platform's RBAC shape should not be assumed to be Voice AI's simpler two-role model just because its enforcement mechanics are cleaner.

## 10. Security / Architecture Gaps

| Gap | Classification |
|---|---|
| Signup has no CAPTCHA/email verification | **CAN DEFER** — self-documented in `TECHNICAL_DEBT.md`, standard abuse-prevention hardening, not a tenant-isolation or architecture-boundary issue |
| Frontend npm dependency vulnerabilities (5 found: 3 moderate, 2 high) requiring major-version upgrades | **CAN DEFER** — self-documented, would require tested Vite/React-Router major upgrades, explicitly not a small/low-risk change |
| `Cloudflare Quick Tunnel` webhook ingress not production-viable | **PRODUCT-SPECIFIC** deployment concern — not an architecture-boundary issue; relevant only once a real deployment target is chosen (a decision this engagement's broader audit already flagged as pending at the Business Suite level) |
| `/api/plivo/compliance-webhook` has no Plivo signature validation | **CAN DEFER** — self-documented in the code itself (`KNOWN GAP` comment) with a specific, narrow blast-radius analysis (cannot place calls, access data, or bypass Plivo's own approval; at worst flips an internal tracking-table status). Independently re-verified in this pass — the code's own risk assessment holds up. Not fixed here: doing so correctly requires confirming Plivo's actual Compliance API webhook authentication mechanism, which is vendor research, not a low-risk code change |
| `/voice/audio/{filename}` (`app/api/call.py`) serves cached TTS audio with no auth dependency at all | **PRODUCT-SPECIFIC, newly noted in this pass** — necessarily public, since Plivo's telephony infrastructure fetches audio playback URLs directly and cannot present a user JWT. Not a tenant-data leak (serves synthesized speech audio, not database records), and the route pattern (`{filename}`, no path converter) cannot be used for directory traversal since FastAPI/Starlette's default converter rejects any segment containing `/`. Classified alongside the already-known Plivo callback routes (`/answer`, `/ring`, `/hangup`, etc.), which are public by the same necessity |
| Legacy `webhook.py` (Twilio) has no signature validation | **CAN DEFER** — confirmed dead code, not registered in `app/main.py`'s router list |

**No item in this list was classified MUST FIX NOW.** This matches the evidence: Voice AI's actual tenant/authorization boundary — the thing most worth urgently protecting — was independently re-verified clean in this pass.

## 11. Common Architecture Alignment — Changes Made

**None, in the first stabilization pass documented above.** After independently re-verifying every router's authorization pattern (all 17 files in `app/api/`, both router-level and parameter-level dependency injection, not just the router declaration line) and finding no gap analogous to what this same engagement's audit found and fixed in People, no code change was warranted. Making a change here to satisfy a "changes made" expectation, absent an actual finding, would itself violate this task's explicit instruction not to rebuild or alter working functionality. This is treated as a legitimate, evidence-backed outcome, not an incomplete task.

**A second, later pass the same day did change code — see the Update section near the top of this document.** That pass was a different kind of task (an explicit, approved Business Suite architecture decision requiring a rename), not a discretionary "improvement" made without a mandate. The two passes are not in tension: the first found the *isolation mechanism* correct and left it alone; the second changed only its *name*, on direct instruction, after the naming decision was actually made.

## 12. Integration Readiness

Voice AI is structurally ready to expose the APIs in §5 once a Business Suite integration layer exists — its internal API surface is already cleanly bounded, tenant-scoped, and consistently authorized. What's missing is entirely on the *other side*: no other product currently has code ready to consume anything from Voice AI (confirmed in this engagement's broader audit — zero cross-product integration code exists anywhere in the Business Suite today). Voice AI is not blocking Business Suite integration; nothing is currently positioned to integrate with it yet.

---

## Testing (this session)

- Backend: **457/457 tests pass** (1 intentionally skipped), `python -m unittest discover -s tests -q`, run fresh in this session.
- Frontend: **build passes**, 2,050 modules transformed (matches the prior verification pass exactly).
- Docker: `docker compose config --quiet` passes; both `Dockerfile.backend` and `Dockerfile.frontend` build successfully.
- No tests were weakened, skipped-by-choice, or removed.

### Testing (tenant-rename pass, same day)

- Backend: 424 tests collected in this pass's environment; 5 pre-existing errors (`tests._fake_request` import resolution, confirmed via `git stash` A/B comparison against the pristine pre-rename branch to be an environment-specific quirk unrelated to this change, not present in the 457/457 environment above), 1 intentional skip, **zero rename-caused failures** after fixing two tests whose mocked call-order assertions needed updating for the new `tenant_memberships` insert (not reverting the insert — see `docs/AI_WORK_SESSION_LOG.md`'s 2026-09-05 entry).
- The migration itself (`migrations/20260905_tenant_terminology_up.sql`/`_down.sql`) was run for real against a throwaway `mysql:8.0` Docker container seeded with two simulated tenants' data, in both directions, with row counts and foreign-key metadata verified before and after — not merely reasoned about.
- Frontend: `npm run build` — 2,050 modules transformed, unchanged from the prior pass.
- Docker: `docker compose config --quiet`, `Dockerfile.backend`, and `Dockerfile.frontend` all still pass/build with the renamed code.

## Final Classification

**VOICE AI COMMON ARCHITECTURE STATUS: PARTIAL** *(bounded by definition — no product can be "READY" while no shared common platform yet exists to integrate against; within that constraint, Voice AI is the most architecturally mature of the three active products)*

- **Tenant readiness**: ✅ Strong — real, FK-enforced, migration-hardened isolation, independently re-verified route-by-route with no gap found.
- **Identity readiness**: ✅ Strong — token-to-DB re-validation, Google Sign-In, real self-service onboarding.
- **RBAC readiness**: ✅ Strong for its own scope (admin/agent) — structurally robust enforcement pattern, though the role model itself is simpler than People's or CRM's and shouldn't be assumed as the common platform's final shape.
- **Billing readiness**: ✅ Real and working for Voice AI's own needs; 🔵 foundation-only as a *common* pattern (needs generalization before shared use — see §7).
- **Entitlement readiness**: Same as billing — real for calls specifically, needs abstraction to generalize.
- **API readiness**: 🔵 Foundation — clean internal boundary, no formal external contract yet.
- **Event readiness**: 🟠 Documented only, correctly for this stage — no event bus exists anywhere in the Business Suite yet.
- **Security readiness**: ✅ Good — no MUST-FIX-NOW items found; all known gaps are self-documented, narrow, or explicitly deferred pending vendor research or larger dependency upgrades.
- **Business Suite integration readiness**: 🔵 Voice AI itself is ready to expose the APIs in §5; the blocker is that no other product is yet ready to consume them.

Voice AI should be treated as a leading reference implementation for tenant isolation, authorization enforcement mechanics, and self-service onboarding when the Common SaaS Platform is eventually designed — alongside People's more general membership model — not adopted wholesale as the final architecture.
