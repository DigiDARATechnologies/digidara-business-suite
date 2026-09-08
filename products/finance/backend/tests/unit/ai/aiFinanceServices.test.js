import assert from 'node:assert/strict';
import test from 'node:test';
import { getAiFinanceAnalysis } from '../../../src/services/ai/core/aiResponseService.js';
import { getCoreFinanceMetrics } from '../../../src/services/ai/core/aiMetricsService.js';
import { calculateBusinessHealth } from '../../../src/services/ai/core/businessHealthService.js';
import { analyzeTrends } from '../../../src/services/ai/core/trendAnalysisService.js';

const AS_OF_DATE = new Date(2026, 7, 3);
const invoice = (amount, paymentStatus, issueDate) => ({ amount, paymentStatus, issueDate, createdAt: issueDate });
const expense = (amount, expenseDate) => ({ amount, expenseDate, createdAt: expenseDate });
const snapshot = (invoices = [], expenses = []) => ({ invoices, expenses, students: [], clients: [], loadedAt: AS_OF_DATE });

test('no invoices returns safe zero metrics and insufficient trends', async () => {
  const metrics = await getCoreFinanceMetrics(snapshot(), { asOfDate: AS_OF_DATE });
  assert.equal(metrics.collectedRevenue, 0);
  assert.equal(metrics.collectionRate, 0);
  assert.equal(metrics.profitMargin, 0);
  assert.equal(metrics.revenueGrowthRate, null);
  assert.equal(analyzeTrends(metrics).revenueGrowth, 'insufficient_data');
});

test('only unpaid invoices are billed and outstanding but not collected', async () => {
  const metrics = await getCoreFinanceMetrics(snapshot([
    invoice(1000, 'Unpaid', '2026-08-01'),
  ]), { asOfDate: AS_OF_DATE });
  assert.equal(metrics.totalBilledAmount, 1000);
  assert.equal(metrics.outstandingAmount, 1000);
  assert.equal(metrics.collectedRevenue, 0);
  assert.equal(metrics.unpaidInvoiceCount, 1);
});

test('paid, unpaid, pending, overdue, and cancelled invoice rules are deterministic', async () => {
  const metrics = await getCoreFinanceMetrics(snapshot([
    invoice(1000, 'Paid', '2026-08-01'),
    invoice(500, 'Unpaid', '2026-08-01'),
    invoice(250, 'Pending', '2026-08-01'),
    invoice(125, 'Overdue', '2026-08-01'),
    invoice(900, 'Cancelled', '2026-08-01'),
  ]), { asOfDate: AS_OF_DATE });
  assert.equal(metrics.collectedRevenue, 1000);
  assert.equal(metrics.totalBilledAmount, 1875);
  assert.equal(metrics.outstandingAmount, 875);
  assert.equal(metrics.collectionRate, 53.33);
  assert.equal(metrics.overdueInvoiceCount, 1);
});

test('zero expenses produce full collected profit without division errors', async () => {
  const metrics = await getCoreFinanceMetrics(snapshot([
    invoice(2000, 'Paid', '2026-08-01'),
  ]), { asOfDate: AS_OF_DATE });
  assert.equal(metrics.totalExpenses, 0);
  assert.equal(metrics.netProfit, 2000);
  assert.equal(metrics.profitMargin, 100);
  assert.equal(metrics.expenseToRevenueRatio, 0);
});

test('expenses higher than revenue produce a loss and a bounded health score', async () => {
  const metrics = await getCoreFinanceMetrics(snapshot(
    [invoice(1000, 'Paid', '2026-08-01')],
    [expense(1500, '2026-08-02')],
  ), { asOfDate: AS_OF_DATE });
  const health = calculateBusinessHealth(metrics);
  assert.equal(metrics.netProfit, -500);
  assert.equal(metrics.profitMargin, -50);
  assert.equal(metrics.expenseToRevenueRatio, 150);
  assert.ok(health.score >= 0 && health.score <= 100);
});

test('missing previous-month data never claims a trend', async () => {
  const metrics = await getCoreFinanceMetrics(snapshot([
    invoice(1000, 'Paid', '2026-08-01'),
  ]), { asOfDate: AS_OF_DATE });
  assert.equal(metrics.revenueGrowthRate, null);
  assert.equal(metrics.hasPreviousRevenuePeriod, false);
  assert.equal(analyzeTrends(metrics).revenueGrowth, 'insufficient_data');
});

test('Groq unavailable returns a complete deterministic fallback', async () => {
  const response = await getAiFinanceAnalysis({
    snapshot: snapshot([invoice(1000, 'Paid', '2026-08-01')]),
    asOfDate: AS_OF_DATE,
    summarizeWithGroq: async () => null,
  });
  assert.equal(response.fallbackUsed, true);
  assert.equal(response.metrics.collectedRevenue, 1000);
  assert.match(response.summary, /Collected revenue is Rs\. 1,000\.00/);
});

test('Groq timeout returns the deterministic fallback without changing metrics', async () => {
  const timeoutError = new Error('Request timed out');
  timeoutError.name = 'AbortError';
  const response = await getAiFinanceAnalysis({
    snapshot: snapshot([invoice(1000, 'Paid', '2026-08-01')]),
    asOfDate: AS_OF_DATE,
    summarizeWithGroq: async () => { throw timeoutError; },
  });
  assert.equal(response.fallbackUsed, true);
  assert.equal(response.metrics.collectedRevenue, 1000);
  assert.match(response.narrative, /verified finance position/i);
});

test('numeric Groq output is rejected so it cannot alter verified results', async () => {
  const response = await getAiFinanceAnalysis({
    snapshot: snapshot([invoice(1000, 'Paid', '2026-08-01')]),
    asOfDate: AS_OF_DATE,
    summarizeWithGroq: async () => 'Revenue is 999999 and the score is 100.',
  });
  assert.equal(response.fallbackUsed, true);
  assert.equal(response.metrics.collectedRevenue, 1000);
  assert.doesNotMatch(response.summary, /999999/);
});

test('SQL-like Groq output is rejected', async () => {
  const response = await getAiFinanceAnalysis({
    snapshot: snapshot([invoice(1000, 'Paid', '2026-08-01')]),
    asOfDate: AS_OF_DATE,
    summarizeWithGroq: async () => 'SELECT sensitive data from the finance tables.',
  });
  assert.equal(response.fallbackUsed, true);
  assert.doesNotMatch(response.summary, /SELECT/i);
});
