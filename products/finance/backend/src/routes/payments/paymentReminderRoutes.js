import express from 'express';
import { protect } from '../../middleware/authMiddleware.js';
import {
  listPaymentReminders,
  triggerReminders,
  getReminderStatsHandler,
} from '../../controllers/payments/paymentReminderController.js';

const router = express.Router();
router.use(protect);

// GET history & stats
router.get('/', listPaymentReminders);
router.get('/stats', getReminderStatsHandler);

// POST manual trigger
router.post('/trigger', triggerReminders);

export default router;
