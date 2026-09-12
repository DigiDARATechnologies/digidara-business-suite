# Shared Identity Phase 1

## Status and scope

This document records the People-side contract as implemented on `product/people`. Voice and CRM were inspected from their product branches and were explicitly read-only for this phase. Consequently, the shared contract and People reference implementation are ready, but the cross-product Voice-to-CRM flow is not complete until those product owners adopt it.

## Focused gap matrix

| Requirement | People | Voice | CRM | Gap | Required change |
|---|---|---|---|---|---|
| Canonical tenant | `tenants.id` is `BIGINT`; active membership supplies tenant context | `tenants.id` is `INT`; workspace slug names the tenant | `agency_id` is an `INT` tenant surrogate | CRM has no explicit mapping to the suite tenant; independent databases cannot assume equal generated IDs | Owners must provision an explicit canonical tenant mapping before integration |
| Workspace | No separate workspace table | Tenant slug is called workspace ID in the UI | No workspace model | Terminology differs | Phase 1 defines workspace as the tenant; no hierarchy added |
| User membership | `users` authenticate; active `tenant_memberships` authorize; account, tenant, employee, and session state checked | `app_users.tenant_id` is still used by auth even though `tenant_memberships` exists | Users belong to `agency_id`; no shared membership authority | Voice and CRM have product-local authority | Owners must validate canonical membership or consume a trusted People identity service in a later integration change |
| RBAC | Central role-to-permission map and permission decorators | Admin/agent checks | Role and page permissions | No shared product scopes | Human RBAC stays product-local; service actions use explicit scopes |
| Service authentication | No prior shared mechanism | No Voice-to-CRM caller was found | Lead ingestion uses one global API key plus HMAC secret and body has no authenticated tenant binding | Existing CRM integration auth is global, permanent, and cannot enforce tenant/audience/scope | Voice owner adds token to the outbound request; CRM owner replaces that boundary with the verifier contract |
| Tenant-safe ingestion | User APIs derive tenant on the server | Tenant is derived from the signed user token and database | `/api/integrations/leads` queries leads without `agency_id` scoping | Cross-tenant service isolation is absent | CRM owner binds all lookup/write keys to verified `tid` mapped to its agency |
| Events | F4 webhooks bind integrations to tenant-owned configuration | No shared event contract | Timestamped HMAC prevents stale/tampered requests but uses global authority | Producer and tenant are not bound | Consumers verify producer, audience, scope, expiry, and match event tenant to authenticated `tid` |

## Canonical identity contract

The canonical tenant ID is the positive signed 64-bit integer from People `tenants.id`. On the wire it is a base-10 string with no sign, whitespace, or leading zeroes. This avoids JavaScript integer loss while retaining exact database identity. IDs from independent product databases are not interchangeable merely because their numbers match. Voice and CRM must store an explicit provisioned mapping to the canonical ID before cross-product traffic is enabled.

For Phase 1, **tenant equals workspace**. A workspace slug is a human-facing tenant locator and never an authorization credential. No workspace hierarchy is introduced. Active tenants are eligible; inactive or suspended tenants are denied by People middleware.

People `users` remains the authentication authority and `tenant_memberships` remains the authorization authority. The authenticated user context is derived from the signed session plus current database state: `user_id`, `membership_id`, `tenant_id`, role-derived permissions, session family, and optional employee ID. Request and correlation IDs are informational tracing data. Client-supplied identity fields never override this context.

Human permissions remain the existing People permissions. Cross-product machine actions use narrow scopes, beginning with `crm.leads.write`. This does not grant a human role or broaden existing People RBAC.

## Service identity and token

The People reference implementation is in `backend/shared_identity.py`; the language-neutral fixture is `contracts/shared_identity_v1.json`. It uses HS256 because all three inspected services already use Python HMAC/JWT dependencies and Phase 1 does not require an OAuth server or PKI. Each injected credential record has a unique `kid`, service identity, secret, enabled state, allowed canonical tenants, allowed audiences, and allowed scopes. A production deployment should create a separate credential per service and tenant (or a deliberately bounded tenant set), inject it through its secret manager, and rotate by adding a new `kid`, switching producers, then removing the old record.

Tokens last 60 seconds by default and never more than 300 seconds. Required claims are:

| Claim | Meaning |
|---|---|
| `iss` | Fixed `digidara-business-suite` issuer |
| `sub` | Authenticated producer service ID, such as `voice` |
| `aud` | Exact destination service, such as `crm` |
| `tid` | Canonical tenant ID as a decimal string |
| `scope` | Granted actions; Voice-to-CRM requires `crm.leads.write` |
| `iat`, `exp` | Issue and expiry timestamps |
| `jti` | Unique token identity for tracing and future replay storage |
| `ver` | Contract version `1` |

The JOSE header must use `alg=HS256` and an injected `kid`. Verification pins the algorithm and checks signature, issuer, audience, expiry, contract version, service identity, tenant allow-list, credential scopes, and required request scope. A disabled or removed credential fails immediately. The body/event `tenant_id` is informational and must exactly match authenticated `tid`; it cannot establish authority.

`DIGIDARA_SERVICE_IDENTITIES_JSON` is the reference runtime variable. Its value is secret-manager material, not ordinary configuration. It must not be committed, logged, returned, included in audit payloads, placed in Compose, or shown in `.env.example`. Missing, malformed, short-secret, unknown, or disabled configuration fails closed when service auth is used. People startup is unchanged because People currently exposes no service-auth endpoint.

Safe security logs may contain `service_id`, canonical tenant ID, audience, sorted scopes, token ID, result category, and request/correlation ID. Authorization headers, raw tokens, signing secrets, passwords, refresh tokens, and API keys must never be logged. `ServiceContext.safe_log_fields()` exposes only the safe subset.

## Voice-to-CRM owner contract

The Voice owner must add the actual outbound lead adapter. For each Tenant A request it must resolve an explicitly mapped People tenant, mint or obtain a token with `sub=voice`, `aud=crm`, `tid=A`, and `scope=[crm.leads.write]`, place it in `Authorization: Bearer ...`, and send the same canonical tenant in the event envelope. It must not fall back to a default tenant.

The CRM owner must replace the global `X-CRM-API-Key` authorization at `/api/integrations/leads` with this verifier (a migration window may accept both only if the legacy path is explicitly disabled for Voice). CRM must map verified `tid` to one active agency, compare any body tenant to it, and include that agency in every lead deduplication, lookup, insert, activity, scoring, and acknowledgement operation. Failures should return 401 for absent/invalid/expired credentials and 403 for valid credentials lacking service, tenant, audience, or scope authority, following CRM conventions. Logs must use only safe fields.

No current Voice-to-CRM implementation was found, so there is no before-call payload to preserve. CRM currently accepts a global API key plus timestamped body HMAC; that proves authenticity and freshness but has no tenant, audience, service, or scope binding. The after-flow above remains owner work and must be covered by valid Tenant A, A-to-B rejection, invalid signature, expiry, wrong audience/service, missing scope, disabled credential, event mismatch, and tenant-scoped deduplication tests.

## Migration and API decision

People needs no migration: its tenant, membership, status, roles, sessions, audit events, and integration ownership already support this phase. No People endpoint was added because there is no current People service-token consumer and an unused minting endpoint would expand the attack surface. The reference code is called only by an internal producer or consumer adopting the contract.

CRM will likely need the smallest migration that adds an explicit canonical tenant ID mapping and tenant-scoped uniqueness to its agency-owned lead records. Voice may need a canonical tenant mapping if its existing tenant IDs were not provisioned from People. Neither mapping may be inferred from coincident numeric IDs or fabricated from existing history.

## Tests and limitations

The focused People tests cover canonical IDs, valid tokens, missing/malformed/tampered/expired tokens, wrong audience, wrong producer, missing scope, tenant escalation, lifetime bounds, disabled credentials, missing configuration, event tenant mismatch, and safe log fields. They use placeholder credentials and block external I/O through the existing test fixture.

Replay prevention is limited to short lifetime plus unique `jti`; durable one-time replay storage is deferred until a real non-idempotent consumer requires it. Credential administration APIs, asymmetric signing, centralized discovery, SSO, SCIM, external identity providers, organization hierarchies, cross-tenant delegation, impersonation, ABAC, mTLS, and a general OAuth server are intentionally deferred. Phase 1 cross-product readiness remains blocked until the read-only Voice and CRM owners implement and validate their portions.
