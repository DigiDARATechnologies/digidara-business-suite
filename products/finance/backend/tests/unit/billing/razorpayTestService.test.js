import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import * as razorpay from '../../../src/services/billing/razorpayTestService.js';

const TEST_ENV = { RAZORPAY_KEY_ID: 'rzp_test_abc123', RAZORPAY_KEY_SECRET: 'test_secret_value' };
const sign = (orderId, paymentId, secret = TEST_ENV.RAZORPAY_KEY_SECRET) =>
  crypto.createHmac('sha256', secret).update(`${orderId}|${paymentId}`).digest('hex');
const fakeFetch = (status, body) => async () => ({ status, json: async () => body });

test('status reports test mode and never leaks the secret', () => {
  const result = razorpay.status(TEST_ENV);
  assert.deepEqual(result, { configured: true, test_mode: true, key_id: 'rzp_test_abc123' });
  assert.ok(!JSON.stringify(result).includes(TEST_ENV.RAZORPAY_KEY_SECRET));
});

test('status hides a live key id', () => {
  const result = razorpay.status({ RAZORPAY_KEY_ID: 'rzp_live_zzz', RAZORPAY_KEY_SECRET: 's' });
  assert.equal(result.test_mode, false);
  assert.equal(result.key_id, '');
});

test('createOrder refuses live keys without calling Razorpay', async () => {
  let called = false;
  await assert.rejects(
    razorpay.createOrder(100, 'r', { env: { RAZORPAY_KEY_ID: 'rzp_live_zzz', RAZORPAY_KEY_SECRET: 's' }, fetchImpl: async () => { called = true; } }),
    (error) => error.status === 403,
  );
  assert.equal(called, false);
});

test('createOrder returns 503 when keys are missing', async () => {
  await assert.rejects(razorpay.createOrder(100, 'r', { env: {} }), (error) => error.status === 503);
});

test('createOrder posts a bounded order with basic auth', async () => {
  let seen;
  const fetchImpl = async (url, options) => { seen = { url, options }; return { status: 200, json: async () => ({ id: 'order_X1', amount: 2500, currency: 'INR' }) }; };
  const order = await razorpay.createOrder(2500, 'fin_test_1', { env: TEST_ENV, fetchImpl });
  assert.deepEqual(order, { order_id: 'order_X1', amount: 2500, currency: 'INR', key_id: 'rzp_test_abc123' });
  assert.equal(seen.url, 'https://api.razorpay.com/v1/orders');
  assert.equal(JSON.parse(seen.options.body).amount, 2500);
  assert.equal(seen.options.headers.Authorization, `Basic ${Buffer.from('rzp_test_abc123:test_secret_value').toString('base64')}`);
});

test('a Razorpay failure is a 502 without upstream detail', async () => {
  await assert.rejects(
    razorpay.createOrder(100, 'r', { env: TEST_ENV, fetchImpl: fakeFetch(401, { error: { description: 'secret detail' } }) }),
    (error) => error.status === 502 && !error.message.includes('secret detail'),
  );
});

test('amount defaults and is bounded', () => {
  assert.equal(razorpay.normalizeAmountPaise(undefined), 100);
  assert.equal(razorpay.normalizeAmountPaise('250'), 250);
  for (const bad of [99, 50_001, 'abc', 100.5, true, -5]) {
    assert.throws(() => razorpay.normalizeAmountPaise(bad), razorpay.RazorpayTestError, String(bad));
  }
});

test('verifyPaymentSignature accepts only the correct signature', () => {
  assert.equal(razorpay.verifyPaymentSignature('order_X1', 'pay_Y2', sign('order_X1', 'pay_Y2'), TEST_ENV), true);
  assert.equal(razorpay.verifyPaymentSignature('order_X1', 'pay_Y2', sign('order_X1', 'pay_OTHER'), TEST_ENV), false);
  assert.equal(razorpay.verifyPaymentSignature('order_X1', 'pay_Y2', sign('order_X1', 'pay_Y2', 'another'), TEST_ENV), false);
  assert.equal(razorpay.verifyPaymentSignature('order_X1', 'pay_Y2', 'short', TEST_ENV), false);
  assert.equal(razorpay.verifyPaymentSignature('', '', '', TEST_ENV), false);
  assert.equal(razorpay.verifyPaymentSignature('order_X1', 'pay_Y2', sign('order_X1', 'pay_Y2'), {}), false);
});

test('fetchPaymentSummary is best-effort and never throws', async () => {
  const summary = await razorpay.fetchPaymentSummary('pay_Y2', { env: TEST_ENV, fetchImpl: fakeFetch(200, { status: 'captured', method: 'card', amount: 100, currency: 'INR' }) });
  assert.equal(summary.status, 'captured');
  assert.equal(await razorpay.fetchPaymentSummary('pay_Y2', { env: TEST_ENV, fetchImpl: async () => { throw new Error('boom'); } }), null);
  assert.equal(await razorpay.fetchPaymentSummary('pay_Y2', { env: {} }), null);
});
