import { getTotalCollectedRevenue, loadFinanceSnapshot, toDateKey, toNumber } from '../../finance/financeDataService.js';
import { dataConfidence } from '../core/confidenceService.js';

const round = (value) => Math.round((Number(value) + Number.EPSILON) * 100) / 100;
const monthKey = (value) => toDateKey(value).slice(0, 7);
const shiftMonth = (value, offset) => {
  const date = new Date(value);
  const shifted = new Date(date.getFullYear(), date.getMonth() + offset, 1);
  return `${shifted.getFullYear()}-${String(shifted.getMonth() + 1).padStart(2, '0')}`;
};

export const getExpenseIntelligence = async (snapshot, { asOfDate = new Date() } = {}) => {
  const loaded = snapshot || await loadFinanceSnapshot();
  const expenses = loaded.expenses || [];
  const totalExpenses = round(expenses.reduce((sum, item) => sum + toNumber(item.amount), 0));
  const categories = Object.values(expenses.reduce((map, item) => {
    const category = String(item.category || 'Uncategorized').trim() || 'Uncategorized';
    map[category] ||= { category, amount: 0, count: 0 };
    map[category].amount += toNumber(item.amount);
    map[category].count += 1;
    return map;
  }, {})).map((item) => ({ ...item, amount: round(item.amount), share: totalExpenses ? round((item.amount / totalExpenses) * 100) : 0 })).sort((a, b) => b.amount - a.amount);
  const currentMonth = monthKey(asOfDate);
  const previousMonth = shiftMonth(asOfDate, -1);
  const inMonth = (item, month) => monthKey(item.expenseDate || item.createdAt) === month;
  const currentRecords = expenses.filter((item) => inMonth(item, currentMonth));
  const previousRecords = expenses.filter((item) => inMonth(item, previousMonth));
  const currentPeriodExpenses = round(currentRecords.reduce((sum, item) => sum + toNumber(item.amount), 0));
  const previousPeriodExpenses = round(previousRecords.reduce((sum, item) => sum + toNumber(item.amount), 0));
  const hasComparableHistory = currentRecords.length > 0 && previousRecords.length > 0;
  const expenseGrowth = hasComparableHistory && previousPeriodExpenses > 0 ? round(((currentPeriodExpenses - previousPeriodExpenses) / previousPeriodExpenses) * 100) : null;
  const collectedRevenue = round((await getTotalCollectedRevenue(loaded)).collectedRevenue);
  const expenseToRevenueRatio = collectedRevenue > 0 ? round((totalExpenses / collectedRevenue) * 100) : totalExpenses > 0 ? null : 0;
  const amounts = expenses.map((item) => toNumber(item.amount)).sort((a, b) => a - b);
  const median = amounts.length ? amounts[Math.floor(amounts.length / 2)] : 0;
  const largest = [...expenses].sort((a, b) => toNumber(b.amount) - toNumber(a.amount))[0];
  const alerts = [];
  const addAlert = (id, severity, whatHappened, whyItMatters, evidence, suggestedAction, confidence) => alerts.push({ id, severity, whatHappened, whyItMatters, verifiedEvidence: evidence, suggestedAction, confidence });
  if (categories[0]?.share >= 40 && expenses.length > 1) addAlert('expense-concentration', 'MEDIUM', 'Expense concentration detected', 'A single category accounts for a material share of recorded costs.', { category: categories[0].category, amount: categories[0].amount, share: categories[0].share }, 'Review the largest category and confirm each cost remains necessary.', 'HIGH');
  if (expenseGrowth !== null && expenseGrowth > 10) addAlert('expense-growth', expenseGrowth > 25 ? 'HIGH' : 'MEDIUM', 'Expense growth detected', 'Current-period recorded costs exceed the comparable prior period.', { currentPeriodExpenses, previousPeriodExpenses, expenseGrowth }, 'Review new or increased costs in the current period.', 'HIGH');
  if (largest && expenses.length > 1 && toNumber(largest.amount) >= median * 2) addAlert('large-expense', 'MEDIUM', 'Large expense recorded', 'The largest entry is at least twice the median recorded expense.', { expenseId: largest.id, category: largest.category, amount: toNumber(largest.amount), medianExpense: median }, 'Verify the expense, supporting documents, and category.', 'HIGH');
  if (expenseToRevenueRatio !== null && expenseToRevenueRatio > 80) addAlert('expense-revenue-pressure', expenseToRevenueRatio > 100 ? 'HIGH' : 'MEDIUM', 'Expense-to-revenue ratio requires attention', 'Recorded expenses consume a high share of collected revenue.', { totalExpenses, collectedRevenue, expenseToRevenueRatio }, 'Review the largest expense categories before discretionary spending.', 'HIGH');
  if (!hasComparableHistory) addAlert('insufficient-history', 'INFO', 'Insufficient historical data', 'Expense direction cannot be classified without two populated comparable periods.', { currentPeriodRecordCount: currentRecords.length, previousPeriodRecordCount: previousRecords.length }, 'Continue recording dated expenses to enable period comparisons.', 'LIMITED');

  return {
    summary: { totalExpenses, expenseCount: expenses.length, currentPeriod: currentMonth, currentPeriodExpenses, previousPeriod: previousMonth, previousPeriodExpenses, expenseGrowth, collectedRevenue, expenseToRevenueRatio, highestCategory: categories[0] || null },
    categories,
    largestExpenses: [...expenses].sort((a, b) => toNumber(b.amount) - toNumber(a.amount)).slice(0, 5).map((item) => ({ id: item.id, category: item.category, amount: round(toNumber(item.amount)), expenseDate: item.expenseDate || null, description: item.description || null })),
    alerts,
    confidence: dataConfidence({ hasCurrentData: expenses.length > 0, hasComparableHistory }),
    dataLimitations: hasComparableHistory ? [] : ['Two populated comparable expense periods are unavailable; unusual increases cannot be determined reliably.'],
    source: 'live_database',
    generatedAt: new Date().toISOString(),
  };
};
