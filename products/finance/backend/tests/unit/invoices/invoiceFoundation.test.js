import assert from 'node:assert/strict';
import test from 'node:test';
import { calculateInvoiceItems } from '../../../src/services/invoices/invoiceCalculationService.js';
import { deriveInvoicePaymentStatus } from '../../../src/services/payments/paymentService.js';
import Invoice from '../../../src/models/Invoice.js';
import InvoiceItem from '../../../src/models/InvoiceItem.js';
import '../../../src/models/associations.js';
import * as migration from '../../../migrations/20260819000100-strengthen-invoice-foundation.js';
import { createInvoiceRecord } from '../../../src/services/invoices/invoicePersistenceService.js';
import { invoiceResponse } from '../../../src/controllers/invoices/invoiceController.js';

test('multiple invoice items calculate persisted subtotal, discount, tax, and total exactly', () => {
  const result = calculateInvoiceItems([
    { description: 'Consulting', qty: '2', unitPrice: '100.00', discount: '10', tax: '5' },
    { description: 'Hosting', qty: '1', unitPrice: '50.00', discount: '0', tax: '18' },
  ]);
  assert.deepEqual({ subtotal: result.subtotal, discount: result.discountAmount, tax: result.taxAmount, total: result.totalAmount }, {
    subtotal: '250.00', discount: '20.00', tax: '18.00', total: '248.00',
  });
  assert.equal(result.items[0].lineTotal, '189.00');
  assert.equal(result.items[1].lineTotal, '59.00');
  assert.deepEqual(result.items.map((item) => item.sortOrder), [0, 1]);
});

test('invoice calculation validates required items and unsafe rates', () => {
  assert.throws(() => calculateInvoiceItems([]), /at least one/i);
  assert.throws(() => calculateInvoiceItems([{ description: '', qty: 1, unitPrice: 2 }]), /description/i);
  assert.throws(() => calculateInvoiceItems([{ description: 'Bad', qty: 1, unitPrice: 2, tax: 101 }]), /cannot exceed/i);
});

test('invoice items are normalized associations and lifecycle remains separate from collection status', () => {
  assert.ok(Invoice.associations.items);
  assert.ok(InvoiceItem.associations.invoice);
  assert.equal(Invoice.rawAttributes.currency.defaultValue, 'INR');
  assert.equal(Invoice.rawAttributes.invoiceStatus.defaultValue, 'Sent');
  const status = deriveInvoicePaymentStatus({ invoice: { amount: 100, dueDate: '2099-01-01', invoiceStatus: 'Draft' }, completedPaidAmount: 40, hasAnyPayment: true });
  assert.equal(status, 'Partial');
});

test('additive migration backfills historical totals and creates invoice items without dropping invoices', async () => {
  const columns = { amount: {} };
  const tables = ['Invoices'];
  const queries = [];
  const created = [];
  const queryInterface = {
    describeTable: async () => columns,
    showAllTables: async () => tables,
    addColumn: async (_table, name) => { columns[name] = {}; },
    createTable: async (name) => { tables.push(name); created.push(name); },
    addIndex: async () => {},
    sequelize: { query: async (sql) => { queries.push(sql); } },
  };
  const types = { INTEGER: 'INTEGER', STRING: () => 'STRING', DECIMAL: () => 'DECIMAL', TEXT: 'TEXT', ENUM: () => 'ENUM', DATE: 'DATE' };
  await migration.up(queryInterface, types);
  assert.deepEqual(created, ['InvoiceItems']);
  assert.ok(columns.currency && columns.subtotal && columns.totalAmount && columns.notes && columns.invoiceStatus);
  assert.ok(queries.some((sql) => /subtotal.*amount/i.test(sql)));
  assert.ok(queries.some((sql) => /invoiceStatus.*Cancelled/i.test(sql)));
});

test('item write failure rejects the transactional persistence operation', async () => {
  const originalCreate = Invoice.create;
  const originalBulkCreate = InvoiceItem.bulkCreate;
  const transaction = { id: 'invoice-transaction' };
  let receivedTransaction;
  Invoice.create = async (_values, options) => { receivedTransaction = options.transaction; return { id: 42 }; };
  InvoiceItem.bulkCreate = async (_items, options) => {
    assert.equal(options.transaction, transaction);
    throw new Error('item write failed');
  };
  try {
    await assert.rejects(() => createInvoiceRecord({ invoiceNumber: 'INV-42' }, [{ description: 'Service' }], transaction), /item write failed/);
    assert.equal(receivedTransaction, transaction);
  } finally {
    Invoice.create = originalCreate;
    InvoiceItem.bulkCreate = originalBulkCreate;
  }
});

test('invoice response reconstructs persisted notes, currency, lifecycle, and item aliases', () => {
  const response = invoiceResponse({ toJSON: () => ({ id: 7, amount: '118.00', totalAmount: '118.00', currency: 'USD', notes: 'Persist me', invoiceStatus: 'Draft', paymentStatus: 'Unpaid', dueDate: '2099-01-01', payments: [], items: [{ description: 'Service', quantity: '1.000', unitPrice: '100.00', taxRate: '18.00', discountRate: '0.00', lineTotal: '118.00' }] }) });
  assert.equal(response.currency, 'USD');
  assert.equal(response.notes, 'Persist me');
  assert.equal(response.invoiceStatus, 'Draft');
  assert.equal(response.paymentStatus, 'Unpaid');
  assert.equal(response.items[0].qty, '1.000');
  assert.equal(response.items[0].tax, '18.00');
});

test('invoice response preserves invoice-time bill-to snapshot before linked client fallback', () => {
  const response = invoiceResponse({ toJSON: () => ({ id: 8, amount: '10.00', clientName: 'Invoice Name', clientCompany: 'Invoice Company', clientEmail: 'invoice@example.com', client: { clientName: 'Changed Client Name', company: 'Changed Company', email: 'changed@example.com' }, paymentStatus: 'Unpaid', payments: [], items: [] }) });
  assert.equal(response.clientName, 'Invoice Name');
  assert.equal(response.clientCompany, 'Invoice Company');
  assert.equal(response.clientEmail, 'invoice@example.com');
});
