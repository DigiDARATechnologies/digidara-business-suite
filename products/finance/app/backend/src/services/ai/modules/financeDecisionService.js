import { loadFinanceSnapshot } from '../../finance/financeDataService.js';
import { getInvoiceIntelligence } from './invoiceIntelligenceService.js';
import { getExpenseIntelligence } from './expenseIntelligenceService.js';
import { getCashPosition } from './cashPositionService.js';

const decision = (priority, title, reason, verifiedEvidence, recommendedAction, affectedRecords, confidence) => ({
  priority, title, reason, verifiedEvidence, recommendedAction, affectedRecords, confidence, source: 'live_database',
});

export const getFinanceDecision = async (snapshot, options = {}) => {
  const loaded = snapshot || await loadFinanceSnapshot();
  const [invoices, expenses, position] = await Promise.all([
    getInvoiceIntelligence(loaded, options),
    getExpenseIntelligence(loaded, options),
    getCashPosition(loaded, options),
  ]);
  const overdue = invoices.priorityInvoices.filter((item) => item.daysOverdue > 0 || item.status === 'overdue');
  if (overdue.length) return decision('high', 'Follow up overdue invoices', 'Outstanding invoices have passed their recorded due dates.', { overdueInvoiceCount: overdue.length, overdueValue: overdue.reduce((sum, item) => sum + item.amount, 0) }, 'Review overdue invoices and confirm expected payment dates.', overdue.map(({ id, invoiceNumber }) => ({ id, invoiceNumber })), 'HIGH');
  const highValue = invoices.priorityInvoices.filter((item) => item.highValue);
  if (highValue.length) return decision('high', 'Follow up high-value outstanding invoices', 'A material share of outstanding value is concentrated in these invoices.', { totalOutstanding: invoices.summary.totalOutstanding, largestOutstandingShare: invoices.summary.largestOutstandingShare }, 'Review the highlighted invoices and assign collection follow-up.', highValue.map(({ id, invoiceNumber }) => ({ id, invoiceNumber })), invoices.confidence.level);
  const growth = expenses.alerts.find((item) => item.id === 'expense-growth');
  if (growth) return decision(growth.severity.toLowerCase(), 'Review rising expenses', growth.whyItMatters, growth.verifiedEvidence, growth.suggestedAction, [], growth.confidence);
  if (invoices.summary.collectionEfficiency < 70 && invoices.summary.totalOutstanding > 0) return decision('medium', 'Improve collection rate', 'A material portion of non-cancelled billed value remains uncollected.', { collectionEfficiency: invoices.summary.collectionEfficiency, totalOutstanding: invoices.summary.totalOutstanding }, 'Prioritize outstanding invoices by due date and amount.', invoices.priorityInvoices.slice(0, 5).map(({ id, invoiceNumber }) => ({ id, invoiceNumber })), invoices.confidence.level);
  if (expenses.summary.highestCategory?.share >= 40) return decision('medium', 'Review financial concentration', 'Recorded expenses are concentrated in one category.', expenses.summary.highestCategory, 'Confirm the category remains necessary and correctly classified.', [], expenses.confidence.level);
  if (position.currentCalculatedNetPosition > 0) return decision('low', 'Protect positive profitability', 'Collected revenue currently exceeds recorded expenses.', { currentCalculatedNetPosition: position.currentCalculatedNetPosition }, 'Continue monitoring collections and expense discipline.', [], position.confidence.level);
  return decision('low', 'No urgent action detected', 'No higher-priority deterministic threshold was triggered by current verified records.', {}, 'Continue recording and reviewing finance activity.', [], position.confidence.level);
};
