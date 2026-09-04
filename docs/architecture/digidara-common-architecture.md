# DigiDARA Common Architecture

## Purpose

This document defines the common architectural principles that all
DigiDARA products should follow.

The goal is to keep products independent while making them compatible
with the future DigiDARA Business Suite and central SaaS platform.

## Status Legend

Every section below is marked with its current state:

- **[CURRENT]** — expected of products today, or already true of at least one
  product (the reference implementation).
- **[FUTURE]** — planned, not yet implemented anywhere in the Business Suite.
  Nothing marked FUTURE should be assumed to exist in any product's code or
  data model today.

## 1. Product Independence — [CURRENT]

Each DigiDARA product should:

- Own its business logic.
- Remain independently usable.
- Remain independently deployable.
- Be independently testable.
- Avoid unnecessary dependencies on other products.

## 2. Product Boundaries — [CURRENT]

A product owns its own code, data, and business logic. Concretely, a
product must not:

- Directly query or write to another product's database.
- Import another product's internal modules or source code.
- Depend on another product's internal implementation details (only its
  documented public API/events).

Boundaries are enforced through APIs, events, webhooks, and documented
integration contracts (see §11–§13), never through shared code or shared
database access.

## 3. Shared Platform Responsibilities — [FUTURE]

The future DigiDARA platform will provide common capabilities such as:

- Authentication
- Organizations
- Tenants
- Users
- Roles
- Permissions
- Product access
- Plans
- Subscriptions
- Billing
- Entitlements
- Usage
- Onboarding
- Platform administration

These capabilities should not be independently recreated inside every
product. No product should design and build its own version of this list
(for example, its own tenant/plan/billing model) without coordinating
against this document first — see CONTRIBUTING.md's rule on cross-product
architectural changes.

## 4. Organization / Tenant Concept — [FUTURE, with CURRENT data-design guidance]

An organization/tenant is the future unit of billing, access control, and
data isolation across the Business Suite. **No product currently
implements organizations or tenants as a first-class, enforced entity** —
today, every product serves a single business/company per deployment.

**[CURRENT]** guidance for new development: design new business-owned
data so an organization/tenant identifier can be added later without a
breaking redesign (see §5).

## 5. SaaS-Compatible Development — [CURRENT]

We are not implementing a complete SaaS platform separately for every
product.

However, new development must not create architecture that makes
future tenant isolation and shared SaaS management difficult.

Business-owned data should be designed so it can eventually be
associated with an organization or tenant.

## 6. Authentication — [CURRENT per-product, FUTURE unification]

**[CURRENT]** Each product manages its own authentication today (for
example, JWT-based login). **[FUTURE]** A common DigiDARA identity/auth
service that all products delegate to does not exist yet.

Products should follow common DigiDARA authentication conventions where
practical (token-based auth, no plaintext credential storage, no
hardcoded secret fallbacks) even while authenticating independently.

## 7. Authorization, Roles and Permissions — [CURRENT per-product, FUTURE shared model]

**[CURRENT]** Each product implements its own role/permission system
today. **[FUTURE]** A shared, cross-product permission model does not
exist yet.

Permissions should distinguish between:

- User
- Organization (future)
- Role
- Product access
- Action permissions

## 8. Configuration — [CURRENT]

Configuration must be externalized from application code.

Environment-specific values must not be hard-coded.

Examples:

- Database URLs
- API keys
- Provider credentials
- Application secrets
- Service URLs

## 9. Secrets — [CURRENT]

Never commit secrets to GitHub.

Use environment variables or an appropriate secrets-management system.

## 10. APIs — [CURRENT]

Product APIs should use consistent conventions for:

- Authentication
- Naming
- Error responses
- Validation
- Versioning
- Logging

## 11. Cross-Product Communication — [FUTURE direction, no contracts implemented yet]

Products must not directly access another product's internal database.

Preferred communication mechanisms:

- REST/API
- Events
- Webhooks
- Documented integration contracts

Example (illustrative target shape, not yet implemented):

WhatsApp
→ LeadCreated event
→ Integration Layer
→ CRM

**No cross-product integration contracts exist yet.** This section
describes the intended mechanism, not a currently working pipeline.

## 12. Domain Events — [FUTURE]

Cross-product events should have clearly documented names,
payloads and ownership once defined.

Illustrative examples of the kind of events expected (none of these are
defined or implemented as a contract today):

- LeadCreated
- LeadQualified
- CustomerCreated
- CampaignStarted
- CampaignCompleted
- MessageReceived
- PaymentCompleted

## 13. Webhooks — [CURRENT within a single product, FUTURE as a cross-product standard]

**[CURRENT]** A product may implement its own inbound webhooks for its
own external integrations today — for example, an HMAC-signed lead-intake
webhook that an external system calls into a single product.

**[FUTURE]** A common, suite-wide webhook contract or format for
product-to-product notification (as opposed to a product's own external
integrations) is not yet defined.

## 14. Logging and Audit — [CURRENT per-product, FUTURE unified]

**[CURRENT]** Important system and business actions should be logged
consistently within each product today.

**[FUTURE]** A unified, cross-product audit trail does not exist yet.
Future SaaS and AI Manager functionality will depend on reliable audit
information, which is a reason to keep per-product logging disciplined
now rather than retrofitting it later.

## 15. Docker — [CURRENT expectation, adoption varies by product]

Products should be container-ready.

Docker configuration should support reproducible builds and
consistent environments across development, staging and production.

This is an expectation for every product, not a claim that every product
has Docker today — adoption should be verified per product rather than
assumed.

## 16. CI/CD — [CURRENT expectation, adoption varies by product]

Each product should have its own CI/CD pipeline and independent
deployment path.

A change to one product should not require redeploying unrelated products.

This is an expectation for every product, not a claim that every product
has CI/CD today — adoption should be verified per product rather than
assumed. A product's CI status should be documented alongside its own
development docs.

## 17. Future AI Manager — [FUTURE]

AI Manager will interact with products through controlled APIs/tools
and documented capabilities.

Products should therefore expose clean, well-defined interfaces that
can eventually be used by AI Manager.

AI Manager must respect:

- Tenant boundaries
- Product permissions
- User permissions
- Approval policies
- Audit requirements

AI Manager does not replace individual products — it orchestrates across
them through their existing, documented interfaces.
