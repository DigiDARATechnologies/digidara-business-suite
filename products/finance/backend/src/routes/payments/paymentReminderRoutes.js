import express from 'express';
import { protect, authorizeRoles } from '../../middleware/authMiddleware.js';
import { USER_ROLES } from '../../models/User.js';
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
router.post('/trigger', authorizeRoles(USER_ROLES.ADMIN), triggerReminders);

export default router;
