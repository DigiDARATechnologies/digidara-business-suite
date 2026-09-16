import express from 'express';
import { getDashboardAiInsights } from '../../controllers/ai/aiInsightsController.js';
import {
  getCashPositionInsights,
  getClientInsights,
  getDecisionInsights,
  getExpenseInsights,
  getInvoiceInsights,
} from '../../controllers/ai/aiModuleInsightsController.js';
import { protect } from '../../middleware/authMiddleware.js';

const router = express.Router();

router.get('/dashboard', protect, getDashboardAiInsights);
router.get('/invoices', protect, getInvoiceInsights);
router.get('/expenses', protect, getExpenseInsights);
router.get('/clients', protect, getClientInsights);
router.get('/cash-position', protect, getCashPositionInsights);
router.get('/decision', protect, getDecisionInsights);

export default router;
