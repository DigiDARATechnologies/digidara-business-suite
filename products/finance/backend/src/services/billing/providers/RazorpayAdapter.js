import Razorpay from 'razorpay';
import crypto from 'node:crypto';
import BillingProviderService from '../BillingProviderService.js';

class RazorpayAdapter extends BillingProviderService {
  constructor() {
    super();
    this.razorpay = new Razorpay({
      key_id: process.env.RAZORPAY_KEY_ID || 'rzp_test_dummy',
      key_secret: process.env.RAZORPAY_KEY_SECRET || 'dummy_secret',
    });
  }

  async createCustomer(tenant, user) {
    const customer = await this.razorpay.customers.create({
      name: tenant.name,
      email: tenant.billingEmail || user.email,
      contact: user.phone || undefined,
      notes: {
        tenantId: tenant.id,
      },
    });
    return customer.id;
  }

  async createSubscription(customerId, planId) {
    const subscription = await this.razorpay.subscriptions.create({
      plan_id: planId,
      customer_id: customerId,
      total_count: 1200, // E.g. max billing cycles
      notes: {
        customerId,
      },
    });
    return {
      subscriptionId: subscription.id,
      status: subscription.status,
      url: subscription.short_url,
    };
  }

  async cancelSubscription(subscriptionId, atPeriodEnd = true) {
    await this.razorpay.subscriptions.cancel(subscriptionId, atPeriodEnd ? 1 : 0);
  }

  verifyWebhookSignature(payload, signature, secret) {
    const expectedSignature = crypto
      .createHmac('sha256', secret)
      .update(payload)
      .digest('hex');
    return expectedSignature === signature;
  }
}

export default new RazorpayAdapter();
