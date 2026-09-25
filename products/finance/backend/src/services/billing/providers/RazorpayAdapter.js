import Razorpay from 'razorpay';
import crypto from 'node:crypto';
import BillingProviderService from '../BillingProviderService.js';

class RazorpayAdapter extends BillingProviderService {
  constructor() {
    super();
    if (process.env.RAZORPAY_KEY_ID && process.env.RAZORPAY_KEY_SECRET) {
      this.razorpay = new Razorpay({
        key_id: process.env.RAZORPAY_KEY_ID,
        key_secret: process.env.RAZORPAY_KEY_SECRET,
      });
    } else {
      console.warn('Razorpay credentials not set – Razorpay integration disabled');
      this.razorpay = null;
    }
  }

  async createCustomer(tenant, user) {
    if (!this.razorpay) {
      throw new Error('Razorpay not configured – cannot create customer');
    }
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
    if (!this.razorpay) {
      throw new Error('Razorpay not configured – cannot create subscription');
    }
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
    if (!this.razorpay) {
      console.warn('Razorpay not configured – cancelSubscription noop');
      return;
    }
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
