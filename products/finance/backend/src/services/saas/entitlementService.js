import { Op } from 'sequelize';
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
  static async getCurrentTenantPlan(tenantId, transaction = null) {
    const subscription = await TenantSubscription.findOne({
      where: {
        tenantId,
        status: { [Op.in]: ['ACTIVE', 'active'] }
      },
      include: [{ model: SaaSPlan, as: 'plan' }],
      transaction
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
        periodStart: new Date(now.getFullYear(), now.getMonth(), 1),
        periodEnd: new Date(now.getFullYear(), now.getMonth() + 1, 0, 23, 59, 59, 999)
      };
    }
    if (['ai_chatbot', 'api_calls'].includes(featureKey)) {
      const now = new Date();
      return {
        periodStart: new Date(now.getFullYear(), now.getMonth(), now.getDate()),
        periodEnd: new Date(now.getFullYear(), now.getMonth(), now.getDate(), 23, 59, 59, 999)
      };
    }
    return { periodStart: null, periodEnd: null };
  }

  /**
   * Retrieves the feature entitlement limits for a given plan
   */
  static async getFeatureEntitlement(planId, featureKey, transaction = null) {
    return FeatureEntitlement.findOne({
      where: { planId, featureKey },
      transaction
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
  static async incrementUsage(tenantId, featureKey, amount = 1, periodStart = null, periodEnd = null, externalTransaction = null) {
    const executeLogic = async (transaction) => {
      // 1. Resolve current plan
      const plan = await this.getCurrentTenantPlan(tenantId, transaction);
      if (!plan) throw new Error('No active plan found for tenant');

      // 2. Check entitlement exists
      const entitlement = await this.getFeatureEntitlement(plan.id, featureKey, transaction);
      if (!entitlement) throw new Error(`Feature ${featureKey} not entitled for current plan`);

      // 3. Try to get without lock first to avoid gap locks on non-existent rows
      let counter = await UsageCounter.findOne({
        where: { tenantId, featureKey, periodStart, periodEnd },
        transaction
      });

      // 4. Create if not exists (only one thread will succeed if they all raced)
      if (!counter) {
        try {
          counter = await UsageCounter.create({
            tenantId, featureKey, periodStart, periodEnd, value: 0
          }, { transaction });
        } catch (error) {
          if (error.name === 'SequelizeUniqueConstraintError') {
             // Another thread inserted it, so we can now safely fetch with lock
          } else {
             throw error;
          }
        }
      }

      // Now we know it exists (either we created it, or it was there, or another thread created it)
      // Fetch it WITH a row lock to serialize increments
      counter = await UsageCounter.findOne({
        where: { tenantId, featureKey, periodStart, periodEnd },
        lock: transaction.LOCK.UPDATE,
        transaction
      });

      // 5. Check hard limit BEFORE incrementing
      if (entitlement.hardLimit !== null && (counter.value + amount) > entitlement.hardLimit) {
        throw new EntitlementLimitError(`Hard limit reached for feature ${featureKey}`, featureKey, entitlement.hardLimit);
      }

      // 6. Update value
      counter.value += amount;
      await counter.save({ transaction });

      return counter;
    };

    if (externalTransaction) {
      return executeLogic(externalTransaction);
    } else {
      return sequelize.transaction(executeLogic);
    }
  }
}

export default EntitlementService;
