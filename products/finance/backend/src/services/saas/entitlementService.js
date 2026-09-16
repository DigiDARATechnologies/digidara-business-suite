import TenantSubscription from '../../models/TenantSubscription.js';
import SaaSPlan from '../../models/SaaSPlan.js';
import FeatureEntitlement from '../../models/FeatureEntitlement.js';
import UsageCounter from '../../models/UsageCounter.js';
import sequelize from '../../config/db.js';

export class EntitlementLimitError extends Error {
  constructor(message, featureKey, limit) {
    super(message);
    this.name = 'EntitlementLimitError';
    this.featureKey = featureKey;
    this.limit = limit;
  }
}

class EntitlementService {
  /**
   * Retrieves the current SaaS Plan for the given tenant
   */
  static async getCurrentTenantPlan(tenantId) {
    const subscription = await TenantSubscription.findOne({
      where: { tenantId, status: 'active' },
      include: [{ model: SaaSPlan, as: 'plan' }]
    });
    return subscription?.plan || null;
  }

  /**
   * Helper to determine consistent billing periods for periodic features.
   */
  static getPeriodBounds(featureKey) {
    if (['invoices', 'payments', 'expenses'].includes(featureKey)) {
      const now = new Date();
      return {
        periodStart: new Date(now.getFullYear(), now.getMonth(), 1).toISOString(),
        periodEnd: new Date(now.getFullYear(), now.getMonth() + 1, 0, 23, 59, 59, 999).toISOString()
      };
    }
    if (['ai_chatbot', 'api_calls'].includes(featureKey)) {
      const now = new Date();
      return {
        periodStart: new Date(now.getFullYear(), now.getMonth(), now.getDate()).toISOString(),
        periodEnd: new Date(now.getFullYear(), now.getMonth(), now.getDate(), 23, 59, 59, 999).toISOString()
      };
    }
    return { periodStart: null, periodEnd: null };
  }

  /**
   * Retrieves the feature entitlement limits for a given plan
   */
  static async getFeatureEntitlement(planId, featureKey) {
    return FeatureEntitlement.findOne({
      where: { planId, featureKey }
    });
  }

  /**
   * Retrieves current usage for a tenant
   */
  static async getUsage(tenantId, featureKey, periodStart = null, periodEnd = null, transaction = null) {
    return UsageCounter.findOne({
      where: { tenantId, featureKey, periodStart, periodEnd },
      transaction
    });
  }

  /**
   * Fast read-only check for middleware to see if an operation should be allowed.
   * Returns { allowed: boolean, warning: boolean, currentUsage, hardLimit, softLimit }
   */
  static async checkEntitlement(tenantId, featureKey, amount = 1, periodStart = null, periodEnd = null) {
    const plan = await this.getCurrentTenantPlan(tenantId);
    if (!plan) throw new Error('No active plan found for tenant');

    const entitlement = await this.getFeatureEntitlement(plan.id, featureKey);
    if (!entitlement) throw new Error(`Feature ${featureKey} not entitled for current plan`);

    const counter = await this.getUsage(tenantId, featureKey, periodStart, periodEnd);
    const currentUsage = counter ? counter.value : 0;
    const projectedUsage = currentUsage + amount;

    const hardLimit = entitlement.hardLimit;
    const softLimit = entitlement.softLimit;

    const allowed = hardLimit === null || projectedUsage <= hardLimit;
    const warning = softLimit !== null && projectedUsage > softLimit;

    return { allowed, warning, currentUsage, projectedUsage, hardLimit, softLimit };
  }

  /**
   * Gets or creates a usage counter safely
   */
  static async getOrCreateUsageCounter(tenantId, featureKey, periodStart = null, periodEnd = null, transaction = null) {
    const [counter] = await UsageCounter.findOrCreate({
      where: { tenantId, featureKey, periodStart, periodEnd },
      defaults: { value: 0 },
      transaction
    });
    return counter;
  }

  /**
   * Safely increments the usage counter for a given feature using DB atomic increment
   */
  static async incrementUsage(tenantId, featureKey, amount = 1, periodStart = null, periodEnd = null, transaction = null) {
    // 1. Resolve current plan
    const plan = await this.getCurrentTenantPlan(tenantId);
    if (!plan) throw new Error('No active plan found for tenant');

    // 2. Check entitlement exists
    const entitlement = await this.getFeatureEntitlement(plan.id, featureKey);
    if (!entitlement) throw new Error(`Feature ${featureKey} not entitled for current plan`);

    // 3. Ensure counter exists
    await this.getOrCreateUsageCounter(tenantId, featureKey, periodStart, periodEnd, transaction);

    // 4. Atomic increment
    await UsageCounter.increment('value', {
      by: amount,
      where: { tenantId, featureKey, periodStart, periodEnd },
      transaction
    });

    // 5. Reload to get new value
    const updatedCounter = await this.getUsage(tenantId, featureKey, periodStart, periodEnd, transaction);

    // 6. Check hard limit
    if (entitlement.hardLimit !== null && updatedCounter.value > entitlement.hardLimit) {
       // rollback
       await UsageCounter.decrement('value', {
          by: amount,
          where: { tenantId, featureKey, periodStart, periodEnd },
          transaction
       });
       throw new EntitlementLimitError(`Hard limit reached for feature ${featureKey}`, featureKey, entitlement.hardLimit);
    }

    return updatedCounter;
  }
}

export default EntitlementService;
