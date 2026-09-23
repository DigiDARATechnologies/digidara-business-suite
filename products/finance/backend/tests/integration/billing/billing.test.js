import test from 'node:test';
import assert from 'node:assert/strict';
import request from 'supertest';
import crypto from 'node:crypto';
import app from '../../../src/app.js';
import sequelize from '../../../src/config/db.js';
import { Tenant, User, WebhookEvent } from '../../../src/models/associations.js';

test('Billing Webhook API', async (t) => {
  await WebhookEvent.sync({ force: true });
  const timestamp = Date.now();
  const secret = process.env.RAZORPAY_WEBHOOK_SECRET || 'dummy_secret';
  
  // Create dummy test records
  const tenant = await Tenant.create({ name: 'Billing Test Tenant', slug: `billing-tenant-${timestamp}`, status: 'Active' });
  
  const generateSignature = (payload, secret) => {
    return crypto.createHmac('sha256', secret).update(payload).digest('hex');
  };

  process.env.RAZORPAY_WEBHOOK_SECRET = secret;

  await t.test('POST /api/billing/webhook - Validates signature', async () => {
    const payload = JSON.stringify({ event: 'subscription.charged', account_id: 'acc_test' });
    const signature = generateSignature(payload, 'wrong_secret');

    const res = await request(app)
      .post('/api/billing/webhook')
      .set('x-razorpay-signature', signature)
      .set('x-razorpay-event-id', `evt_${timestamp}_1`)
      .set('content-type', 'application/json')
      .send(payload);

    assert.strictEqual(res.status, 400);
    assert.strictEqual(res.body.message, 'Invalid signature');
  });

  await t.test('POST /api/billing/webhook - Idempotent processing', async () => {
    process.env.RAZORPAY_WEBHOOK_SECRET = secret;
    const payload = JSON.stringify({ event: 'subscription.charged', account_id: 'acc_test' });
    const signature = generateSignature(payload, secret);
    const eventId = `evt_${timestamp}_2`;

    const res1 = await request(app)
      .post('/api/billing/webhook')
      .set('x-razorpay-signature', signature)
      .set('x-razorpay-event-id', eventId)
      .set('content-type', 'application/json')
      .send(payload);

    assert.strictEqual(res1.status, 200);

    // Verify it was saved
    const evt1 = await WebhookEvent.findByPk(eventId);
    assert.strictEqual(evt1.status, 'PROCESSED');

    // Send duplicate webhook
    const res2 = await request(app)
      .post('/api/billing/webhook')
      .set('x-razorpay-signature', signature)
      .set('x-razorpay-event-id', eventId)
      .set('content-type', 'application/json')
      .send(payload);

    assert.strictEqual(res2.status, 200);

    // Ensure it didn't create a new one
    const count = await WebhookEvent.count({ where: { eventId } });
    assert.strictEqual(count, 1);
  });
});
