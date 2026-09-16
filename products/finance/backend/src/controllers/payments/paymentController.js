import asyncHandler from '../../middleware/asyncHandler.js';
import { tenantFind, tenantFindAll } from '../../utils/tenantHelpers.js';
import {
  getClientPaymentSummary,
  getClientPayments,
  getInvoicePaymentPosition,
  getInvoicePayments,
  getStudentPayments,
  calculateStudentBalance,
  recordInvoicePayment,
  recordStudentPayment,
  recordClientPayment,
  reversePayment,
} from '../../services/payments/paymentService.js';
import { auditContextFromRequest } from '../../services/audit/auditService.js';
import Payment from '../../models/Payment.js';
import Student from '../../models/Student.js';
import Invoice from '../../models/Invoice.js';
import '../../models/associations.js';
import { sendPaidInvoiceToRecipient } from '../../services/invoices/paidInvoiceDeliveryService.js';

const idempotencyKey = (req) => {
  const key = String(req.get('Idempotency-Key') || '').trim();
  if (!/^[A-Za-z0-9._:-]{16,128}$/.test(key)) {
    const error = new Error('A valid Idempotency-Key header (16-128 safe characters) is required.');
    error.statusCode = 400;
    throw error;
  }
  return key;
};

export const createInvoicePayment = asyncHandler(async (req, res) => {
  const result = await recordInvoicePayment(req.params.invoiceId, req.user.tenantId, req.body, req.user.id, idempotencyKey(req), auditContextFromRequest(req));
  if (!result.idempotentReplay && result.invoice.paymentStatus === 'Paid') result.paidInvoiceEmail = await sendPaidInvoiceToRecipient(req.params.invoiceId, auditContextFromRequest(req));
  if (req.entitlementWarning) result.warning = req.entitlementWarning;
  return res.status(result.idempotentReplay ? 200 : 201).json(result);
});
export const listInvoicePayments = asyncHandler(async (req, res) =>
  res.status(200).json({
    payments: await getInvoicePayments(req.params.invoiceId, req.user.tenantId),
    position: await getInvoicePaymentPosition(req.params.invoiceId, req.user.tenantId)
  }));
export const createStudentPayment = asyncHandler(async (req, res) => {
  const result = await recordStudentPayment(req.params.studentId, req.user.tenantId, req.body, req.user.id, idempotencyKey(req), auditContextFromRequest(req));
  if (req.entitlementWarning) result.warning = req.entitlementWarning;
  return res.status(result.idempotentReplay ? 200 : 201).json(result);
});
export const listStudentPayments = asyncHandler(async (req, res) =>
  res.status(200).json({
    payments: await getStudentPayments(req.params.studentId, req.user.tenantId),
    position: await calculateStudentBalance(req.params.studentId, req.user.tenantId)
  }));
export const createClientPayment = asyncHandler(async (req, res) => {
  const result = await recordClientPayment(req.params.clientId, req.user.tenantId, req.body, req.user.id, idempotencyKey(req), auditContextFromRequest(req));
  if (req.entitlementWarning) result.warning = req.entitlementWarning;
  return res.status(result.idempotentReplay ? 200 : 201).json(result);
});
export const listClientPayments = asyncHandler(async (req, res) =>
  res.status(200).json({
    payments: await getClientPayments(req.params.clientId, req.user.tenantId),
    summary: await getClientPaymentSummary(req.params.clientId, req.user.tenantId)
  }));
export const reverseRecordedPayment = asyncHandler(async (req, res) => {
  const payment = await tenantFind(Payment, req.params.id, req.user.tenantId);
  if (!payment) {
    res.status(404);
    throw new Error('Payment not found or does not belong to tenant');
  }
  const result = await reversePayment(payment.id, req.user.tenantId, auditContextFromRequest(req), req.body?.reason);
  return res.status(200).json(result);
});
export const listStudentPaymentActivity = asyncHandler(async (req, res) => {
  const tenantId = req.user.tenantId;
  const [payments, paidStudentInvoices] = await Promise.all([
    Payment.findAll({
      where: { tenantId },
      include: [
        { model: Student, as: 'student', attributes: ['id', 'name', 'email', 'course'], required: false },
        { model: Invoice, as: 'invoice', attributes: ['id', 'invoiceNumber', 'studentId'], required: false, include: [{ model: Student, as: 'student', attributes: ['id', 'name', 'email', 'course'], required: false }] },
      ],
      order: [['paymentDate', 'DESC'], ['id', 'DESC']],
      limit: 200,
    }),
    Invoice.findAll({
      where: { paymentStatus: 'Paid', tenantId },
      attributes: ['id', 'invoiceNumber', 'studentId', 'amount', 'issueDate', 'paymentMethod'],
      include: [
        { model: Student, as: 'student', attributes: ['id', 'name', 'email', 'course'], required: true },
        { model: Payment, as: 'payments', attributes: ['id'], required: false },
      ],
    }),
  ]);

  const transactionActivity = payments
    .map((row) => ({
      id: `payment-${row.id}`,
      amount: Number(row.amount),
      paymentDate: row.paymentDate,
      paymentMethod: row.paymentMethod,
      referenceNumber: row.referenceNumber,
      status: row.status,
      source: row.studentId ? 'student_fee' : 'student_invoice',
      invoiceNumber: row.invoice?.invoiceNumber || null,
      student: row.student || row.invoice?.student || null,
    }))
    .filter((row) => row.student);

  const legacyInvoiceActivity = paidStudentInvoices
    .filter((invoice) => invoice.payments.length === 0)
    .map((invoice) => ({
      id: `invoice-${invoice.id}`,
      amount: Number(invoice.amount),
      paymentDate: invoice.issueDate,
      paymentMethod: invoice.paymentMethod || 'Invoice',
      referenceNumber: invoice.invoiceNumber,
      status: 'completed',
      source: 'student_invoice',
      invoiceNumber: invoice.invoiceNumber,
      student: invoice.student,
    }));

  const activity = [...transactionActivity, ...legacyInvoiceActivity]
    .sort((a, b) => String(b.paymentDate).localeCompare(String(a.paymentDate)))
    .slice(0, 100);
  res.json({ payments: activity });
});
