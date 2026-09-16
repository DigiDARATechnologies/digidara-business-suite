class BillingProviderService {
  /**
   * Create a customer in the payment provider.
   * @param {Object} tenant The tenant object
   * @param {Object} user The user object (owner)
   * @returns {Promise<String>} The provider's customer ID
   */
  async createCustomer(tenant, user) {
    throw new Error('Method not implemented');
  }

  /**
   * Create a subscription for a customer.
   * @param {String} customerId The provider's customer ID
   * @param {String} planId The provider's plan ID
   * @returns {Promise<Object>} Object containing { subscriptionId, status, url (optional) }
   */
  async createSubscription(customerId, planId) {
    throw new Error('Method not implemented');
  }

  /**
   * Cancel an active subscription.
   * @param {String} subscriptionId The provider's subscription ID
   * @param {Boolean} atPeriodEnd Whether to cancel at period end or immediately
   */
  async cancelSubscription(subscriptionId, atPeriodEnd = true) {
    throw new Error('Method not implemented');
  }

  /**
   * Verify an incoming webhook signature.
   * @param {String} payload Raw request body
   * @param {String} signature Signature header value
   * @param {String} secret Webhook secret
   * @returns {Boolean} true if valid
   */
  verifyWebhookSignature(payload, signature, secret) {
    throw new Error('Method not implemented');
  }
}

export default BillingProviderService;
