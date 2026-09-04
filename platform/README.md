# DigiDARA Platform

The platform contains capabilities that are shared across multiple
DigiDARA products.

Planned shared capabilities include:

- Identity
- Organizations
- Tenants
- Permissions
- Product access
- Plans
- Subscriptions
- Billing
- Entitlements
- Usage
- Onboarding
- Platform administration

These capabilities should be implemented centrally rather than
independently inside each product.

None of this exists yet. No product should design or build its own
version of these capabilities independently — see
`docs/architecture/digidara-common-architecture.md` §3–§4.