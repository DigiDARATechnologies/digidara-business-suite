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
import { protect, authorizeRoles } from '../../middleware/authMiddleware.js';
import { requireEntitlement } from '../../middleware/entitlementMiddleware.js';
import { USER_ROLES } from '../../models/User.js';

const router = express.Router();

// Apply 'protect' middleware to all expense routes
router.use(protect);

router.get('/expiring-soon', getExpiringSubscriptionsHandler);
router.post('/check-expiries', authorizeRoles(USER_ROLES.ADMIN), triggerSubscriptionExpiryHandler);

router.post('/', requireEntitlement('expenses'), createExpense);
router.get('/', getExpenses);
router.get('/:id', getExpenseById);
router.put('/:id', updateExpense);
router.delete('/:id', deleteExpense);

export default router;
