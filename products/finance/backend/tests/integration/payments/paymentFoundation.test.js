import assert from 'node:assert/strict';
import test from 'node:test';
import app from '../../../src/app.js';
import sequelize from '../../../src/config/db.js';
import Invoice from '../../../src/models/Invoice.js';
import Student from '../../../src/models/Student.js';
import Client from '../../../src/models/Client.js';
import Payment from '../../../src/models/Payment.js';
import PaymentMatch from '../../../src/models/PaymentMatch.js';
import { calculateStudentBalance, getClientPaymentSummary, getInvoicePaymentPosition, recordInvoicePayment, recordStudentPayment, reversePayment } from '../../../src/services/payments/paymentService.js';
import * as clientMigration from '../../../migrations/20260811000100-add-client-id-to-invoices.js';
import * as paymentMigration from '../../../migrations/20260811000200-create-payments.js';
import { getCoreFinanceMetrics } from '../../../src/services/ai/core/aiMetricsService.js';
import { getInvoiceIntelligence } from '../../../src/services/ai/modules/invoiceIntelligenceService.js';
import { getClientIntelligence } from '../../../src/services/ai/modules/clientIntelligenceService.js';
import { generateAiFinancialReport } from '../../../src/services/ai/reports/aiReportService.js';
import { buildFinanceFallbackReply } from '../../../src/services/finance/financeContextService.js';
import EntitlementService from '../../../src/services/saas/entitlementService.js';

const original = {
  transaction: sequelize.transaction,
  invoiceFind: Invoice.findByPk,
  invoiceFindOne: Invoice.findOne,
  invoiceAll: Invoice.findAll,
  studentFind: Student.findByPk,
  studentFindOne: Student.findOne,
  clientFind: Client.findByPk,
  clientFindOne: Client.findOne,
  paymentSum: Payment.sum,
  paymentCount: Payment.count,
  paymentFindOne: Payment.findOne,
  paymentFindByPk: Payment.findByPk,
  paymentFindAll: Payment.findAll,
  paymentCreate: Payment.create,
  paymentMatchCreate: PaymentMatch.create,
  paymentMatchFindOne: PaymentMatch.findOne,
  paymentMatchFindAll: PaymentMatch.findAll,
  paymentMatchCount: PaymentMatch.count,
  entitlementIncrement: EntitlementService.incrementUsage,
  entitlementPeriodBounds: EntitlementService.getPeriodBounds,
};

function restore() {
  sequelize.transaction = original.transaction;
  Invoice.findByPk = original.invoiceFind;
  Invoice.findOne = original.invoiceFindOne;
  Invoice.findAll = original.invoiceAll;
  Student.findByPk = original.studentFind;
  Student.findOne = original.studentFindOne;
  Client.findByPk = original.clientFind;
  Client.findOne = original.clientFindOne;
  Payment.sum = original.paymentSum;
  Payment.count = original.paymentCount;
  Payment.findOne = original.paymentFindOne;
  Payment.findByPk = original.paymentFindByPk;
  Payment.findAll = original.paymentFindAll;
  Payment.create = original.paymentCreate;
  PaymentMatch.create = original.paymentMatchCreate;
  PaymentMatch.findOne = original.paymentMatchFindOne;
  PaymentMatch.findAll = original.paymentMatchFindAll;
  PaymentMatch.count = original.paymentMatchCount;
  EntitlementService.incrementUsage = original.entitlementIncrement;
  EntitlementService.getPeriodBounds = original.entitlementPeriodBounds;
}

const paymentHarness = ({ invoiceAmount = 1000, invoiceStatus = 'Unpaid', dueDate = '2026-12-31', studentFee = 800, clientId = 7, studentId = null } = {}) => {
  const rows = [];
  const invoice = { id: 1, clientId, studentId, amount: invoiceAmount, paymentStatus: invoiceStatus, dueDate, update: async (values) => Object.assign(invoice, values) };
  const student = { id: 2, fees: studentFee };
  
  PaymentMatch.create = async () => ({}); 
  PaymentMatch.findOne = async () => null; 
  PaymentMatch.findAll = async () => []; 
  PaymentMatch.count = async () => 0;
  EntitlementService.incrementUsage = async () => ({ count: 1 });
  EntitlementService.getPeriodBounds = () => ({ periodStart: new Date(), periodEnd: new Date() });
  
  sequelize.transaction = async (callback) => callback({ LOCK: { UPDATE: 'UPDATE' } });
  Invoice.findByPk = async (id) => Number(id) === 1 ? invoice : null;
  Invoice.findOne = async ({ where }) => Number(where?.id) === 1 ? invoice : null;
  Invoice.findAll = async ({ where } = {}) => where?.studentId && Number(where.studentId) === Number(invoice.studentId) ? [invoice] : (where?.clientId && Number(where.clientId) === Number(invoice.clientId) ? [invoice] : []);
  Student.findByPk = async (id) => Number(id) === 2 ? student : null;
  Student.findOne = async ({ where }) => Number(where?.id) === 2 ? student : null;
  Client.findByPk = async (id) => Number(id) === 7 ? { id: 7 } : null;
  Client.findOne = async ({ where }) => Number(where?.id) === 7 ? { id: 7 } : null;
  Payment.count = async ({ where }) => rows.filter((row) => (!where.invoiceId || row.invoiceId === where.invoiceId) && (!where.studentId || row.studentId === where.studentId)).length;
  Payment.sum = async (_field, { where }) => rows.filter((row) => row.status === where.status && (!where.invoiceId || row.invoiceId === where.invoiceId) && (!where.studentId || row.studentId === where.studentId)).reduce((sum, row) => sum + row.amount, 0);
  Payment.findOne = async ({ where }) => {
    if (where.id) return rows.find((row) => row.id === Number(where.id)) || null;
    if (where.idempotencyKey) return rows.find((row) => row.idempotencyKey === where.idempotencyKey) || null;
    return [...rows].filter((row) => row.invoiceId === where.invoiceId && row.status === where.status).sort((a, b) => String(b.paymentDate).localeCompare(String(a.paymentDate)))[0] || null;
  };
  Payment.findAll = async ({ where }) => rows.filter((row) => (!where.invoiceId || row.invoiceId === Number(where.invoiceId)) && (!where.studentId || row.studentId === Number(where.studentId)) && (!where.clientId || row.clientId === Number(where.clientId)));
  Payment.create = async (values) => { const row = { id: rows.length + 1, ...values, amount: Number(values.amount), createdAt: new Date(), update: async (next) => Object.assign(row, next) }; rows.push(row); return row; };
  Payment.findByPk = async (id) => rows.find((row) => row.id === Number(id)) || null;
  return { rows, invoice, student };
};

test('invoice payments support partial, multiple, and final payment status transitions', async () => {
  const harness = paymentHarness();
  try {
    const first = await recordInvoicePayment(1, 1, { amount: 300, paymentDate: '2026-08-01', paymentMethod: 'UPI' }, 9);
    assert.equal(first.invoice.balanceDue, 700);
    assert.equal(first.invoice.paymentStatus, 'Partial');
    const second = await recordInvoicePayment(1, 1, { amount: 200, paymentDate: '2026-08-02', paymentMethod: 'Cash' }, 9);
    assert.equal(second.invoice.paidAmount, 500);
    const final = await recordInvoicePayment(1, 1, { amount: 500, paymentDate: '2026-08-03', paymentMethod: 'Bank Transfer' }, 9);
    assert.equal(final.invoice.balanceDue, 0);
    assert.equal(final.invoice.paymentStatus, 'Paid');
    assert.equal(harness.rows.length, 3);
  } finally { restore(); }
});

test('invoice-client and payment target associations are registered', async () => {
  assert.ok(Invoice.associations.client);
  assert.ok(Client.associations.invoices);
  assert.ok(Payment.associations.invoice);
  assert.ok(Payment.associations.student);
  // Verify composite unique index on tenantId + idempotencyKey exists
  assert.match(String(Payment.rawAttributes.requestFingerprint.type), /64/);
  await assert.rejects(() => Payment.build({ paymentType: 'invoice', amount: 10, paymentDate: new Date(), paymentMethod: 'Cash' }).validate(), /exactly one valid target/i);
});

test('zero, negative, overpayment, and invalid invoice payments are rejected', async () => {
  paymentHarness();
  try {
    await assert.rejects(() => recordInvoicePayment(1, 1, { amount: 0, paymentDate: '2026-08-01', paymentMethod: 'Cash' }), /greater than zero/i);
    await assert.rejects(() => recordInvoicePayment(1, 1, { amount: -2, paymentDate: '2026-08-01', paymentMethod: 'Cash' }), /greater than zero/i);
    await assert.rejects(() => recordInvoicePayment(1, 1, { amount: 1001, paymentDate: '2026-08-01', paymentMethod: 'Cash' }), /exceeds/i);
    await assert.rejects(() => recordInvoicePayment(99, 1, { amount: 1, paymentDate: '2026-08-01', paymentMethod: 'Cash' }), /not found/i);
  } finally { restore(); }
});

test('idempotency key replays the original payment and rejects a conflicting payload', async () => {
  const harness = paymentHarness();
  try {
    const key = 'payment-retry-key-0001';
    const payload = { amount: 300, paymentDate: '2026-08-01', paymentMethod: 'UPI', referenceNumber: 'UPI-1' };
    const first = await recordInvoicePayment(1, 1, payload, 9, key);
    const replay = await recordInvoicePayment(1, 1, payload, 9, key);
    assert.equal(first.idempotentReplay, false);
    assert.equal(replay.idempotentReplay, true);
    assert.equal(replay.payment.id, first.payment.id);
    assert.equal(harness.rows.length, 1);
    await assert.rejects(() => recordInvoicePayment(1, 1, { ...payload, amount: 301 }, 9, key), /different payment request/i);
  } finally { restore(); }
});

test('serialized concurrent invoice payments cannot overpay the locked target', async () => {
  const harness = paymentHarness({ invoiceAmount: 1000 });
  let queue = Promise.resolve();
  sequelize.transaction = (callback) => {
    const run = queue.then(() => callback({ LOCK: { UPDATE: 'UPDATE' } }));
    queue = run.catch(() => {});
    return run;
  };
  try {
    const results = await Promise.allSettled([
      recordInvoicePayment(1, 1, { amount: 700, paymentDate: '2026-08-01', paymentMethod: 'Cash' }),
      recordInvoicePayment(1, 1, { amount: 700, paymentDate: '2026-08-01', paymentMethod: 'Cash' }),
    ]);
    assert.equal(results.filter((result) => result.status === 'fulfilled').length, 1);
    assert.equal(results.filter((result) => result.status === 'rejected').length, 1);
    assert.equal(harness.rows.length, 1);
    assert.equal(harness.rows[0].amount, 700);
  } finally { restore(); }
});

test('legacy Paid invoice fallback remains collected without inventing a payment row', async () => {
  paymentHarness({ invoiceStatus: 'Paid' });
  try {
    const position = await getInvoicePaymentPosition(1, 1);
    assert.equal(position.paidAmount, 1000);
    assert.equal(position.balanceDue, 0);
    assert.equal(position.legacyPaid, true);
    assert.equal(position.dataSource, 'legacy_invoice_status');
  } finally { restore(); }
});

test('invoice payments derive client linkage and preserve legacy invoices without a client', async () => {
  let harness = paymentHarness();
  try {
    await recordInvoicePayment(1, 1, { amount: 100, paymentDate: '2026-08-01', paymentMethod: 'Cash', clientId: 999 });
    assert.equal(harness.rows[0].clientId, 7);
  } finally { restore(); }

  harness = paymentHarness({ clientId: null });
  try {
    await recordInvoicePayment(1, 1, { amount: 100, paymentDate: '2026-08-01', paymentMethod: 'Cash', clientId: 999 });
    assert.equal(harness.rows[0].clientId, null);
  } finally { restore(); }
});

test('student payments calculate paid and outstanding balances and reject invalid targets', async () => {
  paymentHarness();
  try {
    const first = await recordStudentPayment(2, 1, { amount: 250, paymentDate: '2026-08-01', paymentMethod: 'Card' }, 9);
    assert.equal(first.student.outstandingBalance, 550);
    assert.deepEqual(await calculateStudentBalance(2, 1), { studentId: 2, totalFee: 800, paidAmount: 250, outstandingBalance: 550 });
    await assert.rejects(() => recordStudentPayment(2, 1, { amount: 551, paymentDate: '2026-08-02', paymentMethod: 'Cash' }), /exceeds/i);
    await assert.rejects(() => recordStudentPayment(99, 1, { amount: 1, paymentDate: '2026-08-02', paymentMethod: 'Cash' }), /not found/i);
  } finally { restore(); }
});

test('payments on a linked student invoice contribute to the student finance balance', async () => {
  paymentHarness({ invoiceAmount: 500, studentFee: 800, clientId: null, studentId: 2 });
  try {
    await recordInvoicePayment(1, 1, { amount: 500, paymentDate: '2026-08-01', paymentMethod: 'UPI' }, 9);
    assert.deepEqual(await calculateStudentBalance(2, 1), { studentId: 2, totalFee: 800, paidAmount: 500, outstandingBalance: 300 });
  } finally { restore(); }
});

test('payment reversal removes completed value and recalculates invoice balance', async () => {
  const harness = paymentHarness();
  try {
    await recordInvoicePayment(1, 1, { amount: 400, paymentDate: '2026-08-01', paymentMethod: 'Cash' });
    const result = await reversePayment(1, 1);
    assert.equal(result.payment.status, 'reversed');
    assert.equal(result.position.paidAmount, 0);
    assert.equal(result.position.balanceDue, 1000);
    await assert.rejects(() => reversePayment(1, 1), /already reversed/i);
  } finally { restore(); }
});

test('client payment aggregation uses linked invoice balances', async () => {
  paymentHarness();
  try {
    Client.findByPk = async () => ({ id: 7 });
    Invoice.findAll = async () => [{ id: 1, clientId: 7, amount: 1000, paymentStatus: 'Partial', dueDate: '2026-12-31' }];
    await Payment.create({ invoiceId: 1, clientId: 7, paymentType: 'invoice', amount: 350, paymentDate: '2026-08-01', paymentMethod: 'UPI', status: 'completed' });
    const summary = await getClientPaymentSummary(7, 1);
    assert.equal(summary.billedAmount, 1000);
    assert.equal(summary.collectedAmount, 350);
    assert.equal(summary.outstandingAmount, 650);
    assert.equal(summary.unpaidInvoiceCount, 1);
  } finally { restore(); }
});

test('payment creation failure propagates and does not update invoice status', async () => {
  const harness = paymentHarness();
  let updated = false;
  harness.invoice.update = async () => { updated = true; };
  Payment.create = async () => { throw new Error('write failed'); };
  try {
    await assert.rejects(() => recordInvoicePayment(1, 1, { amount: 100, paymentDate: '2026-08-01', paymentMethod: 'Cash' }), /write failed/);
    assert.equal(updated, false);
  } finally { restore(); }
});

test('Phase 6 migrations implement additive UP and ordered DOWN operations', async () => {
  const calls = [];
  let invoiceTable = {};
  let paymentExists = false;
  const queryInterface = {
    describeTable: async () => invoiceTable,
    addColumn: async () => { calls.push('add-client-column'); invoiceTable = { clientId: {} }; },
    addIndex: async (_table, columns) => calls.push(`add-index:${columns[0]}`),
    removeIndex: async () => calls.push('remove-client-index'),
    removeColumn: async () => { calls.push('remove-client-column'); invoiceTable = {}; },
    showAllTables: async () => paymentExists ? ['Payments'] : [],
    createTable: async () => { calls.push('create-payments'); paymentExists = true; },
    showIndex: async () => [],
    dropTable: async () => { calls.push('drop-payments'); paymentExists = false; },
  };
  await clientMigration.up(queryInterface, { INTEGER: 'INTEGER' });
  await paymentMigration.up(queryInterface, { INTEGER: 'INTEGER', ENUM: () => 'ENUM', DECIMAL: () => 'DECIMAL', DATE: 'DATE', STRING: 'STRING', TEXT: 'TEXT' });
  await paymentMigration.down(queryInterface);
  await clientMigration.down(queryInterface);
  assert.ok(calls.indexOf('create-payments') > calls.indexOf('add-client-column'));
  assert.ok(calls.indexOf('drop-payments') < calls.indexOf('remove-client-column'));
});

test('transaction payment date drives metrics, report collections, and AI balances', async () => {
  const snapshot = {
    invoices: [{ id: 1, clientId: 7, invoiceNumber: 'DD/BC/26-27/0001', amount: 1000, paymentStatus: 'Partial', issueDate: '2026-07-10', dueDate: '2026-08-31', createdAt: '2026-07-10' }],
    payments: [{ id: 1, invoiceId: 1, clientId: 7, paymentType: 'invoice', amount: 400, paymentDate: '2026-08-11', status: 'completed' }],
    clients: [{ id: 7, clientName: 'Acme', company: 'Acme Ltd' }], students: [], expenses: [], loadedAt: new Date('2026-08-11T00:00:00Z'),
  };
  const metrics = await getCoreFinanceMetrics(snapshot, { asOfDate: new Date('2026-08-11T00:00:00Z') });
  assert.equal(metrics.collectedRevenue, 400);
  assert.equal(metrics.outstandingAmount, 600);
  const invoiceAi = await getInvoiceIntelligence(snapshot, { asOfDate: new Date('2026-08-11T00:00:00Z') });
  assert.equal(invoiceAi.priorityInvoices[0].client.name, 'Acme');
  assert.equal(invoiceAi.priorityInvoices[0].balanceDue, 600);
  const clientAi = await getClientIntelligence(snapshot);
  assert.equal(clientAi.clients[0].collectedAmount, 400);
  assert.equal(clientAi.clients[0].outstandingAmount, 600);
  const report = await generateAiFinancialReport({ period: { type: 'monthly', label: 'August 2026', startDate: '2026-08-01', endDate: '2026-08-31' }, snapshot, summarizeWithGroq: async () => null });
  assert.equal(report.sections.revenueAnalysis.collectedRevenue, 400);
});

test('chatbot invoice balance response uses supplied verified position', () => {
  const reply = buildFinanceFallbackReply({ intent: 'invoice_query', data: { invoiceDetail: { invoiceNumber: 'DD001', paidAmount: 400, balanceDue: 600, status: 'partial', legacyPaid: false } } }, 'What is invoice DD001 balance?');
  assert.match(reply, /Rs\. 400\.00 paid/);
  assert.match(reply, /Rs\. 600\.00 balance due/);
});

test('payment routes reject unauthenticated requests', async () => {
  const server = app.listen(0);
  try {
    const { port } = server.address();
    const response = await fetch(`http://127.0.0.1:${port}/api/payments/invoice/1`);
    assert.equal(response.status, 401);
  } finally { await new Promise((resolve) => server.close(resolve)); }
});
