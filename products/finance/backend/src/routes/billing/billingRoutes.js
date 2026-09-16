import express from 'express';
import { checkout, webhook } from '../../controllers/billing/billingController.js';
import { protect } from '../../middleware/authMiddleware.js';

const router = express.Router();

// The webhook requires raw body for signature validation
router.post('/webhook', express.raw({ type: 'application/json' }), (req, res, next) => {
  req.rawBody = req.body;
  next();
}, webhook);

// Protect the checkout route so we have req.tenant and req.user
router.use(protect);
router.post('/checkout', checkout);

export default router;
