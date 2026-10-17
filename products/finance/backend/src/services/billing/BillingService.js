// Central billing service that orchestrates provider adapter and local DB
import asyncHandler from '../../middleware/asyncHandler.js';
import { Tenant, SaaSPlan, TenantSubscription, User } from '../../models/associations.js';
import billingAdapter from './providers/RazorpayAdapter.js';
import sequelize from '../../config/db.js';

/**
 * BillingService provides a provider‑agnostic API for checkout, cancellation, plan changes, etc.
 * It validates input, ensures tenant isolation, and uses DB transactions to keep local and provider state consistent.
 */
class BillingService {
  /**
   * Start a checkout flow for a given plan.
   * Returns the provider subscription details (id, url, status).
   */
  async startCheckout(tenantId, userId, planId) {
    // Load tenant & user (user not used directly here but kept for future audit)
    const tenant = await Tenant.findByPk(tenantId);
    const user = await User.findByPk(userId); // fetch actual user
    if (!tenant) throw new Error('Tenant not found');
    if (!user) throw new Error('User not found');

    const plan = await SaaSPlan.findByPk(planId);
    if (!plan || !plan.active || Number(plan.price) <= 0) {
      throw new Error('Invalid or inactive plan');
    }

    // Ensure provider configuration exists
    if (!billingAdapter.razorpay) {
      throw new Error('Billing provider not configured');
    }

    // Resolve provider plan ID from env mapping
    const providerPlanId = process.env[`RAZORPAY_PLAN_${plan.slug.toUpperCase()}`];
    if (!providerPlanId) {
      throw new Error('Provider plan ID not configured for selected plan');
    }

    // All DB writes must be atomic with provider calls – use transaction.
    const result = await sequelize.transaction(async (t) => {
      // Create provider customer if missing
      let customerId = tenant.providerCustomerId;
      if (!customerId) {
        customerId = await billingAdapter.createCustomer(tenant, user);
        await tenant.update({ providerCustomerId: customerId }, { transaction: t });
      }

      // Create subscription with provider
      const sub = await billingAdapter.createSubscription(customerId, providerPlanId);

      // Record local subscription in PENDING state
      const localSub = await TenantSubscription.create(
        {
          tenantId: tenant.id,
          planId: plan.id,
          pendingPlanId: plan.id,
          status: 'PENDING',
          startDate: new Date(),
          providerSubscriptionId: sub.subscriptionId,
        },
        { transaction: t }
      );

      return { localSub, provider: sub };
    });

    return {
      subscriptionId: result.provider.subscriptionId,
      status: result.provider.status,
      url: result.provider.url,
    };
  }

  /** Cancel a subscription, optionally at period end */
  async cancelSubscription(tenantId, subscriptionId, atPeriodEnd = true) {
    const sub = await TenantSubscription.findOne({ where: { providerSubscriptionId: subscriptionId, tenantId } });
    if (!sub) throw new Error('Subscription not found for tenant');
    await billingAdapter.cancelSubscription(subscriptionId, atPeriodEnd);
    await sub.update({ status: 'CANCELLED', cancelAtPeriodEnd: atPeriodEnd });
    return { success: true };
  }
}

export default new BillingService();
