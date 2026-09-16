// src/services/saas/tenantSubscriptionService.js
import TenantSubscription from '../../models/TenantSubscription.js';
import SaaSPlan from '../../models/SaaSPlan.js';

class TenantSubscriptionService {
  // Retrieve the current subscription for the tenant attached to the request (req.tenant)
  static async getCurrentSubscription(req) {
    const tenantId = req.tenant?.id;
    if (!tenantId) return null;
    return TenantSubscription.findOne({
      where: { tenantId },
      include: [{ model: SaaSPlan, as: 'plan' }]
    });
  }

  static async listPlans() {
    return SaaSPlan.findAll({ where: { active: true } });
  }
}

export default TenantSubscriptionService;
