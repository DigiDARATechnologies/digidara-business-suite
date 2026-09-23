import asyncHandler from '../../middleware/asyncHandler.js';
import { generateAiFinancialReport, resolveReportPeriod } from '../../services/ai/reports/aiReportService.js';
import { loadFinanceSnapshot } from '../../services/finance/financeDataService.js';

export const createAiReport = asyncHandler(async (req, res) => {
  const period = resolveReportPeriod(req.body);
  const snapshot = await loadFinanceSnapshot(req.tenant.id);
  const report = await generateAiFinancialReport({ period, snapshot, userId: req.user?.id });
  return res.status(200).json(report);
});
