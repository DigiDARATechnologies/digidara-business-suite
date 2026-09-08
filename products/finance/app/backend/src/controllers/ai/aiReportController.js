import asyncHandler from '../../middleware/asyncHandler.js';
import { generateAiFinancialReport, resolveReportPeriod } from '../../services/ai/reports/aiReportService.js';

export const createAiReport = asyncHandler(async (req, res) => {
  const period = resolveReportPeriod(req.body);
  const report = await generateAiFinancialReport({ period, userId: req.user?.id });
  return res.status(200).json(report);
});
