// controllers/invoiceController.js
// PURPOSE: Full CRUD for Invoice records with validation and centralized error handling.

import Invoice from '../../models/Invoice.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import sequelize from '../../config/db.js';
import { postInvoiceJournal } from '../../services/finance/ledgerService.js';
import { Op } from 'sequelize';
import Client from '../../models/Client.js';
import Student from '../../models/Student.js';
import Payment from '../../models/Payment.js';
import InvoiceItem from '../../models/InvoiceItem.js';
import Contract from '../../models/Contract.js';
import ContractMilestone from '../../models/ContractMilestone.js';
import EntitlementService from '../../services/saas/entitlementService.js';
import '../../models/associations.js';
import { tenantFind, tenantFindAll } from '../../utils/tenantHelpers.js';
import { deriveInvoicePaymentStatus } from '../../services/payments/paymentService.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import { calculateInvoiceItems } from '../../services/invoices/invoiceCalculationService.js';
import { createInvoiceRecord, replaceInvoiceItems } from '../../services/invoices/invoicePersistenceService.js';
import { sendPaidInvoiceToRecipient } from '../../services/invoices/paidInvoiceDeliveryService.js';
import InvoiceSetting from '../../models/InvoiceSetting.js';
const SUPPORTED_CURRENCIES = ['INR', 'USD'];
const INVOICE_STATUSES = ['Draft', 'Sent', 'Cancelled'];

const money = (value) => Math.round((Number(value || 0) + Number.EPSILON) * 100) / 100;
export const invoiceResponse = (record) => {
  const invoice = record.toJSON ? record.toJSON() : record;
  const payments = invoice.payments || [];
  const completed = payments.filter((payment) => payment.status === 'completed');
  const transactionalPaid = money(completed.reduce((sum, payment) => sum + Number(payment.amount || 0), 0));
  const legacyPaid = payments.length === 0 && String(invoice.paymentStatus || '').toLowerCase() === 'paid';
  const paidAmount = legacyPaid ? money(invoice.amount) : transactionalPaid;
  const paymentStatus = legacyPaid ? 'Paid' : deriveInvoicePaymentStatus({ invoice, completedPaidAmount: paidAmount, hasAnyPayment: payments.length > 0 });
  return {
    ...invoice,
    clientName: invoice.clientName || invoice.client?.clientName || invoice.student?.name || null,
    clientCompany: invoice.clientCompany || invoice.client?.company || null,
    clientEmail: invoice.clientEmail || invoice.client?.email || invoice.student?.email || null,
    studentName: invoice.student?.name || (invoice.studentId ? invoice.clientName : null),
    recipientType: invoice.studentId ? 'student' : invoice.clientId ? 'client' : 'unlinked',
    payments: undefined,
    client: undefined,
    student: undefined,
    paidAmount,
    paymentMade: paidAmount,
    balanceDue: money(Math.max(0, Number(invoice.amount || 0) - paidAmount)),
    lastPaymentDate: completed.sort((a, b) => String(b.paymentDate).localeCompare(String(a.paymentDate)))[0]?.paymentDate || null,
    paymentStatus,
    legacyPaid,
    items: [...(invoice.items || [])].sort((a, b) => Number(a.sortOrder || 0) - Number(b.sortOrder || 0) || Number(a.id || 0) - Number(b.id || 0)).map((item) => ({
      ...item,
      qty: item.quantity,
      tax: item.taxRate,
      discount: item.discountRate,
    })),
  };
};

const validateInvoiceMetadata = ({ currency = 'INR', invoiceStatus = 'Sent' }) => {
  const normalizedCurrency = String(currency).toUpperCase();
  if (!SUPPORTED_CURRENCIES.includes(normalizedCurrency)) throw Object.assign(new Error(`Currency must be one of: ${SUPPORTED_CURRENCIES.join(', ')}.`), { statusCode: 400 });
  if (!INVOICE_STATUSES.includes(invoiceStatus)) throw Object.assign(new Error(`Invoice status must be one of: ${INVOICE_STATUSES.join(', ')}.`), { statusCode: 400 });
  return { currency: normalizedCurrency, invoiceStatus };
};

const validateBillingDetails = (values) => {
  const billing = {
    clientName: String(values.clientName || '').trim(),
    clientEmail: String(values.clientEmail || '').trim(),
    clientPhone: String(values.clientPhone || '').trim(),
    clientCompany: String(values.clientCompany || '').trim(),
    clientAddress: String(values.clientAddress || '').trim(),
  };
  const missing = Object.entries(billing).filter(([key, value]) => !value && ['clientName', 'clientEmail'].includes(key)).map(([key]) => key);
  if (missing.length) throw Object.assign(new Error('Bill to name and email are required.'), { statusCode: 400 });
  return billing;
};

const validateClient = async (clientId, tenantId, transaction) => {
  if (clientId === undefined || clientId === null || clientId === '') return null;
  const client = await tenantFind(Client, clientId, tenantId);
  if (!client) {
    const error = new Error('Selected client was not found.');
    error.statusCode = 400;
    throw error;
  }
  return client.id;
};
const validateRecipient = async ({ clientId, studentId }, tenantId, transaction, studentsModuleEnabled = true) => {
  if (clientId && studentId) throw Object.assign(new Error('Select either a client or a student, not both.'), { statusCode: 400 });
  if (studentId) { if (!studentsModuleEnabled) throw Object.assign(new Error('The Students module is disabled for this organization.'), { statusCode: 403, code: 'STUDENTS_MODULE_DISABLED' }); const student = await tenantFind(Student, studentId, tenantId, { transaction }); if (!student) throw Object.assign(new Error('Selected student was not found.'), { statusCode: 400 }); return { clientId: null, studentId: student.id, clientName: student.name, clientEmail: student.email, clientPhone: student.phone || null, clientCompany: student.course || null, recipientType: 'student' }; }
  if (!clientId) throw Object.assign(new Error('Select a customer or student before creating an invoice.'), { statusCode: 400 });
  return { clientId: await validateClient(clientId, tenantId, transaction), studentId: null, recipientType: clientId ? 'client' : 'unlinked' };
};

const validateContractLink = async ({ contractId, milestoneId, clientId, studentId }, tenantId, transaction) => {
  if (!contractId && !milestoneId) return { contractId: contractId || null, milestoneId: milestoneId || null };
  if (studentId) throw Object.assign(new Error('Student invoices cannot be linked to client contracts.'), { statusCode: 400 });
  const contract = contractId ? await tenantFind(Contract, contractId, tenantId) : null;
  if (contractId && !contract) throw Object.assign(new Error('Selected contract was not found.'), { statusCode: 400 });
  if (contract && clientId && Number(contract.clientId || 0) !== Number(clientId)) throw Object.assign(new Error('Selected contract does not belong to this client.'), { statusCode: 400 });
  let milestone = null;
  if (milestoneId) {
    milestone = await tenantFind(ContractMilestone, milestoneId, tenantId);
    if (!milestone) throw Object.assign(new Error('Selected contract milestone was not found.'), { statusCode: 400 });
    if (contractId && Number(milestone.contractId) !== Number(contractId)) throw Object.assign(new Error('Selected milestone does not belong to this contract.'), { statusCode: 400 });
  }
  return { contractId: contract?.id || milestone?.contractId || null, milestoneId: milestone?.id || null };
};

const invoiceCategories = ['BB', 'BC', 'BE'];
const invoiceNumberPattern = /^([^/]+)\/(BB|BC|BE)\/\d{2}-\d{2}\/\d{4}$/;

const normalizeInvoiceCategory = (category = 'BC') => String(category || 'BC').trim().toUpperCase();
const normalizeInvoiceNumber = (invoiceNumber = '') => String(invoiceNumber || '').trim().toUpperCase();

const validateInvoiceNumber = (invoiceNumber, invoiceCategory) => {
  const normalizedNumber = normalizeInvoiceNumber(invoiceNumber);
  const match = normalizedNumber.match(invoiceNumberPattern);
  if (!match) {
    throw Object.assign(new Error('Invoice number must match the tenant prefix and category format.'), { statusCode: 400 });
  }
  if (match[2] !== invoiceCategory) {
    throw Object.assign(new Error('Invoice number category must match the selected invoice category.'), { statusCode: 400 });
  }
  return normalizedNumber;
};

const getFinancialYear = (dateValue = new Date()) => {
  const date = dateValue ? new Date(dateValue) : new Date();
  const year = date.getFullYear();
  const month = date.getMonth() + 1;
  const startYear = month >= 4 ? year : year - 1;
  const endYear = startYear + 1;

  return `${String(startYear).slice(-2)}-${String(endYear).slice(-2)}`;
};

const getNextInvoiceNumber = async (tenantId, category, issueDate, transaction) => {
  const invoiceCategory = invoiceCategories.includes(normalizeInvoiceCategory(category)) ? normalizeInvoiceCategory(category) : 'BC';
  const financialYear = getFinancialYear(issueDate);
  const setting = await InvoiceSetting.findOne({ where: { tenantId }, transaction });
  const tenantPrefix = setting?.prefix || 'DD';
  const prefix = `${tenantPrefix}/${invoiceCategory}/${financialYear}/`;

  const invoices = await Invoice.findAll({
    attributes: ['invoiceNumber'],
    where: {
      tenantId,
      invoiceNumber: {
        [Op.like]: `${prefix}%`,
      },
    },
    transaction,
    lock: transaction ? true : undefined,
  });

  const maxSequence = invoices.reduce((max, invoice) => {
    const sequence = Number(String(invoice.invoiceNumber || '').replace(prefix, ''));
    return Number.isFinite(sequence) ? Math.max(max, sequence) : max;
  }, 0);

  return `${prefix}${String(maxSequence + 1).padStart(4, '0')}`;
};

// @desc  Preview the next invoice number for a category/date
// @route GET /api/invoices/next-number
export const getNextInvoiceNumberPreview = asyncHandler(async (req, res) => {
  const { category = 'BC', issueDate } = req.query;
  const requestedCategory = normalizeInvoiceCategory(category);

  if (!invoiceCategories.includes(requestedCategory)) {
    res.status(400);
    throw new Error('Invalid invoice category.');
  }

  const invoiceNumber = await getNextInvoiceNumber(req.user.tenantId, requestedCategory, issueDate);
  res.status(200).json({ invoiceNumber });
});

const cleanDate = (d) => {
  if (!d || d === 'Invalid date' || String(d).trim() === '') return null;
  const time = new Date(d).getTime();
  return Number.isNaN(time) ? null : d;
};

// @desc  Create a new invoice
// @route POST /api/invoices
export const createInvoice = asyncHandler(async (req, res) => {
  const { invoiceCategory = 'BC', invoiceNumber: requestedInvoiceNumber, issueDate, dueDate, clientId, studentId, items, contractId, milestoneId } = req.body;
  const requestedCategory = normalizeInvoiceCategory(invoiceCategory);
  const resolvedIssueDate = cleanDate(issueDate) || new Date().toISOString().slice(0, 10);
  const resolvedDueDate = cleanDate(dueDate);
  const financials = calculateInvoiceItems(items);
  const metadata = validateInvoiceMetadata({ ...req.body, invoiceStatus: 'Sent' });

  if (!invoiceCategories.includes(requestedCategory)) {
    res.status(400);
    throw new Error('Invalid invoice category.');
  }
  // Due date must be on or after issue date
  if (resolvedIssueDate && resolvedDueDate && new Date(resolvedDueDate) < new Date(resolvedIssueDate)) {
    res.status(400);
    throw new Error('Due date must be on or after the issue date.');
  }

  const invoice = await sequelize.transaction(async (transaction) => {
    const recipient = await validateRecipient({ clientId, studentId }, req.user.tenantId, transaction, req.tenant.studentsModuleEnabled);
    const contractLink = await validateContractLink({ contractId, milestoneId, ...recipient }, req.user.tenantId, transaction);
    const billing = validateBillingDetails({ ...req.body, ...recipient });
    const invoiceNumber = validateInvoiceNumber(normalizeInvoiceNumber(requestedInvoiceNumber) || await getNextInvoiceNumber(req.user.tenantId, requestedCategory, resolvedIssueDate, transaction), requestedCategory);
    const existingInvoiceList = await tenantFindAll(Invoice, req.user.tenantId, { where: { invoiceNumber }, lock: true, transaction });
  const existingInvoice = existingInvoiceList.length ? existingInvoiceList[0] : null;
    if (existingInvoice) throw Object.assign(new Error('An invoice with this invoice number already exists.'), { statusCode: 409 });
    const paymentStatus = deriveInvoicePaymentStatus({
      invoice: { amount: financials.amount, dueDate: resolvedDueDate, paymentStatus: 'Unpaid' },
      completedPaidAmount: 0,
      hasAnyPayment: false,
    });
    const createdInvoice = await createInvoiceRecord({
      ...req.body,
      ...financials,
      ...metadata,
      items: undefined,
      invoiceCategory: requestedCategory,
      invoiceNumber,
      paymentStatus,
      createdBy: req.user?.id || null,
      tenantId: req.user?.tenantId,
      ...recipient,
      ...contractLink,
      ...billing,
      issueDate: resolvedIssueDate,
      dueDate: resolvedDueDate,
    }, financials.items, transaction);
    if (contractLink.milestoneId) await ContractMilestone.update({ status: 'Invoiced' }, { where: { id: contractLink.milestoneId }, transaction });
    await postInvoiceJournal(createdInvoice, transaction);
    
    // Entitlement atomic increment
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('invoices');
    await EntitlementService.incrementUsage(req.user.tenantId, 'invoices', 1, periodStart, periodEnd, transaction);

    await recordAuditEvent({ action: 'INVOICE_CREATED', entityType: 'Invoice', entityId: createdInvoice.id, description: 'Invoice created.', afterData: createdInvoice, context: auditContextFromRequest(req), transaction });
    return createdInvoice;
  });
  const completeInvoice = await tenantFind(Invoice, invoice.id, req.user.tenantId);
  if (!completeInvoice) {
    res.status(404);
    throw new Error('Invoice not found after creation.');
  }
  await completeInvoice.reload({ include: [{ model: InvoiceItem, as: 'items' }] });
  const responseInvoice = invoiceResponse(completeInvoice);
  if (req.entitlementWarning) {
    responseInvoice.warning = req.entitlementWarning;
  }
  if (responseInvoice.paymentStatus === 'Paid') responseInvoice.paidInvoiceEmail = await sendPaidInvoiceToRecipient(invoice.id, auditContextFromRequest(req));
  res.status(201).json(responseInvoice);
});

// @desc  Get all invoices
// @route GET /api/invoices
export const getInvoices = asyncHandler(async (req, res) => {
  const invoices = await tenantFindAll(Invoice, req.user.tenantId, { include: [{ model: Client, as: 'client', attributes: ['id', 'clientName', 'company', 'email'], required: false }, { model: Student, as: 'student', attributes: ['id', 'name', 'email', 'phone', 'course', 'status'], required: false }, { model: Contract, as: 'contract', attributes: ['id', 'contractNumber', 'title'], required: false }, { model: ContractMilestone, as: 'milestone', attributes: ['id', 'title', 'amount', 'status'], required: false }, { model: Payment, as: 'payments', attributes: ['id', 'amount', 'paymentDate', 'status'], required: false }, { model: InvoiceItem, as: 'items', required: false }] });
  res.status(200).json(invoices.map(invoiceResponse));
});

// @desc  Get single invoice by ID
// @route GET /api/invoices/:id
export const getInvoiceById = asyncHandler(async (req, res) => {
  const invoice = await tenantFind(Invoice, req.params.id, req.user.tenantId);
  if (!invoice) {
    res.status(404);
    throw new Error('Invoice not found.');
  }
  await invoice.reload({ include: [{ model: Client, as: 'client', attributes: ['id', 'clientName', 'company', 'email'], required: false }, { model: Student, as: 'student', attributes: ['id', 'name', 'email', 'phone', 'course', 'status'], required: false }, { model: Contract, as: 'contract', attributes: ['id', 'contractNumber', 'title'], required: false }, { model: ContractMilestone, as: 'milestone', attributes: ['id', 'title', 'amount', 'status'], required: false }, { model: Payment, as: 'payments', attributes: ['id', 'amount', 'paymentDate', 'status'], required: false }, { model: InvoiceItem, as: 'items', required: false }] });
  if (!invoice) {
    res.status(404);
    throw new Error('Invoice not found.');
  }
  res.status(200).json(invoiceResponse(invoice));
});

// @desc  Update an invoice
// @route PUT /api/invoices/:id
export const updateInvoice = asyncHandler(async (req, res) => {
  const { issueDate, dueDate, invoiceNumber, clientId, studentId, items } = req.body;

  const invoice = await tenantFind(Invoice, req.params.id, req.user.tenantId);
  if (!invoice) {
    res.status(404);
    throw new Error('Invoice not found.');
  }
  if (!invoice) {
    res.status(404);
    throw new Error('Invoice not found.');
  }

  const financials = items === undefined ? null : calculateInvoiceItems(items);
  const metadata = validateInvoiceMetadata({ currency: req.body.currency || invoice.currency || 'INR', invoiceStatus: invoice.invoiceStatus || 'Sent' });

  const resolvedIssueDate = cleanDate(issueDate) || invoice.issueDate;
  const resolvedDueDate = clientId !== undefined || studentId !== undefined ? cleanDate(dueDate) : (cleanDate(dueDate) || invoice.dueDate);
  if (resolvedIssueDate && resolvedDueDate && new Date(resolvedDueDate) < new Date(resolvedIssueDate)) {
    res.status(400);
    throw new Error('Due date must be on or after the issue date.');
  }

  const nextCategory = normalizeInvoiceCategory(req.body.invoiceCategory || invoice.invoiceCategory);
  if (!invoiceCategories.includes(nextCategory)) {
    res.status(400);
    throw new Error('Invalid invoice category.');
  }

  const nextInvoiceNumber = validateInvoiceNumber(invoiceNumber === undefined || invoiceNumber === null ? invoice.invoiceNumber : invoiceNumber, nextCategory);

  // Check if the new invoice number is taken by a different invoice
  if (nextInvoiceNumber && nextInvoiceNumber !== invoice.invoiceNumber) {
    const existingList = await tenantFindAll(Invoice, req.user.tenantId, { where: { invoiceNumber: nextInvoiceNumber } });
    const existing = existingList.length ? existingList[0] : null;
    if (existing) {
      res.status(409);
      throw new Error('An invoice with this invoice number already exists.');
    }
  }

  const recipientChanged = clientId !== undefined || studentId !== undefined;
  const recipient = recipientChanged ? await validateRecipient({ clientId, studentId }, req.user.tenantId, undefined, req.tenant.studentsModuleEnabled) : { clientId: invoice.clientId, studentId: invoice.studentId };
  const contractLink = req.body.contractId !== undefined || req.body.milestoneId !== undefined
    ? await validateContractLink({ contractId: req.body.contractId, milestoneId: req.body.milestoneId, ...recipient }, req.user.tenantId)
    : { contractId: invoice.contractId, milestoneId: invoice.milestoneId };
  const billing = validateBillingDetails({ ...invoice.toJSON(), ...req.body, ...recipient });
  const resolvedClientId = recipient.clientId;
  const previousClientId = invoice.clientId;
  const before = invoice.toJSON();
  const paymentCount = await Payment.count({ where: { invoiceId: invoice.id } });
  if (paymentCount > 0 && recipientChanged && (Number(resolvedClientId || 0) !== Number(previousClientId || 0) || Number(recipient.studentId || 0) !== Number(invoice.studentId || 0))) {
    res.status(409);
    throw new Error('An invoice with payment history cannot be reassigned to another recipient.');
  }
  if (financials && paymentCount > 0) {
    const paidAmount = money(await Payment.sum('amount', { where: { invoiceId: invoice.id, status: 'completed' } }) || 0);
    if (Number(financials.amount) < paidAmount) {
      res.status(400);
      throw new Error('Invoice amount cannot be lower than completed payments.');
    }
  }
  const editableFields = {
    description: req.body.description,
    notes: req.body.notes,
    terms: req.body.terms,
    poNumber: req.body.poNumber,
    paymentMethod: req.body.paymentMethod,
    gstType: req.body.gstType,
    clientName: req.body.clientName,
    clientEmail: req.body.clientEmail,
  };
  const nextValues = { ...editableFields, ...metadata, ...(financials || {}), ...recipient, ...contractLink, ...billing, items: undefined, clientId: resolvedClientId, invoiceCategory: nextCategory, invoiceNumber: nextInvoiceNumber, issueDate: resolvedIssueDate, dueDate: resolvedDueDate };
  const completedPaidAmount = money(await Payment.sum('amount', { where: { invoiceId: invoice.id, status: 'completed' } }) || 0);
  nextValues.paymentStatus = deriveInvoicePaymentStatus({ invoice: { ...invoice.toJSON(), ...nextValues }, completedPaidAmount, hasAnyPayment: paymentCount > 0 });
  
  // SECURITY: Prevent mass assignment of tenantId
  delete nextValues.tenantId;

  await sequelize.transaction(async (transaction) => {
    await invoice.update(nextValues, { transaction });
    if (contractLink.milestoneId) await ContractMilestone.update({ status: 'Invoiced' }, { where: { id: contractLink.milestoneId }, transaction });
    if (financials) {
      await replaceInvoiceItems(invoice.id, financials.items, transaction);
    }
    await recordAuditEvent({ action: 'INVOICE_UPDATED', entityType: 'Invoice', entityId: invoice.id, description: 'Invoice updated.', beforeData: before, afterData: invoice, context: auditContextFromRequest(req), transaction });
  });
  const completeInvoice = await tenantFind(Invoice, invoice.id, req.user.tenantId);
  if (!completeInvoice) {
    res.status(404);
    throw new Error('Invoice not found after update.');
  }
  await completeInvoice.reload({ include: [{ model: Student, as: 'student', attributes: ['id', 'name', 'email', 'phone', 'course', 'status'], required: false }, { model: InvoiceItem, as: 'items' }, { model: Payment, as: 'payments', attributes: ['id', 'amount', 'paymentDate', 'status'], required: false }] });
  const responseInvoice = invoiceResponse(completeInvoice);
  const paidInvoiceEmail = responseInvoice.paymentStatus === 'Paid' ? await sendPaidInvoiceToRecipient(invoice.id, auditContextFromRequest(req)) : null;
  res.status(200).json({ message: 'Invoice updated successfully', invoice: responseInvoice, paidInvoiceEmail });
});

// @desc  Delete an invoice
// @route DELETE /api/invoices/:id
export const deleteInvoice = asyncHandler(async (req, res) => {
  const deletionReason = String(req.body?.reason || '').trim();
  if (!deletionReason) {
    res.status(400);
    throw new Error('Deletion reason is required.');
  }
  const invoice = await tenantFind(Invoice, req.params.id, req.user.tenantId);
  if (!invoice) {
    res.status(404);
    throw new Error('Invoice not found.');
  }
  if (await Payment.count({ where: { invoiceId: invoice.id } })) {
    res.status(409);
    throw new Error('Invoices with payment history cannot be deleted. Reverse payments and retain the invoice for audit history.');
  }
  await sequelize.transaction(async (transaction) => {
    await invoice.destroy({ transaction });
    await recordAuditEvent({ action: 'INVOICE_DELETED', entityType: 'Invoice', entityId: invoice.id, description: 'Invoice without payment history deleted.', beforeData: invoice, metadata: { deletionReason }, context: auditContextFromRequest(req), transaction });
  });
  res.status(200).json({ message: 'Invoice deleted successfully' });
});
