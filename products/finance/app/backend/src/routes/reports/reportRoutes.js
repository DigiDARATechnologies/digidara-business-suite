import express from 'express';
import { getDashboardSummary, generateReport } from '../../controllers/reports/reportController.js';
import { protect } from '../../middleware/authMiddleware.js';

const router = express.Router();

router.use(protect);

router.get('/dashboard', getDashboardSummary);
router.post('/generate', generateReport);

export default router;
