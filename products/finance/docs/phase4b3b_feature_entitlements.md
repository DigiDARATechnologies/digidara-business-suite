# Phase 4B-3B: Feature Entitlements and Usage Counters

This document outlines the foundation for the Feature Entitlements and Usage Counters implemented in the DigiDARA Finance product.

## Overview

The SaaS usage tracking system is built on two core models:
1.  **`FeatureEntitlement`**: Belongs to `SaaSPlan`. It defines the specific features (e.g., `invoices`, `api_calls`) a plan provides, along with `hardLimit`, `softLimit`, and the `resetInterval` (daily, monthly, or none).
2.  **`UsageCounter`**: Belongs to `Tenant`. It tracks the current usage value for a specific feature within a given billing/reset period (`periodStart` to `periodEnd`).

## Core Architecture Principles

*   **Tenant Isolation**: All usage tracking is strictly scoped by `tenantId`. The `EntitlementService` ensures that usage reads and increments are performed securely within the authenticated tenant's boundary.
*   **Atomic Increments**: `UsageCounter` increments are performed atomically using database `INCREMENT` operations (`UsageCounter.increment()`). This ensures race conditions are avoided during parallel API requests.
*   **Database Constraints**:
    *   `FeatureEntitlement` has a unique index on `(planId, featureKey)`.
    *   `UsageCounter` has a unique index on `(tenantId, featureKey, periodStart, periodEnd)`.

## Services

`EntitlementService` (`src/services/saas/entitlementService.js`) provides the central business logic:
*   `getCurrentTenantPlan(tenantId)`: Resolves the active `SaaSPlan`.
*   `getFeatureEntitlement(planId, featureKey)`: Retrieves limits.
*   `getUsage(tenantId, featureKey, periodStart, periodEnd)`: Reads current usage.
*   `incrementUsage(tenantId, featureKey, amount, periodStart, periodEnd)`: Safely increments usage and enforces hard limits by transaction rollback/decrement if exceeded.

## Free Plan Defaults

The Free Plan is seeded automatically via database migration (`20260920000200-seed-free-plan-entitlements.js`), ensuring new tenants have standard baseline entitlements (e.g., 5 users, 20 students, 100 invoices/monthly) out of the box.
