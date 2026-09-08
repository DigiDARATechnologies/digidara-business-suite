import assert from 'node:assert/strict';
import test from 'node:test';
import app from '../../../src/app.js';
import { generateAiFinancialReport, resolveReportPeriod } from '../../../src/services/ai/reports/aiReportService.js';

const invoice = (amount, paymentStatus, issueDate) => ({ amount, paymentStatus, issueDate, createdAt: issueDate, dueDate: issueDate, invoiceNumber: `INV-${issueDate}` });
const expense = (amount, expenseDate) => ({ amount, expenseDate, createdAt: expenseDate });
const snapshot = (invoices = [], expenses = []) => ({ invoices, expenses, students: [], clients: [], loadedAt: new Date('2026-08-31T12:00:00.000Z') });
const august = resolveReportPeriod({ periodType: 'monthly', month: '2026-08' }, new Date('2026-08-03T12:00:00.000Z'));

test('valid monthly period resolves exact boundaries and label', () => {
  assert.deepEqual(august, { type: 'monthly', label: 'August 2026', startDate: '2026-08-01', endDate: '2026-08-31' });
});

test('valid yearly period resolves exact boundaries', () => {
  assert.deepEqual(resolveReportPeriod({ periodType: 'yearly', year: 2026 }, new Date('2026-08-03T12:00:00.000Z')), { type: 'yearly', label: '2026', startDate: '2026-01-01', endDate: '2026-12-31' });
});

test('empty, invalid, and future report periods are rejected', () => {
  assert.throws(() => resolveReportPeriod({}, new Date('2026-08-03')), /required/i);
  assert.throws(() => resolveReportPeriod({ periodType: 'weekly' }, new Date('2026-08-03')), /monthly or yearly/i);
  assert.throws(() => resolveReportPeriod({ periodType: 'monthly', month: 'August 2026' }, new Date('2026-08-03')), /YYYY-MM/i);
  assert.throws(() => resolveReportPeriod({ periodType: 'monthly', month: '2026-09' }, new Date('2026-08-03')), /Future/i);
  assert.throws(() => resolveReportPeriod({ periodType: 'yearly', year: 2027 }, new Date('2026-08-03')), /between/i);
});

test('monthly report uses only verified records inside the selected period', async () => {
  const report = await generateAiFinancialReport({
    period: august,
    snapshot: snapshot([invoice(1000, 'paid', '2026-08-02'), invoice(500, 'unpaid', '2026-08-04'), invoice(9000, 'paid', '2026-07-02')], [expense(300, '2026-08-05'), expense(8000, '2026-07-05')]),
    summarizeWithGroq: async () => null,
  });
  assert.equal(report.sections.financialPosition.totalBilledAmount, 1500);
  assert.equal(report.sections.financialPosition.collectedRevenue, 1000);
  assert.equal(report.sections.expenseAnalysis.totalExpenses, 300);
  assert.equal(report.sections.profitability.netProfit, 700);
  assert.equal(report.sections.collectionAnalysis.outstandingAmount, 500);
  assert.equal(report.period.label, 'August 2026');
  assert.equal(report.source, 'live_database');
  assert.equal(report.fallbackUsed, true);
  assert.equal('invoices' in report, false);
});

test('yearly report includes the selected year and excludes other years', async () => {
  const period = resolveReportPeriod({ periodType: 'yearly', year: 2025 }, new Date('2026-08-03'));
  const report = await generateAiFinancialReport({ period, snapshot: snapshot([invoice(1200, 'paid', '2025-02-01'), invoice(5000, 'paid', '2026-02-01')], [expense(200, '2025-03-01')]), summarizeWithGroq: async () => null });
  assert.equal(report.sections.revenueAnalysis.collectedRevenue, 1200);
  assert.equal(report.sections.expenseAnalysis.totalExpenses, 200);
  assert.equal(report.sections.profitability.netProfit, 1000);
});

test('no invoices and no expenses returns a complete safe report', async () => {
  const report = await generateAiFinancialReport({ period: august, snapshot: snapshot(), summarizeWithGroq: async () => null });
  assert.equal(report.sections.financialPosition.totalBilledAmount, 0);
  assert.equal(report.sections.profitability.netProfit, 0);
  assert.ok(report.sections.businessHealth);
  assert.ok(report.sections.recommendations.length);
  assert.ok(report.dataLimitations.length);
});

test('past-due unpaid invoices remain outstanding and derive overdue status', async () => {
  const report = await generateAiFinancialReport({ period: august, snapshot: snapshot([invoice(750, 'unpaid', '2026-08-02')]), summarizeWithGroq: async () => null });
  assert.equal(report.sections.revenueAnalysis.collectedRevenue, 0);
  assert.equal(report.sections.collectionAnalysis.outstandingAmount, 750);
  assert.equal(report.sections.collectionAnalysis.overdueInvoiceCount, 1);
});

test('expenses above revenue produce deterministic loss risk', async () => {
  const report = await generateAiFinancialReport({ period: august, snapshot: snapshot([invoice(400, 'paid', '2026-08-02')], [expense(900, '2026-08-03')]), summarizeWithGroq: async () => null });
  assert.equal(report.sections.profitability.netProfit, -500);
  assert.ok(report.sections.risks.some((risk) => risk.id === 'profitability-pressure'));
});

test('missing history is declared instead of inventing a trend', async () => {
  const report = await generateAiFinancialReport({ period: august, snapshot: snapshot([invoice(400, 'paid', '2026-08-02')]), summarizeWithGroq: async () => null });
  assert.equal(report.sections.revenueAnalysis.direction, 'insufficient_data');
  assert.ok(report.dataLimitations.some((item) => /comparable month/i.test(item)));
});

test('Groq-disabled and timeout paths return complete deterministic fallback reports', async () => {
  const disabled = await generateAiFinancialReport({ period: august, snapshot: snapshot([invoice(400, 'paid', '2026-08-02')]), summarizeWithGroq: async () => null });
  const timeout = await generateAiFinancialReport({ period: august, snapshot: snapshot([invoice(400, 'paid', '2026-08-02')]), summarizeWithGroq: async () => { throw new Error('timeout'); } });
  assert.equal(disabled.fallbackUsed, true);
  assert.equal(timeout.fallbackUsed, true);
  assert.equal(timeout.sections.financialPosition.collectedRevenue, 400);
});

test('numeric Groq wording is rejected and cannot replace verified values', async () => {
  const report = await generateAiFinancialReport({ period: august, snapshot: snapshot([invoice(400, 'paid', '2026-08-02')]), summarizeWithGroq: async () => 'Revenue will be 999999 next month.' });
  assert.equal(report.fallbackUsed, true);
  assert.equal(report.sections.financialPosition.collectedRevenue, 400);
  assert.doesNotMatch(report.executiveSummary, /999999/);
});

test('report endpoint rejects an unauthorized HTTP request', async (t) => {
  const server = app.listen(0);
  t.after(() => new Promise((resolve, reject) => server.close((error) => (error ? reject(error) : resolve()))));
  await new Promise((resolve) => server.once('listening', resolve));

  const { port } = server.address();
  const response = await fetch(`http://127.0.0.1:${port}/api/ai-insights/report`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ periodType: 'monthly', month: '2026-08' }),
  });

  assert.equal(response.status, 401);
  assert.deepEqual(await response.json(), { message: 'Authentication required. Please sign in.' });
});
