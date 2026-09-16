import express from 'express';
import {
  createExpense,
  getExpenses,
  getExpenseById,
  updateExpense,
  deleteExpense,
  getExpiringSubscriptionsHandler,
  triggerSubscriptionExpiryHandler,
} from '../../controllers/expenses/expenseController.js';
import { protect } from '../../middleware/authMiddleware.js';
import { requireEntitlement } from '../../middleware/entitlementMiddleware.js';

const router = express.Router();

// Apply 'protect' middleware to all expense routes
router.use(protect);

router.get('/expiring-soon', getExpiringSubscriptionsHandler);
router.post('/check-expiries', triggerSubscriptionExpiryHandler);

router.post('/', requireEntitlement('expenses'), createExpense);
router.get('/', getExpenses);
router.get('/:id', getExpenseById);
router.put('/:id', updateExpense);
router.delete('/:id', deleteExpense);

export default router;
