// Razorpay TEST-mode helpers for the admin "Razorpay test" page.
// Card/UPI capture happens inside Razorpay's hosted Checkout widget; the server
// only creates an order (with the secret) and verifies the returned signature.
// Anything that is not a `rzp_test_` key is refused, so this can never move
// real money. Dependency-free on purpose (node:crypto + global fetch).
import crypto from 'node:crypto';

export const API_BASE = 'https://api.razorpay.com/v1';
export const TEST_KEY_PREFIX = 'rzp_test_';
export const MIN_AMOUNT_PAISE = 100; // Razorpay minimum order is Rs 1
export const MAX_AMOUNT_PAISE = 50_000; // Rs 500 ceiling: this is a test page
export const DEFAULT_AMOUNT_PAISE = 100;
const REQUEST_TIMEOUT_MS = 15_000;

export class RazorpayTestError extends Error {
  constructor(message, status = 400) {
    super(message);
    this.name = 'RazorpayTestError';
    this.status = status;
  }
}

const credentials = (env) => ({
  keyId: (env.RAZORPAY_KEY_ID || '').trim(),
  keySecret: (env.RAZORPAY_KEY_SECRET || '').trim(),
});

export function status(env = process.env) {
  const { keyId, keySecret } = credentials(env);
  const testMode = keyId.startsWith(TEST_KEY_PREFIX);
  // The key id is the publishable half; the secret is never returned.
  return { configured: Boolean(keyId && keySecret), test_mode: testMode, key_id: testMode ? keyId : '' };
}

function requireTestCredentials(env) {
  const { keyId, keySecret } = credentials(env);
  if (!keyId || !keySecret) throw new RazorpayTestError('Razorpay keys are not configured on the server.', 503);
  if (!keyId.startsWith(TEST_KEY_PREFIX)) {
    throw new RazorpayTestError('Refusing to run: this page only works with Razorpay TEST keys (rzp_test_...).', 403);
  }
  return { keyId, keySecret };
}

export function normalizeAmountPaise(value) {
  if (value === undefined || value === null || value === '') return DEFAULT_AMOUNT_PAISE;
  if (typeof value === 'boolean') throw new RazorpayTestError('Amount must be a whole number of paise.');
  const number = Number(value);
  if (!Number.isInteger(number)) throw new RazorpayTestError('Amount must be a whole number of paise.');
  if (number < MIN_AMOUNT_PAISE || number > MAX_AMOUNT_PAISE) {
    throw new RazorpayTestError(`Amount must be between ${MIN_AMOUNT_PAISE} and ${MAX_AMOUNT_PAISE} paise (Rs 1 - Rs 500).`);
  }
  return number;
}

const basicAuth = (keyId, keySecret) => `Basic ${Buffer.from(`${keyId}:${keySecret}`).toString('base64')}`;

export async function createOrder(amountPaise, receipt, { env = process.env, fetchImpl = fetch } = {}) {
  const { keyId, keySecret } = requireTestCredentials(env);
  let response;
  try {
    response = await fetchImpl(`${API_BASE}/orders`, {
      method: 'POST',
      headers: { Authorization: basicAuth(keyId, keySecret), 'Content-Type': 'application/json' },
      body: JSON.stringify({
        amount: amountPaise,
        currency: 'INR',
        receipt: String(receipt).slice(0, 40),
        notes: { source: 'digidara-finance-razorpay-test' },
      }),
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  } catch {
    throw new RazorpayTestError('Could not reach Razorpay. Try again.', 502);
  }
  if (response.status !== 200) throw new RazorpayTestError('Razorpay rejected the order request. Check the test keys.', 502);
  const order = await response.json();
  return { order_id: order.id, amount: order.amount, currency: order.currency, key_id: keyId };
}

// HMAC-SHA256(order_id|payment_id) with the key secret, compared in constant time.
export function verifyPaymentSignature(orderId, paymentId, signature, env = process.env) {
  const { keySecret } = credentials(env);
  if (!orderId || !paymentId || !signature || !keySecret) return false;
  const expected = crypto.createHmac('sha256', keySecret).update(`${orderId}|${paymentId}`).digest('hex');
  const given = Buffer.from(String(signature));
  const wanted = Buffer.from(expected);
  return given.length === wanted.length && crypto.timingSafeEqual(given, wanted);
}

// Best-effort status lookup for display; never throws.
export async function fetchPaymentSummary(paymentId, { env = process.env, fetchImpl = fetch } = {}) {
  try {
    const { keyId, keySecret } = requireTestCredentials(env);
    const response = await fetchImpl(`${API_BASE}/payments/${encodeURIComponent(paymentId)}`, {
      headers: { Authorization: basicAuth(keyId, keySecret) },
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
    if (response.status !== 200) return null;
    const payment = await response.json();
    return { status: payment.status, method: payment.method, amount: payment.amount, currency: payment.currency };
  } catch {
    return null;
  }
}
