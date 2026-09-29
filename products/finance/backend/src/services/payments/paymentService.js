import sequelize from '../../config/db.js';
import { tenantFind, tenantFindAll } from '../../utils/tenantHelpers.js';
import Invoice from '../../models/Invoice.js';
import Student from '../../models/Student.js';
import Client from '../../models/Client.js';
import { normalizeDateOnly } from '../../utils/dateOnly.js';
import EntitlementService from '../saas/entitlementService.js';
import Payment from '../../models/Payment.js';
import '../../models/associations.js';
import { getSnapshotInvoicePosition, normalizePaymentStatus, toDateKey, toNumber } from '../finance/financeDataService.js';
import { createHash } from 'node:crypto';
import { recordAuditEvent } from '../audit/auditService.js';
import { runPaymentMatchingAgent } from './paymentMatchingService.js';

export const PAYMENT_METHODS = Object.freeze(['Cash', 'UPI', 'Bank Transfer', 'Card', 'Cheque', 'Other']);
const money = (value) => Math.round((toNumber(value) + Number.EPSILON) * 100) / 100;
const serviceError = (message, statusCode = 400) => Object.assign(new Error(message), { statusCode });
const assertTenantId = (tenantId) => {
  if (tenantId === undefined || tenantId === null) {
    throw Object.assign(new Error('[paymentService] tenantId is required but was not provided. Ensure req.user.tenantId is propagated from the controller.'), { statusCode: 500 });
  }
};
const fingerprintPayment = (targetType, targetId, payload) => createHash('sha256').update(JSON.stringify({
  targetType,
  targetId: String(targetId),
  amount: money(payload.amount),
  paymentDate: toDateKey(payload.paymentDate),
  paymentMethod: payload.paymentMethod,
  referenceNumber: payload.referenceNumber?.trim() || null,
  notes: payload.notes?.trim() || null,
})).digest('hex');

const findIdempotentPayment = async (idempotencyKey, tenantId, requestFingerprint, transaction) => {
  if (!idempotencyKey) return null;
  const existing = await Payment.findOne({ where: { idempotencyKey, tenantId }, transaction });
  if (!existing) return null;
  if (existing.requestFingerprint !== requestFingerprint) throw serviceError('Idempotency key was already used for a different payment request.', 409);
  return existing;
};

const validatePaymentInput = ({ amount, paymentDate, paymentMethod }) => {
  if (!Number.isFinite(Number(amount)) || Number(amount) <= 0) throw serviceError('Payment amount must be greater than zero.');
  if (!paymentDate) throw serviceError('A valid payment date is required.');
  // FIX [F-52]: Compare date-only strings (YYYY-MM-DD) instead of full timestamps.
  // The previous check `new Date(paymentDate) > new Date()` was timezone-unsafe:
  // "2026-09-29" is parsed as midnight UTC, which is already past midnight in UTC+5:30
  // so a genuinely future date could slip through on timezone boundaries.
  // Normalising both sides to the UTC date key makes the comparison unambiguous.
  const dateKey = toDateKey(paymentDate);
  if (!dateKey) throw serviceError('A valid payment date is required.');
  const todayKey = toDateKey(new Date());
  if (dateKey > todayKey) throw serviceError('Payment date cannot be in the future.');
  if (!PAYMENT_METHODS.includes(paymentMethod)) throw serviceError(`Payment method must be one of: ${PAYMENT_METHODS.join(', ')}.`);
};

const completedWhere = { status: 'completed' };
const completedTotal = async (where, transaction) => money(await Payment.sum('amount', { where: { ...where, ...completedWhere }, transaction }) || 0);

export const deriveInvoicePaymentStatus = ({ invoice, completedPaidAmount, hasAnyPayment, asOfDate = new Date() }) => {
  const balance = money(toNumber(invoice.amount) - completedPaidAmount);
  if (balance <= 0) return 'Paid';
  if (completedPaidAmount > 0) return 'Partial';
  if (invoice.dueDate && toDateKey(invoice.dueDate) < toDateKey(asOfDate)) return 'Overdue';
  const existing = normalizePaymentStatus(invoice.paymentStatus);
  if (!hasAnyPayment && existing === 'pending') return 'Pending';
  return 'Unpaid';
};

export const getInvoicePaymentPosition = async (invoiceOrId, tenantId, transaction) => {
  assertTenantId(tenantId);
  const invoice = typeof invoiceOrId === 'object' ? invoiceOrId : await tenantFind(Invoice, invoiceOrId, tenantId, { transaction });
  if (!invoice) throw serviceError('Invoice not found.', 404);
  const [transactionalPaidAmount, paymentRowCount, lastPayment] = await Promise.all([
    completedTotal({ invoiceId: invoice.id, tenantId }, transaction),
    Payment.count({ where: { invoiceId: invoice.id, tenantId }, transaction }),
    Payment.findOne({ where: { invoiceId: invoice.id, tenantId, status: 'completed' }, order: [['paymentDate', 'DESC'], ['id', 'DESC']], transaction }),
  ]);
  const legacyPaid = paymentRowCount === 0 && normalizePaymentStatus(invoice.paymentStatus) === 'paid';
  const paidAmount = legacyPaid ? money(invoice.amount) : transactionalPaidAmount;
  return {
    invoiceId: invoice.id,
    invoiceAmount: money(invoice.amount),
    paidAmount,
    balanceDue: money(Math.max(0, toNumber(invoice.amount) - paidAmount)),
    lastPaymentDate: lastPayment?.paymentDate || null,
    paymentStatus: legacyPaid ? 'Paid' : deriveInvoicePaymentStatus({ invoice, completedPaidAmount: paidAmount, hasAnyPayment: paymentRowCount > 0 }),
    legacyPaid,
    dataSource: legacyPaid ? 'legacy_invoice_status' : 'payment_transactions',
  };
};

export const calculateInvoicePaidAmount = async (invoiceId, tenantId, transaction) => (await getInvoicePaymentPosition(invoiceId, tenantId, transaction)).paidAmount;
export const calculateInvoiceBalance = async (invoiceId, tenantId, transaction) => (await getInvoicePaymentPosition(invoiceId, tenantId, transaction)).balanceDue;

export const calculateStudentPaidAmount = async (studentId, tenantId, transaction) => {
  const [directPaidAmount, invoices] = await Promise.all([
    completedTotal({ studentId, tenantId }, transaction),
    tenantFindAll(Invoice, tenantId, { where: { studentId }, transaction }),
  ]);
  const invoicePositions = await Promise.all(invoices.map((invoice) => getInvoicePaymentPosition(invoice, tenantId, transaction)));
  return money(directPaidAmount + invoicePositions.reduce((sum, position) => sum + position.paidAmount, 0));
};
export const calculateStudentBalance = async (studentId, tenantId, transaction) => {
  const student = await tenantFind(Student, studentId, tenantId, { transaction });
  if (!student) throw serviceError('Student not found.', 404);
  const paidAmount = await calculateStudentPaidAmount(studentId, tenantId, transaction);
  return { studentId: student.id, totalFee: money(student.fees), paidAmount, outstandingBalance: money(Math.max(0, toNumber(student.fees) - paidAmount)) };
};

const safePayment = (payment) => {
  const row = payment?.toJSON ? payment.toJSON() : payment;
  return row && {
    id: row.id,
    invoiceId: row.invoiceId,
    studentId: row.studentId,
    clientId: row.clientId,
    paymentType: row.paymentType,
    amount: money(row.amount),
    paymentDate: row.paymentDate,
    paymentMethod: row.paymentMethod,
    referenceNumber: row.referenceNumber || null,
    notes: row.notes || null,
    status: row.status,
    createdAt: row.createdAt,
  };
};

export const recordInvoicePayment = async (invoiceId, tenantId, payload, recordedBy = null, idempotencyKey = null, auditContext = null) => sequelize.transaction(async (transaction) => {
  assertTenantId(tenantId);
  validatePaymentInput(payload);
  const invoice = await tenantFind(Invoice, invoiceId, tenantId, { transaction, lock: transaction.LOCK.UPDATE });
  if (!invoice) throw serviceError('Invoice not found.', 404);
  if (invoice.invoiceStatus === 'Cancelled') throw serviceError('Payments cannot be recorded against a cancelled invoice.', 409);
  const requestFingerprint = fingerprintPayment('invoice', invoice.id, payload);
  const replay = await findIdempotentPayment(idempotencyKey, tenantId, requestFingerprint, transaction);
  if (replay) return { payment: safePayment(replay), invoice: await getInvoicePaymentPosition(invoice, tenantId, transaction), idempotentReplay: true };
  const position = await getInvoicePaymentPosition(invoice, tenantId, transaction);
  const amount = money(payload.amount);
  if (amount > position.balanceDue) throw serviceError(`Payment exceeds the remaining balance of ${position.balanceDue}.`);
  const payment = await Payment.create({
    tenantId,
    invoiceId: invoice.id,
    studentId: null,
    clientId: invoice.clientId || null,
    paymentType: 'invoice',
    amount,
    paymentDate: payload.paymentDate,
    paymentMethod: payload.paymentMethod,
    referenceNumber: payload.referenceNumber?.trim() || null,
    notes: payload.notes?.trim() || null,
    status: 'completed',
    recordedBy,
    idempotencyKey,
    requestFingerprint,
  }, { transaction });
  const updatedPosition = await getInvoicePaymentPosition(invoice, tenantId, transaction);
  await invoice.update({ paymentStatus: updatedPosition.paymentStatus }, { transaction });
  if (auditContext) await recordAuditEvent({ action: 'PAYMENT_CREATED', entityType: 'Payment', entityId: payment.id, description: 'Invoice payment recorded.', afterData: safePayment(payment), metadata: { invoiceId: invoice.id }, context: auditContext, transaction });
  
  const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('payments');
  await EntitlementService.incrementUsage(tenantId, 'payments', 1, periodStart, periodEnd, transaction);

  // Run the matching agent (errors are swallowed inside the agent — payment is never rolled back)
  await runPaymentMatchingAgent(payment, auditContext, transaction);
  return { payment: safePayment(payment), invoice: updatedPosition, idempotentReplay: false };
});

export const recordStudentPayment = async (studentId, tenantId, payload, recordedBy = null, idempotencyKey = null, auditContext = null) => sequelize.transaction(async (transaction) => {
  assertTenantId(tenantId);
  validatePaymentInput(payload);
  const student = await tenantFind(Student, studentId, tenantId, { transaction, lock: transaction.LOCK.UPDATE });
  if (!student) throw serviceError('Student not found.', 404);
  const requestFingerprint = fingerprintPayment('student_fee', student.id, payload);
  const replay = await findIdempotentPayment(idempotencyKey, tenantId, requestFingerprint, transaction);
  if (replay) return { payment: safePayment(replay), student: await calculateStudentBalance(student.id, tenantId, transaction), idempotentReplay: true };
  const position = await calculateStudentBalance(student.id, tenantId, transaction);
  const amount = money(payload.amount);
  if (amount > position.outstandingBalance) throw serviceError(`Payment exceeds the remaining student balance of ${position.outstandingBalance}.`);
  const payment = await Payment.create({ tenantId, studentId: student.id, invoiceId: null, clientId: null, paymentType: 'student_fee', amount, paymentDate: payload.paymentDate, paymentMethod: payload.paymentMethod, referenceNumber: payload.referenceNumber?.trim() || null, notes: payload.notes?.trim() || null, status: 'completed', recordedBy, idempotencyKey, requestFingerprint }, { transaction });
  if (auditContext) await recordAuditEvent({ action: 'PAYMENT_CREATED', entityType: 'Payment', entityId: payment.id, description: 'Student fee payment recorded.', afterData: safePayment(payment), metadata: { studentId: student.id }, context: auditContext, transaction });
  
  const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('payments');
  await EntitlementService.incrementUsage(tenantId, 'payments', 1, periodStart, periodEnd, transaction);

  // Run the matching agent (errors are swallowed inside the agent — payment is never rolled back)
  await runPaymentMatchingAgent(payment, auditContext, transaction);
  return { payment: safePayment(payment), student: await calculateStudentBalance(student.id, tenantId, transaction), idempotentReplay: false };
});

export const recordClientPayment = async (clientId, tenantId, payload, recordedBy = null, idempotencyKey = null, auditContext = null) => sequelize.transaction(async (transaction) => {
  assertTenantId(tenantId);
  validatePaymentInput(payload);
  const client = await tenantFind(Client, clientId, tenantId, { transaction, lock: transaction.LOCK.UPDATE });
  if (!client) throw serviceError('Client not found.', 404);
  const requestFingerprint = fingerprintPayment('client', client.id, payload);
  const replay = await findIdempotentPayment(idempotencyKey, tenantId, requestFingerprint, transaction);
  if (replay) return { payment: safePayment(replay), summary: await getClientPaymentSummary(client.id, tenantId), idempotentReplay: true };
  const amount = money(payload.amount);
  const payment = await Payment.create({
    tenantId,
    clientId: client.id,
    invoiceId: null,
    studentId: null,
    paymentType: 'invoice',
    amount,
    paymentDate: payload.paymentDate,
    paymentMethod: payload.paymentMethod,
    referenceNumber: payload.referenceNumber?.trim() || null,
    notes: payload.notes?.trim() || null,
    status: 'completed',
    recordedBy,
    idempotencyKey,
    requestFingerprint,
  }, { transaction });
  if (auditContext) await recordAuditEvent({ action: 'PAYMENT_CREATED', entityType: 'Payment', entityId: payment.id, description: 'Client unlinked payment recorded.', afterData: safePayment(payment), metadata: { clientId: client.id }, context: auditContext, transaction });
  
  const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('payments');
  await EntitlementService.incrementUsage(tenantId, 'payments', 1, periodStart, periodEnd, transaction);

  // Run the matching agent to auto-match to open client invoices
  await runPaymentMatchingAgent(payment, auditContext, transaction);
  return { payment: safePayment(payment), summary: await getClientPaymentSummary(client.id, tenantId), idempotentReplay: false };
});

const paymentHistory = async (where, tenantId) => (await Payment.findAll({ where: { ...where, tenantId }, order: [['paymentDate', 'DESC'], ['id', 'DESC']] })).map(safePayment);
export const getInvoicePayments = (invoiceId, tenantId) => paymentHistory({ invoiceId }, tenantId);
export const getStudentPayments = (studentId, tenantId) => paymentHistory({ studentId }, tenantId);
export const getClientPayments = (clientId, tenantId) => paymentHistory({ clientId }, tenantId);

export const reversePayment = async (paymentId, tenantId, auditContext = null, reason = null) => sequelize.transaction(async (transaction) => {
  assertTenantId(tenantId);
  const payment = await tenantFind(Payment, paymentId, tenantId, { transaction, lock: transaction.LOCK.UPDATE });
  if (!payment) throw serviceError('Payment not found.', 404);
  if (payment.status === 'reversed') throw serviceError('Payment is already reversed.', 409);
  const before = safePayment(payment);
  await payment.update({ status: 'reversed' }, { transaction });
  let position = null;
  if (payment.invoiceId) {
    const invoice = await tenantFind(Invoice, payment.invoiceId, tenantId, { transaction, lock: transaction.LOCK.UPDATE });
    position = await getInvoicePaymentPosition(invoice, tenantId, transaction);
    await invoice.update({ paymentStatus: position.paymentStatus }, { transaction });
  } else if (payment.studentId) position = await calculateStudentBalance(payment.studentId, tenantId, transaction);
  if (auditContext) await recordAuditEvent({ action: 'PAYMENT_REVERSED', entityType: 'Payment', entityId: payment.id, description: 'Payment reversed.', beforeData: before, afterData: safePayment(payment), metadata: { reason: reason ? String(reason).slice(0, 500) : null, amount: before.amount }, context: auditContext, transaction });
  return { payment: safePayment(payment), position };
});

export const getClientPaymentSummary = async (clientId, tenantId) => {
  assertTenantId(tenantId);
  const client = await tenantFind(Client, clientId, tenantId);
  if (!client) throw serviceError('Client not found.', 404);
  const [invoices, paymentCount] = await Promise.all([
    tenantFindAll(Invoice, tenantId, { where: { clientId } }),
    Payment.count({ where: { clientId, tenantId } }),
  ]);
  const positions = await Promise.all(invoices.map((invoice) => getInvoicePaymentPosition(invoice, tenantId)));
  return {
    clientId: client.id,
    billedAmount: money(invoices.reduce((sum, invoice) => sum + toNumber(invoice.amount), 0)),
    collectedAmount: money(positions.reduce((sum, item) => sum + item.paidAmount, 0)),
    outstandingAmount: money(positions.reduce((sum, item) => sum + item.balanceDue, 0)),
    invoiceCount: invoices.length,
    paidInvoiceCount: positions.filter((item) => item.paymentStatus === 'Paid').length,
    unpaidInvoiceCount: positions.filter((item) => ['Unpaid', 'Pending', 'Partial'].includes(item.paymentStatus)).length,
    overdueInvoiceCount: positions.filter((item) => item.paymentStatus === 'Overdue').length,
    paymentCount,
  };
};

const clientSummaryFromSnapshot = (client, invoices, payments) => {
  const linked = invoices.filter((invoice) => Number(invoice.clientId) === Number(client.id));
  const snapshot = { invoices: linked, payments };
  const positions = linked.map((invoice) => getSnapshotInvoicePosition(snapshot, invoice));
  return {
    clientId: client.id,
    billedAmount: money(linked.reduce((sum, invoice) => sum + toNumber(invoice.amount), 0)),
    collectedAmount: money(positions.reduce((sum, item) => sum + item.paidAmount, 0)),
    outstandingAmount: money(positions.reduce((sum, item) => sum + item.balanceDue, 0)),
    invoiceCount: linked.length,
    paidInvoiceCount: positions.filter((item) => item.status === 'paid').length,
    unpaidInvoiceCount: positions.filter((item) => ['unpaid', 'pending', 'partial'].includes(item.status)).length,
    overdueInvoiceCount: positions.filter((item) => item.status === 'overdue').length,
    paymentCount: payments.filter((payment) => Number(payment.clientId) === Number(client.id)).length,
  };
};

export const getClientPaymentSummaries = async (clients, tenantId) => {
  assertTenantId(tenantId);
  const [invoices, payments] = await Promise.all([tenantFindAll(Invoice, tenantId), tenantFindAll(Payment, tenantId)]);
  return clients.map((client) => clientSummaryFromSnapshot(client, invoices, payments));
};

export const getStudentPaymentSummaries = async (students, tenantId) => {
  assertTenantId(tenantId);
  const [invoices, payments] = await Promise.all([
    tenantFindAll(Invoice, tenantId, { where: { studentId: students.map((student) => student.id) } }),
    tenantFindAll(Payment, tenantId),
  ]);
  return students.map((student) => {
    const directPaid = payments.filter((payment) => payment.status === 'completed' && Number(payment.studentId) === Number(student.id)).reduce((sum, payment) => sum + toNumber(payment.amount), 0);
    const linkedInvoices = invoices.filter((invoice) => Number(invoice.studentId) === Number(student.id));
    const snapshot = { invoices: linkedInvoices, payments };
    const invoicePaid = linkedInvoices.reduce((sum, invoice) => sum + getSnapshotInvoicePosition(snapshot, invoice).paidAmount, 0);
    const paidAmount = money(directPaid + invoicePaid);
    return {
      studentId: student.id,
      totalFee: money(student.fees),
      paidAmount,
      outstandingBalance: money(Math.max(0, toNumber(student.fees) - paidAmount)),
      invoiceCount: linkedInvoices.length,
      paymentCount: payments.filter((payment) => Number(payment.studentId) === Number(student.id)).length,
    };
  });
};
