import asyncHandler from '../../middleware/asyncHandler.js';
import { formatINR, loadFinanceSnapshot } from '../../services/finance/financeDataService.js';
import { getAiFinanceAnalysis } from '../../services/ai/core/aiResponseService.js';

const TREND_LABELS = {
  revenueGrowth: 'Revenue direction',
  expenseGrowth: 'Expense control',
  profitDirection: 'Profit direction',
  collectionMovement: 'Collection movement',
  overdueMovement: 'Overdue movement',
};

const TREND_EXPLANATIONS = {
  improving: 'The current valid period is moving in a favorable direction.',
  stable: 'Movement is within the verified stability threshold.',
  declining: 'The current valid period is moving in an unfavorable direction.',
  insufficient_data: 'Two valid comparable periods are not available.',
};

const invoiceFollowUpCount = (metrics) => (
  metrics.unpaidInvoiceCount + metrics.pendingInvoiceCount + metrics.overdueInvoiceCount
);

const hasMeaningfulFinanceData = (metrics) => (
  metrics.totalBilledAmount > 0
  || metrics.totalExpenses > 0
  || invoiceFollowUpCount(metrics) > 0
  || metrics.paidInvoiceCount > 0
);

const buildTrends = (trends) => Object.entries(TREND_LABELS).map(([id, label]) => ({
  id,
  label,
  direction: trends[id] || 'insufficient_data',
  explanation: TREND_EXPLANATIONS[trends[id]] || TREND_EXPLANATIONS.insufficient_data,
}));

const buildPlainLanguageHealth = (metrics, hasData) => {
  if (!hasData) return 'Add invoices and expenses to unlock a meaningful business health assessment.';
  if (metrics.netProfit > 0 && metrics.collectionRate < 70) return 'Your business is profitable, but invoice collection needs improvement.';
  if (metrics.netProfit < 0) return 'Recorded expenses are higher than collected revenue and need attention.';
  if (metrics.overdueInvoiceCount > 0) return 'Your finances are profitable, but overdue invoices need follow-up.';
  if (metrics.netProfit > 0 && metrics.collectionRate >= 70) return 'Your business is profitable and collections are performing steadily.';
  return 'Current records show stable costs, with room to improve collections and profitability.';
};

const buildMainStrength = (metrics, hasData) => {
  if (!hasData) return { title: 'Finance records can be strengthened', value: 'Start with an invoice or expense' };
  if (metrics.netProfit > 0) return { title: 'Profitability is positive', value: `${formatINR(metrics.netProfit)} net profit` };
  if (metrics.collectionRate >= 70) return { title: 'Collections are performing', value: `${metrics.collectionRate}% of billed value collected` };
  if (metrics.overdueInvoiceCount === 0) return { title: 'No invoices are marked overdue', value: 'No overdue status is currently recorded' };
  return { title: 'Current totals are verified', value: 'Invoice and expense records are available' };
};

const buildMainConcern = (metrics, hasData) => {
  if (!hasData) return { title: 'Not enough finance activity', value: 'A health interpretation is not yet meaningful' };
  if (metrics.netProfit < 0) return { title: 'Expenses exceed collections', value: `${formatINR(Math.abs(metrics.netProfit))} current loss` };
  if (metrics.overdueInvoiceCount > 0) return { title: 'Overdue invoices need action', value: `${metrics.overdueInvoiceCount} marked overdue` };
  if (metrics.outstandingAmount > 0) return { title: 'Collections remain incomplete', value: `${formatINR(metrics.outstandingAmount)} outstanding` };
  return { title: 'No immediate financial concern', value: 'Continue monitoring current records' };
};

const buildBrief = (metrics, hasData) => {
  if (!hasData) {
    return {
      headline: 'Add invoices and expenses to unlock AI financial insights.',
      whatChanged: [],
      whyItMatters: 'The current records do not contain enough financial activity for a meaningful assessment.',
      bestNextAction: 'Record your first invoice or expense, then refresh AI Insights.',
    };
  }

  const profitable = metrics.netProfit > 0;
  const headline = profitable && metrics.outstandingAmount > 0
    ? `Your business is profitable, but ${formatINR(metrics.outstandingAmount)} is still outstanding.`
    : profitable
      ? 'Your business is profitable based on current collected revenue and recorded expenses.'
      : metrics.netProfit < 0
        ? `Recorded expenses exceed collected revenue by ${formatINR(Math.abs(metrics.netProfit))}.`
        : 'Collected revenue currently covers recorded expenses.';

  let whyItMatters = 'Current totals provide a reliable view of the recorded finance position.';
  let bestNextAction = 'Continue monitoring collections and expenses as new records are added.';

  if (metrics.overdueInvoiceCount > 0) {
    whyItMatters = 'Overdue invoices are holding back available cash and weakening collection performance.';
    bestNextAction = 'Review overdue invoices first and follow up by due date.';
  } else if (metrics.outstandingAmount > 0) {
    whyItMatters = 'Uncollected billed value reduces the cash available for day-to-day operations.';
    bestNextAction = 'Review unpaid and pending invoices and assign the next follow-up.';
  } else if (metrics.expenseToRevenueRatio > 80) {
    whyItMatters = 'A high share of collected revenue is being consumed by recorded expenses.';
    bestNextAction = 'Review the largest expense categories before approving additional discretionary spend.';
  }

  return {
    headline,
    whatChanged: [
      `Collected revenue is ${formatINR(metrics.collectedRevenue)}.`,
      `${formatINR(metrics.outstandingAmount)} remains outstanding.`,
      `Net profit after recorded expenses is ${formatINR(metrics.netProfit)}.`,
    ],
    whyItMatters,
    bestNextAction,
  };
};

const buildAttentionItems = (metrics, trends) => {
  const items = [];
  const followUpCount = invoiceFollowUpCount(metrics);

  if (metrics.outstandingAmount > 0) {
    items.push({
      id: 'outstanding-invoices',
      severity: metrics.overdueInvoiceCount > 0 || metrics.collectionRate < 50 ? 'high' : 'medium',
      title: `${formatINR(metrics.outstandingAmount)} is still outstanding`,
      reason: `${followUpCount} invoice${followUpCount === 1 ? ' requires' : 's require'} payment follow-up across unpaid, pending, or overdue statuses.`,
      impact: `Following up can improve cash availability by up to ${formatINR(metrics.outstandingAmount)} if all outstanding invoices are collected.`,
      suggestedAction: 'Review these invoices and prioritize them by due date.',
      actionLabel: metrics.overdueInvoiceCount > 0 ? 'Review overdue invoices' : 'Review unpaid invoices',
      route: '/invoice',
    });
  }
  if (metrics.netProfit < 0 || metrics.expenseToRevenueRatio > 100) {
    items.push({
      id: 'profitability-pressure',
      severity: 'high',
      title: 'Recorded expenses exceed collected revenue',
      reason: `The current finance records show a loss of ${formatINR(Math.abs(metrics.netProfit))}.`,
      impact: 'Continuing at the same cost level can place further pressure on available cash.',
      suggestedAction: 'Review the largest expense categories and confirm which costs can be reduced.',
      actionLabel: 'Review expenses',
      route: '/expenses',
    });
  } else if (trends.profitDirection === 'declining') {
    items.push({
      id: 'profit-decline',
      severity: 'medium',
      title: 'Profit direction has weakened',
      reason: 'Current-period profit is below the preceding valid period.',
      impact: 'A sustained decline could reduce the funds available for operations and growth.',
      suggestedAction: 'Review revenue and expense movement together before planning new spending.',
      actionLabel: 'Open reports',
      route: '/reports',
    });
  }

  return items;
};

const enhanceRecommendation = (item, metrics) => {
  const defaults = {
    reason: item.explanation,
    expectedImpact: 'Completing this action can strengthen finance visibility and operating control.',
    actionLabel: 'Open reports',
    route: '/reports',
  };

  if (['follow-up-overdue-invoices', 'improve-collection-rate'].includes(item.id)) {
    return {
      ...item,
      reason: `${invoiceFollowUpCount(metrics)} invoice${invoiceFollowUpCount(metrics) === 1 ? ' remains' : 's remain'} unpaid, pending, or overdue.`,
      expectedImpact: `Potential collection of up to ${formatINR(metrics.outstandingAmount)} from currently outstanding invoices.`,
      actionLabel: 'Open invoice list',
      route: '/invoice',
    };
  }
  if (item.id === 'review-high-expense-ratio') {
    return {
      ...item,
      reason: `Recorded expenses equal ${metrics.expenseToRevenueRatio}% of collected revenue.`,
      expectedImpact: 'Reducing avoidable costs can protect future margin; the actual saving depends on the expenses reviewed.',
      actionLabel: 'Open expenses',
      route: '/expenses',
    };
  }
  if (item.id === 'review-revenue-decline') {
    return {
      ...item,
      reason: 'Collected revenue is below the preceding valid comparison period.',
      expectedImpact: 'Identifying the cause early can support a more focused billing and collection response.',
      actionLabel: 'Open reports',
      route: '/reports',
    };
  }
  return { ...item, ...defaults };
};

const buildRecommendedActions = (recommendations, metrics, hasData) => {
  if (!hasData) {
    return [{
      id: 'add-finance-records',
      priority: 'low',
      title: 'Add your first finance records',
      reason: 'No meaningful invoice or expense activity is available yet.',
      expectedImpact: 'Adding current records unlocks verified health, risk, and trend insights.',
      suggestedAction: 'Create an invoice, then record expenses as they occur.',
      actionLabel: 'Create an invoice',
      route: '/invoice/create',
    }];
  }
  const hasOverdueAction = recommendations.some((item) => item.id === 'follow-up-overdue-invoices');
  return recommendations
    .filter((item) => !(hasOverdueAction && item.id === 'improve-collection-rate'))
    .map((item) => enhanceRecommendation(item, metrics));
};

const buildPositiveSignals = (metrics, trends, hasData) => {
  if (!hasData) return [];
  const signals = [];
  if (metrics.netProfit > 0) {
    signals.push({
      id: 'positive-profit',
      title: 'Operations are currently profitable',
      detail: `${formatINR(metrics.netProfit)} remains after recorded expenses.`,
      opportunity: metrics.outstandingAmount > 0
        ? 'Protect this position by improving collections before considering additional spending.'
        : 'Review controlled reinvestment while continuing to protect expense discipline.',
    });
  }
  if (metrics.overdueInvoiceCount === 0 && metrics.totalBilledAmount > 0) {
    signals.push({
      id: 'no-overdue-status',
      title: 'No invoices are marked overdue',
      detail: 'Current invoice statuses show no overdue records.',
      opportunity: 'Maintain the current follow-up rhythm and verify statuses when payments arrive.',
    });
  }
  if (trends.revenueGrowth === 'improving') {
    signals.push({
      id: 'revenue-momentum',
      title: 'Revenue direction is improving',
      detail: 'Collected revenue is higher across the available comparable invoice periods.',
      opportunity: 'Identify which current billing activity can be repeated without increasing collection risk.',
    });
  }
  return signals;
};

const buildDataQuality = (metrics, trends, hasData) => {
  const missingHistory = Object.values(trends).includes('insufficient_data');
  const missingData = [
    'Payment received dates',
    'Historical invoice status changes',
  ];
  if (!hasData) missingData.unshift('Meaningful invoice and expense activity');

  return {
    level: !hasData ? 'low' : missingHistory ? 'limited' : 'good',
    message: !hasData
      ? 'Add invoices and expenses to unlock AI financial insights.'
      : missingHistory
        ? 'Trend analysis is limited because previous-period payment history is unavailable.'
        : 'Current totals and the available period comparisons are verified.',
    missingData,
    verifiedData: [
      'Current invoice totals and payment statuses',
      'Current outstanding billed value',
      'Recorded expenses and calculated net profit',
    ],
  };
};

const buildConfidence = (metrics, hasData) => {
  if (!hasData) {
    return { level: 'LIMITED', reason: 'There is not enough recorded finance activity for a meaningful assessment.' };
  }
  if (metrics.hasPreviousRevenuePeriod && metrics.hasPreviousExpensePeriod) {
    return { level: 'HIGH', reason: 'Current totals and two comparable periods are available, while payment-status history remains limited.' };
  }
  return { level: 'MEDIUM', reason: 'Current totals are verified, but historical trend and payment timing data are limited.' };
};

export const buildDashboardInsightsResponse = (analysis, generatedAt = new Date().toISOString()) => {
  const { metrics, trends } = analysis;
  const hasData = hasMeaningfulFinanceData(metrics);
  const dataQuality = buildDataQuality(metrics, trends, hasData);
  const attentionItems = buildAttentionItems(metrics, trends);

  return {
    health: {
      score: analysis.businessHealth.score,
      status: analysis.businessHealth.status,
      plainLanguageStatus: buildPlainLanguageHealth(metrics, hasData),
      mainStrength: buildMainStrength(metrics, hasData),
      mainConcern: buildMainConcern(metrics, hasData),
      hasMeaningfulData: hasData,
      scoreChange: null,
      components: analysis.businessHealth.components,
      explanation: analysis.businessHealth.explanation,
    },
    summary: analysis.narrative,
    brief: buildBrief(metrics, hasData),
    metrics,
    trends: buildTrends(trends),
    risks: attentionItems,
    attentionItems,
    recommendations: analysis.recommendations,
    recommendedActions: buildRecommendedActions(analysis.recommendations, metrics, hasData),
    opportunities: buildPositiveSignals(metrics, trends, hasData),
    positiveSignals: buildPositiveSignals(metrics, trends, hasData),
    dataQuality,
    confidence: buildConfidence(metrics, hasData),
    dataUsed: dataQuality.verifiedData,
    quickActions: [
      { id: 'review-invoices', label: 'Review unpaid invoices', route: '/invoice' },
      { id: 'record-expense', label: 'Record an expense', route: '/expenses' },
      { id: 'generate-report', label: 'Generate an AI report', route: '/reports' },
    ],
    dataLimitations: analysis.dataLimitations,
    source: 'live_database',
    fallbackUsed: analysis.fallbackUsed,
    generatedAt,
  };
};

export const getDashboardAiInsights = asyncHandler(async (req, res) => {
  const snapshot = await loadFinanceSnapshot(req.tenant.id);
  const analysis = await getAiFinanceAnalysis({ snapshot, userId: req.user?.id });
  return res.status(200).json(buildDashboardInsightsResponse(analysis));
});
