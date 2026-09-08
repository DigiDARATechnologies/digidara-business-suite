import { loadFinanceSnapshot } from '../../finance/financeDataService.js';
import { getCoreFinanceMetrics } from '../core/aiMetricsService.js';
import { paymentDataConfidence } from '../core/confidenceService.js';

export const getCashPosition = async (snapshot, options = {}) => {
  const loaded = snapshot || await loadFinanceSnapshot();
  const metrics = await getCoreFinanceMetrics(loaded, options);
  const netPosition = metrics.collectedRevenue - metrics.totalExpenses;
  let explanation = 'Current collections equal recorded expenses.';
  if (netPosition > 0 && metrics.outstandingAmount > 0) explanation = 'Current collections cover recorded expenses, but a meaningful amount remains tied up in outstanding invoices.';
  else if (netPosition > 0) explanation = 'Current collections cover recorded expenses based on available records.';
  else if (netPosition < 0) explanation = 'Recorded expenses exceed collected revenue in the current recorded position.';

  return {
    collectedRevenue: metrics.collectedRevenue,
    recordedExpenses: metrics.totalExpenses,
    currentCalculatedNetPosition: netPosition,
    outstandingInvoiceValue: metrics.outstandingAmount,
    explanation,
    terminology: 'Calculated finance position',
    confidence: paymentDataConfidence(loaded),
    dataLimitations: ['This is not a bank or cash balance; bank-account data is not available.', 'Payment received dates are unavailable.'],
    source: 'live_database',
    generatedAt: new Date().toISOString(),
  };
};
