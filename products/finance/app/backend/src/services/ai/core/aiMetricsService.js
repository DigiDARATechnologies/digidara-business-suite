import {
  getInvoiceSummary,
  getMonthlyExpenses,
  getMonthlyRevenue,
  getTotalCollectedRevenue,
  getTotalExpenses,
  getSnapshotInvoicePosition,
  loadFinanceSnapshot,
  toDateKey,
  toNumber,
} from '../../finance/financeDataService.js';

export const AI_FINANCE_DATA_LIMITATIONS = Object.freeze([
  'Student due schedules are not stored, so student outstanding balances cannot be classified as overdue.',
  'Legacy Paid invoices without Payment rows use invoice issueDate, falling back to createdAt, for historical collection periods.',
  'Payment reliability predictions are unavailable until sufficient transaction history exists.',
  'Invoice payment-status history is not stored, so historical overdue movement cannot be reconstructed.',
]);

const OUTSTANDING_STATUSES = new Set(['unpaid', 'partial', 'pending', 'overdue']);

const round = (value, digits = 2) => {
  const factor = 10 ** digits;
  return Math.round((toNumber(value) + Number.EPSILON) * factor) / factor;
};

const percentage = (numerator, denominator) => (
  toNumber(denominator) > 0 ? round((toNumber(numerator) / toNumber(denominator)) * 100) : 0
);

const growthRate = (current, previous) => (
  toNumber(previous) !== 0 ? round(((toNumber(current) - toNumber(previous)) / Math.abs(toNumber(previous))) * 100) : null
);

const monthKey = (value) => toDateKey(value).slice(0, 7);
const invoiceRecordDate = (invoice) => invoice.issueDate || invoice.createdAt;
const expenseRecordDate = (expense) => expense.expenseDate || expense.createdAt;

const shiftMonth = (dateValue, offset) => {
  const date = new Date(dateValue);
  const shifted = new Date(date.getFullYear(), date.getMonth() + offset, 1);
  return `${shifted.getFullYear()}-${String(shifted.getMonth() + 1).padStart(2, '0')}`;
};

const resolveSnapshot = async (snapshot) => snapshot || loadFinanceSnapshot();

const getMonthInvoiceCohort = (snapshot, month) => {
  const records = snapshot.invoices.filter((invoice) => monthKey(invoiceRecordDate(invoice)) === month);
  const position = (invoice) => getSnapshotInvoicePosition(snapshot, invoice);
  const nonCancelled = records.filter((invoice) => position(invoice).status !== 'cancelled');
  const outstanding = records.filter((invoice) => OUTSTANDING_STATUSES.has(position(invoice).status));
  const paid = records.filter((invoice) => position(invoice).status === 'paid');
  const overdue = records.filter((invoice) => position(invoice).status === 'overdue');
  const totalBilledAmount = nonCancelled.reduce((sum, invoice) => sum + toNumber(invoice.amount), 0);
  const collectedRevenue = records.reduce((sum, invoice) => sum + position(invoice).paidAmount, 0);

  return {
    invoiceRecordCount: records.length,
    nonCancelledInvoiceCount: nonCancelled.length,
    paidInvoiceCount: paid.length,
    overdueInvoiceCount: overdue.length,
    totalBilledAmount: round(totalBilledAmount),
    collectedRevenue: round(collectedRevenue),
    outstandingAmount: round(outstanding.reduce((sum, invoice) => sum + position(invoice).balanceDue, 0)),
    collectionRate: percentage(collectedRevenue, totalBilledAmount),
    overdueRatio: percentage(overdue.length, nonCancelled.length),
  };
};

export const getMonthlyTrendData = async (snapshot, { asOfDate = new Date() } = {}) => {
  const loaded = await resolveSnapshot(snapshot);
  const currentMonth = shiftMonth(asOfDate, 0);
  const previousMonth = shiftMonth(asOfDate, -1);
  const [currentRevenue, previousRevenue, currentExpenses, previousExpenses] = await Promise.all([
    getMonthlyRevenue(loaded, currentMonth),
    getMonthlyRevenue(loaded, previousMonth),
    getMonthlyExpenses(loaded, currentMonth),
    getMonthlyExpenses(loaded, previousMonth),
  ]);
  const currentInvoices = getMonthInvoiceCohort(loaded, currentMonth);
  const previousInvoices = getMonthInvoiceCohort(loaded, previousMonth);
  const currentExpenseRecordCount = loaded.expenses.filter((expense) => monthKey(expenseRecordDate(expense)) === currentMonth).length;
  const previousExpenseRecordCount = loaded.expenses.filter((expense) => monthKey(expenseRecordDate(expense)) === previousMonth).length;

  const current = {
    month: currentMonth,
    ...currentInvoices,
    collectedRevenue: round(currentRevenue.collectedRevenue),
    totalExpenses: round(currentExpenses.totalExpenses),
    expenseRecordCount: currentExpenseRecordCount,
    netProfit: round(currentRevenue.collectedRevenue - currentExpenses.totalExpenses),
  };
  const previous = {
    month: previousMonth,
    ...previousInvoices,
    collectedRevenue: round(previousRevenue.collectedRevenue),
    totalExpenses: round(previousExpenses.totalExpenses),
    expenseRecordCount: previousExpenseRecordCount,
    netProfit: round(previousRevenue.collectedRevenue - previousExpenses.totalExpenses),
  };

  return {
    current,
    previous,
    currentMonthRevenue: current.collectedRevenue,
    previousMonthRevenue: previous.collectedRevenue,
    revenueGrowthRate: growthRate(current.collectedRevenue, previous.collectedRevenue),
    currentMonthExpenses: current.totalExpenses,
    previousMonthExpenses: previous.totalExpenses,
    expenseGrowthRate: growthRate(current.totalExpenses, previous.totalExpenses),
    hasPreviousRevenuePeriod: previous.invoiceRecordCount > 0,
    hasPreviousExpensePeriod: previous.expenseRecordCount > 0,
    dataLimitations: AI_FINANCE_DATA_LIMITATIONS,
  };
};

export const getInvoiceRiskMetrics = async (snapshot) => {
  const loaded = await resolveSnapshot(snapshot);
  const summary = await getInvoiceSummary(loaded);
  const nonCancelledInvoiceCount = summary.invoiceCount - summary.cancelledInvoiceCount;

  return {
    outstandingAmount: round(summary.outstandingAmount),
    unpaidInvoiceCount: summary.unpaidInvoiceCount,
    pendingInvoiceCount: summary.pendingInvoiceCount,
    overdueInvoiceCount: summary.overdueInvoiceCount,
    overdueRatio: percentage(summary.overdueInvoiceCount, nonCancelledInvoiceCount),
    nonCancelledInvoiceCount,
    dataLimitations: AI_FINANCE_DATA_LIMITATIONS,
  };
};

export const getCollectionMetrics = async (snapshot) => {
  const loaded = await resolveSnapshot(snapshot);
  const [revenue, summary] = await Promise.all([
    getTotalCollectedRevenue(loaded),
    getInvoiceSummary(loaded),
  ]);

  return {
    collectedRevenue: round(revenue.collectedRevenue),
    totalBilledAmount: round(summary.totalBilledAmount),
    outstandingAmount: round(summary.outstandingAmount),
    collectionRate: percentage(revenue.collectedRevenue, summary.totalBilledAmount),
    paidInvoiceCount: summary.paidInvoiceCount,
    unpaidInvoiceCount: summary.unpaidInvoiceCount,
    pendingInvoiceCount: summary.pendingInvoiceCount,
    overdueInvoiceCount: summary.overdueInvoiceCount,
    dataLimitations: AI_FINANCE_DATA_LIMITATIONS,
  };
};

export const getProfitabilityMetrics = async (snapshot) => {
  const loaded = await resolveSnapshot(snapshot);
  const [revenue, expenses] = await Promise.all([
    getTotalCollectedRevenue(loaded),
    getTotalExpenses(loaded),
  ]);
  const netProfit = round(revenue.collectedRevenue - expenses.totalExpenses);

  return {
    collectedRevenue: round(revenue.collectedRevenue),
    totalExpenses: round(expenses.totalExpenses),
    netProfit,
    profitMargin: percentage(netProfit, revenue.collectedRevenue),
    expenseToRevenueRatio: percentage(expenses.totalExpenses, revenue.collectedRevenue),
    dataLimitations: AI_FINANCE_DATA_LIMITATIONS,
  };
};

export const getCoreFinanceMetrics = async (snapshot, options = {}) => {
  const loaded = await resolveSnapshot(snapshot);
  const [collection, risk, profitability, monthly] = await Promise.all([
    getCollectionMetrics(loaded),
    getInvoiceRiskMetrics(loaded),
    getProfitabilityMetrics(loaded),
    getMonthlyTrendData(loaded, options),
  ]);

  return {
    collectedRevenue: collection.collectedRevenue,
    totalBilledAmount: collection.totalBilledAmount,
    totalExpenses: profitability.totalExpenses,
    netProfit: profitability.netProfit,
    profitMargin: profitability.profitMargin,
    collectionRate: collection.collectionRate,
    outstandingAmount: collection.outstandingAmount,
    paidInvoiceCount: collection.paidInvoiceCount,
    unpaidInvoiceCount: collection.unpaidInvoiceCount,
    pendingInvoiceCount: collection.pendingInvoiceCount,
    overdueInvoiceCount: collection.overdueInvoiceCount,
    overdueRatio: risk.overdueRatio,
    expenseToRevenueRatio: profitability.expenseToRevenueRatio,
    currentMonthRevenue: monthly.currentMonthRevenue,
    previousMonthRevenue: monthly.previousMonthRevenue,
    revenueGrowthRate: monthly.revenueGrowthRate,
    currentMonthExpenses: monthly.currentMonthExpenses,
    previousMonthExpenses: monthly.previousMonthExpenses,
    expenseGrowthRate: monthly.expenseGrowthRate,
    hasPreviousRevenuePeriod: monthly.hasPreviousRevenuePeriod,
    hasPreviousExpensePeriod: monthly.hasPreviousExpensePeriod,
    monthlyPeriods: { current: monthly.current, previous: monthly.previous },
    currency: 'INR',
    asOfDate: toDateKey(options.asOfDate || loaded.loadedAt || new Date()),
    dataLimitations: AI_FINANCE_DATA_LIMITATIONS,
  };
};
