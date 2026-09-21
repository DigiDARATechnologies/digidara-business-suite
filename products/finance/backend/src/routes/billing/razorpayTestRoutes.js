import express from 'express';
import { protect, authorizeRoles } from '../../middleware/authMiddleware.js';
import { USER_ROLES } from '../../models/User.js';
import * as razorpay from '../../services/billing/razorpayTestService.js';

const router = express.Router();
router.use(protect, authorizeRoles(USER_ROLES.ADMIN));

const sendError = (res, error) => {
  if (error instanceof razorpay.RazorpayTestError) return res.status(error.status).json({ message: error.message });
  throw error;
};

router.get('/config', (req, res) => res.json(razorpay.status()));

router.post('/order', async (req, res) => {
  try {
    const amount = razorpay.normalizeAmountPaise(req.body?.amount_paise);
    const order = await razorpay.createOrder(amount, `fin_test_${req.user.id}_${Date.now()}`);
    return res.status(201).json(order);
  } catch (error) {
    return sendError(res, error);
  }
});

router.post('/verify', async (req, res) => {
  const { razorpay_order_id: orderId, razorpay_payment_id: paymentId, razorpay_signature: signature } = req.body || {};
  if (!razorpay.verifyPaymentSignature(String(orderId || ''), String(paymentId || ''), String(signature || ''))) {
    return res.status(400).json({ verified: false, message: 'Signature verification failed' });
  }
  return res.json({ verified: true, payment: await razorpay.fetchPaymentSummary(String(paymentId)) });
});

export default router;
