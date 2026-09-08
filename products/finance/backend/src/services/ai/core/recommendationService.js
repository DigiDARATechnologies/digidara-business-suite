const recommendation = (id, priority, category, title, explanation, suggestedAction) => ({
  id,
  priority,
  category,
  title,
  explanation,
  suggestedAction,
});

export const generateRecommendations = (metrics, trends = {}) => {
  const recommendations = [];

  if (metrics.overdueInvoiceCount > 0) {
    recommendations.push(recommendation(
      'follow-up-overdue-invoices',
      'high',
      'collections',
      'Follow up overdue invoices',
      `${metrics.overdueInvoiceCount} invoice${metrics.overdueInvoiceCount === 1 ? ' is' : 's are'} marked overdue with an outstanding balance requiring attention.`,
      'Contact the affected customers, confirm payment dates, and update invoice statuses only after payment is verified.',
    ));
  }

  if (metrics.expenseToRevenueRatio > 80) {
    recommendations.push(recommendation(
      'review-high-expense-ratio',
      metrics.expenseToRevenueRatio > 100 ? 'high' : 'medium',
      'profitability',
      'Review the expense base',
      'Recorded expenses consume a high share of collected revenue and are constraining profitability.',
      'Review the largest expense categories and identify reductions that do not disrupt essential operations.',
    ));
  }

  if (metrics.collectionRate < 70 && metrics.totalBilledAmount > 0) {
    recommendations.push(recommendation(
      'improve-collection-rate',
      metrics.collectionRate < 50 ? 'high' : 'medium',
      'collections',
      'Improve invoice collection',
      'A material portion of non-cancelled billed value has not been collected.',
      'Prioritize unpaid and pending invoices by due date and assign an owner for each follow-up.',
    ));
  }

  if (trends.revenueGrowth === 'declining') {
    recommendations.push(recommendation(
      'review-revenue-decline',
      'medium',
      'revenue',
      'Review the revenue decline',
      'Collected revenue for the current valid period is below the preceding valid period.',
      'Review invoice volume and customer activity, while accounting for the lack of payment-received dates.',
    ));
  }

  if (recommendations.length === 0) {
    recommendations.push(recommendation(
      'maintain-current-performance',
      'low',
      'operations',
      'Maintain current performance',
      'No high-priority threshold was triggered by the verified metrics.',
      'Continue monitoring collections, expenses, profitability, and overdue invoices each month.',
    ));
  }

  const priorityOrder = { high: 0, medium: 1, low: 2 };
  return recommendations.sort((a, b) => priorityOrder[a.priority] - priorityOrder[b.priority]);
};

