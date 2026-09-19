import asyncHandler from '../../middleware/asyncHandler.js';
import { loadFinanceSnapshot } from '../../services/finance/financeDataService.js';
import { getInvoiceIntelligence } from '../../services/ai/modules/invoiceIntelligenceService.js';
import { getExpenseIntelligence } from '../../services/ai/modules/expenseIntelligenceService.js';
import { getClientIntelligence } from '../../services/ai/modules/clientIntelligenceService.js';
import { getCashPosition } from '../../services/ai/modules/cashPositionService.js';
import { getFinanceDecision } from '../../services/ai/modules/financeDecisionService.js';

export const getInvoiceInsights = asyncHandler(async (req, res) => {
  const snapshot = await loadFinanceSnapshot(req.tenant.id);
  return res.status(200).json(await getInvoiceIntelligence(snapshot));
});
export const getExpenseInsights = asyncHandler(async (req, res) => {
  const snapshot = await loadFinanceSnapshot(req.tenant.id);
  return res.status(200).json(await getExpenseIntelligence(snapshot));
});
export const getClientInsights = asyncHandler(async (req, res) => {
  const snapshot = await loadFinanceSnapshot(req.tenant.id);
  return res.status(200).json(await getClientIntelligence(snapshot));
});
export const getCashPositionInsights = asyncHandler(async (req, res) => {
  const snapshot = await loadFinanceSnapshot(req.tenant.id);
  return res.status(200).json(await getCashPosition(snapshot));
});
export const getDecisionInsights = asyncHandler(async (req, res) => {
  const snapshot = await loadFinanceSnapshot(req.tenant.id);
  return res.status(200).json(await getFinanceDecision(snapshot));
});
