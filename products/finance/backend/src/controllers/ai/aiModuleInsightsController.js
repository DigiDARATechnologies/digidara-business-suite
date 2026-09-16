import asyncHandler from '../../middleware/asyncHandler.js';
import { getInvoiceIntelligence } from '../../services/ai/modules/invoiceIntelligenceService.js';
import { getExpenseIntelligence } from '../../services/ai/modules/expenseIntelligenceService.js';
import { getClientIntelligence } from '../../services/ai/modules/clientIntelligenceService.js';
import { getCashPosition } from '../../services/ai/modules/cashPositionService.js';
import { getFinanceDecision } from '../../services/ai/modules/financeDecisionService.js';

export const getInvoiceInsights = asyncHandler(async (req, res) => res.status(200).json(await getInvoiceIntelligence()));
export const getExpenseInsights = asyncHandler(async (req, res) => res.status(200).json(await getExpenseIntelligence()));
export const getClientInsights = asyncHandler(async (req, res) => res.status(200).json(await getClientIntelligence()));
export const getCashPositionInsights = asyncHandler(async (req, res) => res.status(200).json(await getCashPosition()));
export const getDecisionInsights = asyncHandler(async (req, res) => res.status(200).json(await getFinanceDecision()));
