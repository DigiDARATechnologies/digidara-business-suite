import express from 'express';
import { protect } from '../../middleware/authMiddleware.js';
import {
  listNeedsReview,
  getPaymentMatchResult,
  confirmMatch,
  dismissMatch,
} from '../../controllers/payments/paymentMatchController.js';

const router = express.Router();
router.use(protect);

// Review queue
router.get('/review', listNeedsReview);

// Per-payment match lookup
router.get('/payment/:paymentId', getPaymentMatchResult);

// Human review actions
router.post('/:matchId/confirm', confirmMatch);
router.post('/:matchId/dismiss', dismissMatch);

export default router;
