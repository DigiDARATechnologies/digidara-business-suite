import express from 'express';
import {
  getSubscription,
  getEntitlements,
  getFeatureEntitlement,
  getUsage,
  getFeatureUsage,
  getSummary,
  getPlans
} from '../../controllers/saas/saasController.js';
import { protect } from '../../middleware/authMiddleware.js';

const router = express.Router();

// All SaaS APIs require authentication
router.use(protect);

router.get('/subscription', getSubscription);
router.get('/plans', getPlans);
router.get('/entitlements', getEntitlements);
router.get('/entitlements/summary', getSummary);
router.get('/entitlements/:feature', getFeatureEntitlement);
router.get('/usage', getUsage);
router.get('/usage/:feature', getFeatureUsage);

export default router;
