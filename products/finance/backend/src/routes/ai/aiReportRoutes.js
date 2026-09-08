import express from 'express';
import { createAiReport } from '../../controllers/ai/aiReportController.js';
import { protect } from '../../middleware/authMiddleware.js';
import { aiReportRateLimit } from '../../middleware/rateLimit.js';

const router = express.Router();
router.post('/report', protect, aiReportRateLimit, createAiReport);

export default router;
