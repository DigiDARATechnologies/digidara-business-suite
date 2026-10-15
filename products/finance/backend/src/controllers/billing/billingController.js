import asyncHandler from '../../middleware/asyncHandler.js';
import { Tenant, User, SaaSPlan, TenantSubscription, WebhookEvent } from '../../models/associations.js';
import billingAdapter from '../../services/billing/providers/RazorpayAdapter.js';
import sequelize from '../../config/db.js';

// Online checkout is off while Razorpay runs on test keys (a test card would
// otherwise activate a real plan for free). BILLING_CHECKOUT_ENABLED overrides.
export const checkoutEnabled = () => {
  const flag = (process.env.BILLING_CHECKOUT_ENABLED || '').trim().toLowerCase();
  if (flag) return ['1', 'true', 'yes', 'on'].includes(flag);
  return !(process.env.RAZORPAY_KEY_ID || '').trim().startsWith('rzp_test_');
};
export const CHECKOUT_CLOSED_MESSAGE = 'Online payment is opening soon. Please contact DigiDARA to upgrade your plan.';

export const checkout = asyncHandler(async (req, res) => {
  if (!checkoutEnabled()) {
    return res.status(503).json({ success: false, message: CHECKOUT_CLOSED_MESSAGE });
  }
  const { planId } = req.body;
  const tenant = req.tenant;
  
  if (!planId) {
    return res.status(400).json({ success: false, message: 'Plan ID is required' });
  }

  const plan = await SaaSPlan.findByPk(planId);
  if (!plan || !plan.active || Number(plan.price) <= 0) {
    return res.status(404).json({ success: false, message: 'Plan not found' });
  }
  const providerPlanId = process.env[`RAZORPAY_PLAN_${plan.slug.toUpperCase()}`];
  if (!providerPlanId) {
    return res.status(503).json({ success: false, message: 'This plan is not available for online payment yet.' });
  }
  const current = await TenantSubscription.findOne({ where: { tenantId: tenant.id }, include: [{ model: SaaSPlan, as: 'plan' }] });
  if (current && current.status === 'ACTIVE' && Number(current.plan?.price) > 0) {
    return res.status(409).json({ success: false, message: 'Cancel your current plan before choosing another.' });
  }

  // Create customer if not exists
  let customerId = tenant.providerCustomerId;
  if (!customerId) {
    customerId = await billingAdapter.createCustomer(tenant, req.user);
    await tenant.update({ providerCustomerId: customerId });
  }

  // Create the provider subscription and remember which plan it is for, so
  // the "subscription.charged" webhook can find and activate it.
  const sub = await billingAdapter.createSubscription(customerId, providerPlanId);
  if (current) {
    await current.update({ providerSubscriptionId: sub.subscriptionId, pendingPlanId: plan.id });
  } else {
    await TenantSubscription.create({
      tenantId: tenant.id, planId: plan.id, pendingPlanId: plan.id, status: 'TRIALING',
      startDate: new Date(), providerSubscriptionId: sub.subscriptionId,
    });
  }

  res.json({
    success: true,
    subscriptionId: sub.subscriptionId,
    status: sub.status,
    url: sub.url
  });
});

export const webhook = asyncHandler(async (req, res) => {
  const signature = req.headers['x-razorpay-signature'];
  let payload = req.rawBody || req.body;
  
  if (Buffer.isBuffer(payload)) {
    payload = payload.toString('utf8');
  } else if (typeof payload === 'object') {
    payload = JSON.stringify(payload);
  }

  const secret = process.env.RAZORPAY_WEBHOOK_SECRET;
  if (!secret || secret.trim() === '') {
    return res.status(503).json({ success: false, message: 'Webhook verification is not configured' });
  }

  if (!billingAdapter.verifyWebhookSignature(payload, signature, secret)) {
    return res.status(400).json({ success: false, message: 'Invalid signature' });
  }

  const event = JSON.parse(payload);
  const eventId = req.headers['x-razorpay-event-id'] || event.account_id + '_' + Date.now();

  // Idempotency guard via transaction
  const t = await sequelize.transaction();
  try {
    const [webhookEvent, created] = await WebhookEvent.findOrCreate({
      where: { eventId },
      defaults: { type: event.event, status: 'PROCESSED', processedAt: new Date() },
      transaction: t,
    });

    if (!created && webhookEvent.status === 'PROCESSED') {
      await t.rollback();
      return res.status(200).send('OK'); // Already processed
    }

    const payloadEntity = event.payload?.subscription?.entity;
    
    if (event.event === 'subscription.charged') {
      if (payloadEntity) {
        const sub = await TenantSubscription.findOne({ 
          where: { providerSubscriptionId: payloadEntity.id },
          transaction: t 
        });
        if (sub) {
          await sub.update({
            status: 'ACTIVE',
            ...(sub.pendingPlanId ? { planId: sub.pendingPlanId, pendingPlanId: null } : {}),
            currentPeriodStart: new Date(payloadEntity.current_start * 1000),
            currentPeriodEnd: new Date(payloadEntity.current_end * 1000),
          }, { transaction: t });
        }
      }
    } else if (event.event === 'subscription.halted') {
      if (payloadEntity) {
        const sub = await TenantSubscription.findOne({ 
          where: { providerSubscriptionId: payloadEntity.id },
          transaction: t 
        });
        if (sub) {
          await sub.update({ status: 'PASTDUE' }, { transaction: t });
        }
      }
    } else if (event.event === 'subscription.cancelled') {
      if (payloadEntity) {
        const sub = await TenantSubscription.findOne({ 
          where: { providerSubscriptionId: payloadEntity.id },
          transaction: t 
        });
        if (sub) {
          await sub.update({ status: 'CANCELLED' }, { transaction: t });
        }
      }
    }

    if (!created) {
      await webhookEvent.update({ status: 'PROCESSED', processedAt: new Date() }, { transaction: t });
    }

    await t.commit();
    res.status(200).send('OK');
  } catch (error) {
    await t.rollback();
    console.error('Webhook processing failed:', error);
    res.status(500).send('Internal Server Error');
  }
});
