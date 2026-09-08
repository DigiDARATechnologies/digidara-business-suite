import assert from 'node:assert/strict';
import test from 'node:test';
import { buildDashboardInsightsResponse } from '../../../src/controllers/ai/aiInsightsController.js';

const createAnalysis = (metricOverrides = {}, trendOverrides = {}) => ({
  businessHealth: {
    score: 82,
    status: 'Good',
    components: {
      collectionRate: { points: 24, weight: 30, value: 80 },
      revenueTrend: { points: 5, weight: 10, value: null, limitation: 'A prior valid revenue period is unavailable.' },
    },
    explanation: 'Deterministic.',
  },
  narrative: 'Collections are healthy, while overdue follow-up remains the priority.',
  metrics: {
    collectedRevenue: 1000,
    totalBilledAmount: 1500,
    totalExpenses: 500,
    collectionRate: 66.67,
    outstandingAmount: 500,
    paidInvoiceCount: 1,
    unpaidInvoiceCount: 1,
    pendingInvoiceCount: 0,
    overdueInvoiceCount: 0,
    netProfit: 500,
    profitMargin: 50,
    expenseToRevenueRatio: 50,
    hasPreviousRevenuePeriod: false,
    hasPreviousExpensePeriod: false,
    ...metricOverrides,
  },
  trends: {
    revenueGrowth: 'insufficient_data',
    expenseGrowth: 'insufficient_data',
    profitDirection: 'insufficient_data',
    collectionMovement: 'insufficient_data',
    overdueMovement: 'insufficient_data',
    ...trendOverrides,
  },
  recommendations: [{ id: 'improve-collection-rate', priority: 'medium', title: 'Improve invoice collection', explanation: 'Collection is below target.', suggestedAction: 'Follow up.' }],
  dataLimitations: ['No payment-received date.'],
  fallbackUsed: true,
});

test('dashboard response preserves old fields and adds a concise actionable brief', () => {
  const response = buildDashboardInsightsResponse(createAnalysis(), '2026-08-03T10:00:00.000Z');
  assert.equal(response.health.score, 82);
  assert.equal(response.health.status, 'Good');
  assert.equal(response.summary, 'Collections are healthy, while overdue follow-up remains the priority.');
  assert.equal(response.brief.whatChanged.length, 3);
  assert.match(response.brief.headline, /outstanding/i);
  assert.equal(response.attentionItems[0].route, '/invoice');
  assert.match(response.recommendedActions[0].expectedImpact, /Rs\. 500\.00/);
  assert.equal(response.confidence.level, 'MEDIUM');
  assert.equal(response.source, 'live_database');
  assert.equal(response.generatedAt, '2026-08-03T10:00:00.000Z');
  assert.equal('rows' in response, false);
});

test('empty finance data provides an onboarding state instead of a meaningful Critical interpretation', () => {
  const response = buildDashboardInsightsResponse(createAnalysis({
    collectedRevenue: 0,
    totalBilledAmount: 0,
    totalExpenses: 0,
    collectionRate: 0,
    outstandingAmount: 0,
    paidInvoiceCount: 0,
    unpaidInvoiceCount: 0,
    pendingInvoiceCount: 0,
    overdueInvoiceCount: 0,
    netProfit: 0,
    profitMargin: 0,
    expenseToRevenueRatio: 0,
  }));
  assert.equal(response.health.hasMeaningfulData, false);
  assert.match(response.brief.headline, /Add invoices and expenses/i);
  assert.equal(response.attentionItems.length, 0);
  assert.equal(response.positiveSignals.length, 0);
  assert.equal(response.confidence.level, 'LIMITED');
  assert.equal(response.recommendedActions[0].route, '/invoice/create');
});

test('multiple unpaid invoices link verified count and outstanding value to the action', () => {
  const response = buildDashboardInsightsResponse(createAnalysis({
    totalBilledAmount: 3000,
    outstandingAmount: 2000,
    unpaidInvoiceCount: 2,
    collectionRate: 33.33,
  }));
  assert.match(response.attentionItems[0].reason, /2 invoices/);
  assert.match(response.attentionItems[0].impact, /Rs\. 2,000\.00/);
  assert.equal(response.attentionItems[0].actionLabel, 'Review unpaid invoices');
});

test('no overdue or outstanding invoices produces no collection risk and a positive signal', () => {
  const response = buildDashboardInsightsResponse(createAnalysis({
    collectedRevenue: 1500,
    totalBilledAmount: 1500,
    outstandingAmount: 0,
    collectionRate: 100,
    unpaidInvoiceCount: 0,
    overdueInvoiceCount: 0,
  }));
  assert.equal(response.attentionItems.some((item) => item.id === 'outstanding-invoices'), false);
  assert.equal(response.positiveSignals.some((item) => item.id === 'no-overdue-status'), true);
});

test('expenses above collected revenue produce a specific linked risk', () => {
  const response = buildDashboardInsightsResponse(createAnalysis({
    totalExpenses: 1500,
    netProfit: -500,
    profitMargin: -50,
    expenseToRevenueRatio: 150,
  }));
  const risk = response.attentionItems.find((item) => item.id === 'profitability-pressure');
  assert.ok(risk);
  assert.match(risk.reason, /Rs\. 500\.00/);
  assert.equal(risk.route, '/expenses');
});

test('missing history is consolidated into data quality instead of changing current totals', () => {
  const response = buildDashboardInsightsResponse(createAnalysis());
  assert.equal(response.dataQuality.level, 'limited');
  assert.match(response.dataQuality.message, /Trend analysis is limited/);
  assert.equal(response.metrics.collectedRevenue, 1000);
});
