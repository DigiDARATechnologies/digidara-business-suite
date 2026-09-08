import { randomUUID } from 'node:crypto';
import { loadFinanceSnapshot } from '../../finance/financeDataService.js';
import { getCoreFinanceMetrics, getMonthlyTrendData } from '../core/aiMetricsService.js';
import { calculateBusinessHealth } from '../core/businessHealthService.js';
import { analyzeTrends } from '../core/trendAnalysisService.js';
import { generateRecommendations } from '../core/recommendationService.js';
import { buildAiFinanceResponse } from '../core/aiResponseService.js';

const MONTH_PATTERN = /^\d{4}-(0[1-9]|1[0-2])$/;
const MIN_REPORT_YEAR = 2000;
const dateKey = (date) => `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, '0')}-${String(date.getUTCDate()).padStart(2, '0')}`;
const currentMonthKey = (now) => `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
const recordDate = (record, primary) => String(record?.[primary] || record?.createdAt || '').slice(0, 10);
const inRange = (value, startDate, endDate) => value && value >= startDate && value <= endDate;

const validationError = (message) => {
  const error = new Error(message);
  error.statusCode = 400;
  return error;
};

export const resolveReportPeriod = (payload, now = new Date()) => {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload) || !Object.keys(payload).length) throw validationError('A report period is required.');
  const periodType = String(payload.periodType || '').trim().toLowerCase();
  if (!['monthly', 'yearly'].includes(periodType)) throw validationError('periodType must be monthly or yearly.');

  if (periodType === 'monthly') {
    const month = String(payload.month || '').trim();
    if (!MONTH_PATTERN.test(month)) throw validationError('month must use YYYY-MM format.');
    if (month > currentMonthKey(now)) throw validationError('Future reporting periods are not supported.');
    const [yearValue, monthValue] = month.split('-').map(Number);
    if (yearValue < MIN_REPORT_YEAR) throw validationError(`year must be ${MIN_REPORT_YEAR} or later.`);
    const start = new Date(Date.UTC(yearValue, monthValue - 1, 1));
    const end = new Date(Date.UTC(yearValue, monthValue, 0));
    return {
      type: 'monthly',
      label: start.toLocaleDateString('en-IN', { month: 'long', year: 'numeric', timeZone: 'UTC' }),
      startDate: dateKey(start),
      endDate: dateKey(end),
    };
  }

  const year = Number(payload.year);
  if (!Number.isInteger(year)) throw validationError('year must be a whole number.');
  if (year < MIN_REPORT_YEAR || year > now.getFullYear()) throw validationError(`year must be between ${MIN_REPORT_YEAR} and ${now.getFullYear()}.`);
  return { type: 'yearly', label: String(year), startDate: `${year}-01-01`, endDate: `${year}-12-31` };
};

const filterSnapshot = (snapshot, startDate, endDate) => ({
  ...snapshot,
  invoices: (snapshot.invoices || []).filter((invoice) => inRange(recordDate(invoice, 'issueDate'), startDate, endDate)),
  expenses: (snapshot.expenses || []).filter((expense) => inRange(recordDate(expense, 'expenseDate'), startDate, endDate)),
  payments: (snapshot.payments || []).filter((payment) => inRange(recordDate(payment, 'paymentDate'), startDate, endDate)),
  loadedAt: new Date(`${endDate}T12:00:00.000Z`),
});

const previousMonthStart = (endDate) => {
  const end = new Date(`${endDate}T12:00:00.000Z`);
  return dateKey(new Date(Date.UTC(end.getUTCFullYear(), end.getUTCMonth() - 1, 1)));
};

const directionText = (direction, improving, declining, stable) => {
  if (direction === 'improving') return improving;
  if (direction === 'declining') return declining;
  if (direction === 'stable') return stable;
  return 'Comparable historical data is not sufficient for a verified direction.';
};

const buildRisks = (metrics) => {
  const risks = [];
  if (metrics.outstandingAmount > 0) risks.push({ id: 'collection-exposure', severity: metrics.overdueInvoiceCount > 0 ? 'high' : 'medium', title: 'Outstanding invoice value requires follow-up', amount: metrics.outstandingAmount, affectedInvoiceCount: metrics.unpaidInvoiceCount + metrics.pendingInvoiceCount + metrics.overdueInvoiceCount });
  if (metrics.netProfit < 0) risks.push({ id: 'profitability-pressure', severity: 'high', title: 'Recorded expenses exceed collected revenue', amount: Math.abs(metrics.netProfit) });
  if (metrics.expenseToRevenueRatio > 80 && metrics.netProfit >= 0) risks.push({ id: 'expense-pressure', severity: 'medium', title: 'Expenses consume a high share of collections', expenseToRevenueRatio: metrics.expenseToRevenueRatio });
  return risks;
};

const buildOpportunities = (metrics) => {
  const opportunities = [];
  if (metrics.netProfit > 0) opportunities.push({ id: 'protect-positive-profit', title: 'Protect positive profitability', explanation: 'Current collected revenue remains above recorded expenses.', suggestedAction: 'Maintain expense discipline while resolving any outstanding invoices.' });
  if (metrics.collectionRate >= 70 && metrics.totalBilledAmount > 0) opportunities.push({ id: 'maintain-collections', title: 'Maintain collection discipline', explanation: 'The verified collection rate is currently at or above the operating threshold.', suggestedAction: 'Continue invoice follow-up and keep payment statuses current.' });
  if (!opportunities.length) opportunities.push({ id: 'strengthen-records', title: 'Strengthen finance visibility', explanation: 'Current records identify areas that need operational follow-up.', suggestedAction: 'Keep invoices and expenses current and review the recommended actions.' });
  return opportunities;
};

const unique = (items) => [...new Set(items.filter(Boolean))];

export const generateAiFinancialReport = async ({ period, snapshot, userId, summarizeWithGroq } = {}) => {
  const loaded = snapshot || await loadFinanceSnapshot();
  const periodSnapshot = filterSnapshot(loaded, period.startDate, period.endDate);
  const trendSnapshot = filterSnapshot(loaded, previousMonthStart(period.endDate), period.endDate);
  const [baseMetrics, monthly] = await Promise.all([
    getCoreFinanceMetrics(periodSnapshot, { asOfDate: period.endDate }),
    getMonthlyTrendData(trendSnapshot, { asOfDate: period.endDate }),
  ]);
  const metrics = {
    ...baseMetrics,
    currentMonthRevenue: monthly.currentMonthRevenue,
    previousMonthRevenue: monthly.previousMonthRevenue,
    revenueGrowthRate: monthly.revenueGrowthRate,
    currentMonthExpenses: monthly.currentMonthExpenses,
    previousMonthExpenses: monthly.previousMonthExpenses,
    expenseGrowthRate: monthly.expenseGrowthRate,
    hasPreviousRevenuePeriod: monthly.hasPreviousRevenuePeriod,
    hasPreviousExpensePeriod: monthly.hasPreviousExpensePeriod,
    monthlyPeriods: { current: monthly.current, previous: monthly.previous },
  };
  const trends = analyzeTrends(metrics);
  const businessHealth = calculateBusinessHealth(metrics);
  const recommendations = generateRecommendations(metrics, trends);
  const aiResponse = await buildAiFinanceResponse({ metrics, trends, businessHealth, recommendations, userId, summarizeWithGroq });
  const risks = buildRisks(metrics);
  const opportunities = buildOpportunities(metrics);
  const limitations = unique([
    ...metrics.dataLimitations,
    ...trends.dataLimitations,
    period.type === 'yearly' ? 'Trend direction in a yearly report compares the final two recorded months; it is not a year-over-year forecast.' : null,
    !metrics.hasPreviousRevenuePeriod || !metrics.hasPreviousExpensePeriod ? 'A complete prior comparable month is unavailable for one or more trend measures.' : null,
  ]);

  return {
    reportId: randomUUID(),
    period,
    executiveSummary: aiResponse.summary,
    sections: {
      financialPosition: { totalBilledAmount: metrics.totalBilledAmount, collectedRevenue: metrics.collectedRevenue, outstandingAmount: metrics.outstandingAmount, currency: metrics.currency, summary: 'Verified billed, collected, and outstanding values for the selected period.' },
      revenueAnalysis: { collectedRevenue: metrics.collectedRevenue, paidInvoiceCount: metrics.paidInvoiceCount, direction: trends.revenueGrowth, summary: directionText(trends.revenueGrowth, 'Recent collected revenue direction improved.', 'Recent collected revenue direction declined.', 'Recent collected revenue remained stable.') },
      expenseAnalysis: { totalExpenses: metrics.totalExpenses, expenseToRevenueRatio: metrics.expenseToRevenueRatio, direction: trends.expenseGrowth, summary: directionText(trends.expenseGrowth, 'Recent expense control improved.', 'Recent expense pressure increased.', 'Recent expenses remained stable.') },
      profitability: { netProfit: metrics.netProfit, profitMargin: metrics.profitMargin, direction: trends.profitDirection, summary: metrics.netProfit >= 0 ? 'Collected revenue covers recorded expenses for the selected period.' : 'Recorded expenses exceed collected revenue for the selected period.' },
      collectionAnalysis: { collectionRate: metrics.collectionRate, outstandingAmount: metrics.outstandingAmount, paidInvoiceCount: metrics.paidInvoiceCount, unpaidInvoiceCount: metrics.unpaidInvoiceCount, pendingInvoiceCount: metrics.pendingInvoiceCount, overdueInvoiceCount: metrics.overdueInvoiceCount, summary: metrics.outstandingAmount > 0 ? 'Outstanding invoices require collection follow-up.' : 'No outstanding billed value is recorded for the selected period.' },
      businessHealth: { score: businessHealth.score, status: businessHealth.status, components: businessHealth.components, summary: businessHealth.explanation },
      risks,
      opportunities,
      recommendations: recommendations.map(({ id, priority, category, title, explanation, suggestedAction }) => ({ id, priority, category, title, explanation, suggestedAction })),
    },
    dataLimitations: limitations,
    metadata: { currency: metrics.currency, accountingBasis: 'Completed payments by payment date plus documented legacy-paid fallback, less recorded expenses', generatedUsing: 'Verified ERP records', numericSource: 'deterministic_services' },
    source: 'live_database',
    fallbackUsed: aiResponse.fallbackUsed,
    generatedAt: new Date().toISOString(),
  };
};
