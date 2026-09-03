# DigiDARA Common Architecture

## Purpose

This document defines the common architectural principles that all
DigiDARA products should follow.

The goal is to keep products independent while making them compatible
with the future DigiDARA Business Suite and central SaaS platform.

## 1. Product Independence

Each DigiDARA product should:

- Own its business logic.
- Remain independently usable.
- Remain independently deployable.
- Be independently testable.
- Avoid unnecessary dependencies on other products.

## 2. Shared Platform Direction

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
product.

## 3. SaaS-Compatible Development

We are not implementing a complete SaaS platform separately for every
product.

However, new development must not create architecture that makes
future tenant isolation and shared SaaS management difficult.

Business-owned data should be designed so it can eventually be
associated with an organization or tenant.

## 4. Authentication and Authorization

Products should follow common DigiDARA authentication and authorization
conventions.

Permissions should distinguish between:

- User
- Organization
- Role
- Product access
- Action permissions

## 5. Configuration

Configuration must be externalized from application code.

Environment-specific values must not be hard-coded.

Examples:

- Database URLs
- API keys
- Provider credentials
- Application secrets
- Service URLs

## 6. Secrets

Never commit secrets to GitHub.

Use environment variables or an appropriate secrets-management system.

## 7. APIs

Product APIs should use consistent conventions for:

- Authentication
- Naming
- Error responses
- Validation
- Versioning
- Logging

## 8. Cross-Product Communication

Products must not directly access another product's internal database.

Preferred communication mechanisms:

- REST/API
- Events
- Webhooks
- Documented integration contracts

Example:

WhatsApp
→ LeadCreated event
→ Integration Layer
→ CRM

## 9. Events

Cross-product events should have clearly documented names,
payloads and ownership.

Examples:

- LeadCreated
- LeadQualified
- CustomerCreated
- CampaignStarted
- CampaignCompleted
- MessageReceived
- PaymentCompleted

## 10. Logging and Audit

Important system and business actions should be logged consistently.

Future SaaS and AI Manager functionality will depend on reliable audit
information.

## 11. Docker

Products should be container-ready.

Docker configuration should support reproducible builds and
consistent environments across development, staging and production.

## 12. CI/CD

Each product should have its own CI/CD pipeline and independent
deployment path.

A change to one product should not require redeploying unrelated products.

## 13. Future AI Manager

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