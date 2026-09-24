import { recordInvoicePayment } from './src/services/payments/paymentService.js';
import sequelize from './src/config/db.js';
import Invoice from './src/models/Invoice.js';
import Student from './src/models/Student.js';
import Client from './src/models/Client.js';
import Payment from './src/models/Payment.js';
import PaymentMatch from './src/models/PaymentMatch.js';
import EntitlementService from './src/services/saas/entitlementService.js';

sequelize.transaction = async (callback) => callback({ LOCK: { UPDATE: 'UPDATE' } });
const invoice = { id: 1, clientId: 7, studentId: null, amount: 1000, paymentStatus: 'Unpaid', dueDate: '2026-12-31', update: async (v) => Object.assign(invoice, v) };
Invoice.findByPk = async () => invoice;
Invoice.findOne = async () => invoice;
Invoice.findAll = async () => [invoice];
const rows = [];
Payment.count = async () => rows.length;
Payment.sum = async () => rows.reduce((s, r) => s + r.amount, 0);
Payment.findOne = async ({ where }) => {
  if (where.idempotencyKey) return rows.find((r) => r.idempotencyKey === where.idempotencyKey) || null;
  return rows[0] || null;
};
Payment.findAll = async () => rows;
Payment.create = async (values) => { const row = { id: rows.length + 1, ...values, amount: Number(values.amount), createdAt: new Date(), update: async (n) => Object.assign(row, n) }; rows.push(row); return row; };
PaymentMatch.create = async () => ({}); PaymentMatch.findOne = async () => null; PaymentMatch.findAll = async () => []; PaymentMatch.count = async () => 0;
EntitlementService.incrementUsage = async () => ({ count: 1 });
EntitlementService.getPeriodBounds = () => ({ periodStart: new Date(), periodEnd: new Date() });

(async () => {
  try {
    const key = 'payment-retry-key-0001';
    const payload = { amount: 300, paymentDate: '2026-08-01', paymentMethod: 'UPI', referenceNumber: 'UPI-1' };
    const first = await recordInvoicePayment(1, 1, payload, 9, key);
    console.log('FIRST:', first.idempotentReplay);
    const replay = await recordInvoicePayment(1, 1, payload, 9, key);
    console.log('REPLAY:', replay.idempotentReplay);
    await recordInvoicePayment(1, 1, { ...payload, amount: 301 }, 9, key);
  } catch (e) {
    console.log('CRASH:', e.message);
  }
})();
