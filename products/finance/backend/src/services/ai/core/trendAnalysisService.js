const STABLE_THRESHOLD_PERCENT = 2;

const direction = (current, previous, hasCurrentData, hasPreviousData) => {
  if (!hasCurrentData || !hasPreviousData) return 'insufficient_data';
  const difference = Number(current) - Number(previous);
  const baseline = Math.abs(Number(previous));
  if (baseline === 0) {
    if (Number(current) === 0) return 'stable';
    return difference > 0 ? 'improving' : 'declining';
  }
  const change = (difference / baseline) * 100;
  if (Math.abs(change) <= STABLE_THRESHOLD_PERCENT) return 'stable';
  return change > 0 ? 'improving' : 'declining';
};

const inverseDirection = (current, previous, hasCurrentData, hasPreviousData) => {
  const result = direction(current, previous, hasCurrentData, hasPreviousData);
  if (result === 'improving') return 'declining';
  if (result === 'declining') return 'improving';
  return result;
};

export const analyzeTrends = (metrics) => {
  const current = metrics.monthlyPeriods?.current;
  const previous = metrics.monthlyPeriods?.previous;
  const currentHasInvoices = (current?.invoiceRecordCount || 0) > 0;
  const previousHasInvoices = (previous?.invoiceRecordCount || 0) > 0;
  const currentHasExpenses = (current?.expenseRecordCount || 0) > 0;
  const previousHasExpenses = (previous?.expenseRecordCount || 0) > 0;
  const currentHasFinance = currentHasInvoices || currentHasExpenses;
  const previousHasFinance = previousHasInvoices || previousHasExpenses;

  return {
    revenueGrowth: direction(current?.collectedRevenue, previous?.collectedRevenue, currentHasInvoices, previousHasInvoices),
    expenseGrowth: inverseDirection(current?.totalExpenses, previous?.totalExpenses, currentHasExpenses, previousHasExpenses),
    profitDirection: direction(current?.netProfit, previous?.netProfit, currentHasFinance, previousHasFinance),
    collectionMovement: direction(current?.collectionRate, previous?.collectionRate, currentHasInvoices, previousHasInvoices),
    overdueMovement: 'insufficient_data',
    stableThresholdPercent: STABLE_THRESHOLD_PERCENT,
    dataLimitations: [
      'Collection movement compares current invoice cohorts by issue month; it is not payment-status history.',
      'Overdue movement is unavailable because invoice payment-status history is not stored.',
    ],
  };
};

