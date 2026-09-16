import EntitlementService, { EntitlementLimitError } from '../services/saas/entitlementService.js';
import { recordSecurityEvent } from '../services/audit/auditService.js';

/**
 * Middleware to enforce SaaS plan entitlements for a specific feature.
 * Performs a fast pre-check and blocks the request if the hard limit is reached.
 * Sets `req.entitlementWarning` if the soft limit is reached.
 * 
 * @param {string} featureKey - The feature entitlement key (e.g., 'invoices', 'users')
 * @param {function|number} amountFn - Function to calculate the requested amount from `req`, or a static number.
 */
export const requireEntitlement = (featureKey, amountFn = 1) => async (req, res, next) => {
  try {
    if (!req.tenant || !req.tenant.id) {
      return res.status(401).json({ message: 'Tenant authentication required for entitlement check.' });
    }

    const amount = typeof amountFn === 'function' ? amountFn(req) : amountFn;
    
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds(featureKey);

    const entitlementCheck = await EntitlementService.checkEntitlement(req.tenant.id, featureKey, amount, periodStart, periodEnd);

    if (!entitlementCheck.allowed) {
      // Audit log the violation
      await recordSecurityEvent({
        action: 'ENTITLEMENT_VIOLATION',
        description: `Entitlement limit reached for ${featureKey}.`,
        metadata: {
          featureKey,
          currentUsage: entitlementCheck.currentUsage,
          hardLimit: entitlementCheck.hardLimit,
          requestedAmount: amount
        },
        context: {
          actorUserId: req.user?.id,
          ipAddress: req.ip,
          userAgent: req.get?.('user-agent'),
          tenantId: req.tenant.id
        }
      });

      return res.status(429).json({
        success: false,
        code: 'ENTITLEMENT_LIMIT_REACHED',
        feature: featureKey,
        message: `${featureKey.charAt(0).toUpperCase() + featureKey.slice(1)} limit reached for the current plan.`
      });
    }

    if (entitlementCheck.warning) {
      req.entitlementWarning = {
        code: 'ENTITLEMENT_SOFT_LIMIT',
        feature: featureKey
      };
    }

    next();
  } catch (error) {
    next(error);
  }
};
