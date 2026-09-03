# DigiDARA Common Architecture

## Purpose

Define common architectural rules that all DigiDARA products should
follow so they can eventually operate as part of DigiDARA Business Suite.

## Core Principles

- Products remain independently usable.
- Products remain independently deployable.
- Products should not tightly depend on internal implementation details
  of other products.
- Cross-product communication should use APIs or domain events.
- Business-owned data must eventually be attributable to an organization/tenant.
- Authentication and permission concepts should follow common DigiDARA standards.
- Configuration must be externalized from application code.
- Secrets must never be committed to source control.
- Logging and auditing should follow common conventions.
- APIs should use consistent naming, authentication and error conventions.
- New functionality must not create unnecessary future SaaS migration work.

## SaaS-Compatible Architecture

The initial phase does not require a complete SaaS implementation
inside every product.

Products should follow architecture rules that allow the future
central DigiDARA SaaS platform to provide:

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

## Product Boundaries

Each product owns its own business logic and data.

Products should not directly access another product's internal database.

Cross-product functionality should use APIs, domain events and
documented integration contracts.