import asyncHandler from '../../middleware/asyncHandler.js';
import EntitlementService from '../../services/saas/entitlementService.js';
import TenantSubscription from '../../models/TenantSubscription.js';
import SaaSPlan from '../../models/SaaSPlan.js';
import FeatureEntitlement from '../../models/FeatureEntitlement.js';
import UsageCounter from '../../models/UsageCounter.js';
import { checkoutEnabled } from '../billing/billingController.js';

export const getSubscription = asyncHandler(async (req, res) => {
  const tenantId = req.tenant.id;
  const subscription = await TenantSubscription.findOne({
    where: { tenantId, status: 'ACTIVE' },
    include: [{ model: SaaSPlan, as: 'plan' }]
  });

  if (!subscription) {
    return res.status(404).json({ message: 'No active subscription found for this tenant.' });
  }

  res.status(200).json({
    success: true,
    subscription: {
      id: subscription.id,
      status: subscription.status,
      startDate: subscription.startDate,
      endDate: subscription.endDate,
      plan: subscription.plan ? {
        id: subscription.plan.id,
        name: subscription.plan.name,
        slug: subscription.plan.slug,
        price: subscription.plan.price,
        billingInterval: subscription.plan.billingInterval
      } : null
    }
  });
});

export const getEntitlements = asyncHandler(async (req, res) => {
  const tenantId = req.tenant.id;
  const plan = await EntitlementService.getCurrentTenantPlan(tenantId);
  
  if (!plan) {
    return res.status(404).json({ message: 'No active plan found for this tenant.' });
  }

  const entitlements = await FeatureEntitlement.findAll({
    where: { planId: plan.id }
  });

  res.status(200).json({
    success: true,
    plan: {
      id: plan.id,
      name: plan.name,
      slug: plan.slug
    },
    entitlements: entitlements.map(e => ({
      featureKey: e.featureKey,
      hardLimit: e.hardLimit,
      softLimit: e.softLimit,
      resetInterval: e.resetInterval
    }))
  });
});

export const getFeatureEntitlement = asyncHandler(async (req, res) => {
  const tenantId = req.tenant.id;
  const { feature } = req.params;
  
  const plan = await EntitlementService.getCurrentTenantPlan(tenantId);
  
  if (!plan) {
    return res.status(404).json({ message: 'No active plan found for this tenant.' });
  }

  const entitlement = await EntitlementService.getFeatureEntitlement(plan.id, feature);

  if (!entitlement) {
    return res.status(404).json({ message: `Feature entitlement '${feature}' not found for current plan.` });
  }

  res.status(200).json({
    success: true,
    featureKey: entitlement.featureKey,
    hardLimit: entitlement.hardLimit,
    softLimit: entitlement.softLimit,
    resetInterval: entitlement.resetInterval
  });
});

export const getUsage = asyncHandler(async (req, res) => {
  const tenantId = req.tenant.id;
  const plan = await EntitlementService.getCurrentTenantPlan(tenantId);
  
  if (!plan) {
    return res.status(404).json({ message: 'No active plan found for this tenant.' });
  }

  const entitlements = await FeatureEntitlement.findAll({
    where: { planId: plan.id }
  });

  const usageData = [];
  
  for (const entitlement of entitlements) {
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds(entitlement.featureKey);
    const usage = await EntitlementService.getUsage(tenantId, entitlement.featureKey, periodStart, periodEnd);
    
    usageData.push({
      featureKey: entitlement.featureKey,
      value: usage ? usage.value : 0,
      periodStart,
      periodEnd
    });
  }

  res.status(200).json({
    success: true,
    usage: usageData
  });
});

export const getFeatureUsage = asyncHandler(async (req, res) => {
  const tenantId = req.tenant.id;
  const { feature } = req.params;
  
  const plan = await EntitlementService.getCurrentTenantPlan(tenantId);
  
  if (!plan) {
    return res.status(404).json({ message: 'No active plan found for this tenant.' });
  }

  const entitlement = await EntitlementService.getFeatureEntitlement(plan.id, feature);
  
  if (!entitlement) {
    return res.status(404).json({ message: `Feature '${feature}' not entitled for current plan.` });
  }

  const { periodStart, periodEnd } = EntitlementService.getPeriodBounds(feature);
  const usage = await EntitlementService.getUsage(tenantId, feature, periodStart, periodEnd);

  res.status(200).json({
    success: true,
    featureKey: feature,
    value: usage ? usage.value : 0,
    periodStart,
    periodEnd
  });
});

export const getSummary = asyncHandler(async (req, res) => {
  const tenantId = req.tenant.id;
  
  const plan = await EntitlementService.getCurrentTenantPlan(tenantId);
  
  if (!plan) {
    return res.status(404).json({ message: 'No active plan found for this tenant.' });
  }

  const entitlements = await FeatureEntitlement.findAll({
    where: { planId: plan.id }
  });

  const summary = [];

  for (const entitlement of entitlements) {
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds(entitlement.featureKey);
    const usage = await EntitlementService.getUsage(tenantId, entitlement.featureKey, periodStart, periodEnd);
    
    const currentUsage = usage ? usage.value : 0;
    const hardLimit = entitlement.hardLimit;
    const softLimit = entitlement.softLimit;
    
    const hardLimitReached = hardLimit !== null && currentUsage >= hardLimit;
    const softLimitReached = softLimit !== null && currentUsage >= softLimit;
    
    summary.push({
      feature: entitlement.featureKey,
      usage: currentUsage,
      softLimit,
      hardLimit,
      remaining: hardLimit !== null ? Math.max(0, hardLimit - currentUsage) : null,
      softLimitReached,
      hardLimitReached,
      periodStart,
      periodEnd
    });
  }

  res.status(200).json({
    success: true,
    plan: {
      id: plan.id,
      name: plan.name,
      slug: plan.slug
    },
    summary
  });
});

// Paid plans with their limits, for the Plan & Usage page.
export const getPlans = asyncHandler(async (req, res) => {
  const { SaaSPlan, FeatureEntitlement } = await import('../../models/associations.js');
  const plans = await SaaSPlan.findAll({ where: { active: true }, order: [['price', 'ASC']] });
  const paid = plans.filter((p) => Number(p.price) > 0);
  const entitlements = await FeatureEntitlement.findAll({ where: { planId: paid.map((p) => p.id) } });
  res.json({
    success: true,
    data: paid.map((p) => ({
      id: p.id, slug: p.slug, name: p.name, description: p.description,
      price: Number(p.price), currency: p.currency, billingInterval: p.billingInterval,
      limits: Object.fromEntries(entitlements.filter((e) => e.planId === p.id).map((e) => [e.featureKey, e.hardLimit])),
    })),
    onlinePayment: checkoutEnabled() && paid.some((p) => Boolean(process.env[`RAZORPAY_PLAN_${p.slug.toUpperCase()}`])),
  });
});
