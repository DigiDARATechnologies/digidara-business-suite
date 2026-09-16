import Student from '../../models/Student.js';
import Client from '../../models/Client.js';
import Invoice from '../../models/Invoice.js';
import Expense from '../../models/Expense.js';
import Payment from '../../models/Payment.js';
import '../../models/associations.js';

export const normalizePaymentStatus = (value) => {
  const status = String(value || '').trim().toLowerCase();
  if (['paid', 'partial', 'unpaid', 'pending', 'overdue', 'draft', 'cancelled'].includes(status)) return status;
  return status || 'unpaid';
};

export const toNumber = (value) => {
  const numeric = Number(value || 0);
  return Number.isFinite(numeric) ? numeric : 0;
};

export const formatINR = (value) => `Rs. ${toNumber(value).toLocaleString('en-IN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})}`;

export const toDateKey = (value = new Date()) => {
  if (!value) return '';
  if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}/.test(value)) return value.slice(0, 10);
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
};

const monthKey = (value) => toDateKey(value).slice(0, 7);
const sumAmounts = (records) => records.reduce((sum, record) => sum + toNumber(record.amount), 0);
const invoiceLifecycle = (invoice) => String(invoice.invoiceStatus || '').trim().toLowerCase();
const isNonCancelledInvoice = (invoice) => invoiceLifecycle(invoice)
  ? invoiceLifecycle(invoice) !== 'cancelled'
  : normalizePaymentStatus(invoice.paymentStatus) !== 'cancelled';
const invoiceRecordDate = (invoice) => invoice.issueDate || invoice.createdAt;
const invoicePayments = (snapshot, invoiceId) => (snapshot.payments || []).filter((payment) => Number(payment.invoiceId) === Number(invoiceId));
const invoicePosition = (snapshot, invoice, asOfDate = new Date()) => {
  const rows = invoicePayments(snapshot, invoice.id);
  const completed = rows.filter((payment) => String(payment.status).toLowerCase() === 'completed');
  const legacyPaid = rows.length === 0 && normalizePaymentStatus(invoice.paymentStatus) === 'paid';
  const paidAmount = legacyPaid ? toNumber(invoice.amount) : sumAmounts(completed);
  const balanceDue = Math.max(0, toNumber(invoice.amount) - paidAmount);
  let status = normalizePaymentStatus(invoice.paymentStatus);
  const lifecycle = invoiceLifecycle(invoice);
  if (lifecycle === 'cancelled' || lifecycle === 'draft') status = lifecycle;
  if (balanceDue <= 0) status = 'paid';
  else if (paidAmount > 0) status = 'partial';
  else if (invoice.dueDate && toDateKey(invoice.dueDate) < toDateKey(asOfDate)) status = 'overdue';
  else if (!['pending', 'overdue', 'draft', 'cancelled'].includes(status)) status = 'unpaid';
  return { paidAmount, balanceDue, status, legacyPaid, completed };
};
export const getSnapshotInvoicePosition = invoicePosition;

let cachedSnapshots = new Map();

export const loadFinanceSnapshot = async (tenantId) => {
  if (!tenantId) throw new Error('[financeDataService] tenantId is required to load a snapshot.');
  
  const [students, clients, invoices, expenses, payments] = await Promise.all([
    Student.findAll({ where: { tenantId }, attributes: ['id', 'name', 'fees', 'status'] }),
    Client.findAll({ where: { tenantId }, attributes: ['id', 'clientName', 'company', 'amount', 'status'] }),
    Invoice.findAll({ where: { tenantId }, attributes: ['id', 'clientId', 'invoiceNumber', 'amount', 'currency', 'issueDate', 'dueDate', 'invoiceStatus', 'paymentStatus', 'createdAt', 'updatedAt'] }),
    Expense.findAll({ where: { tenantId }, attributes: ['id', 'category', 'expenseType', 'amount', 'expenseDate', 'description', 'createdAt'] }),
    Payment.findAll({ where: { tenantId }, attributes: ['id', 'invoiceId', 'studentId', 'clientId', 'paymentType', 'amount', 'paymentDate', 'paymentMethod', 'status', 'createdAt'] }),
  ]);

  const snapshot = { students, clients, invoices, expenses, payments, loadedAt: new Date() };
  cachedSnapshots.set(tenantId, snapshot);
  return snapshot;
};

const getSnapshot = async (snapshot, tenantId) => {
  if (snapshot) return snapshot;
  if (!tenantId) throw new Error('[financeDataService] tenantId is required for getSnapshot.');
  if (cachedSnapshots.has(tenantId)) return cachedSnapshots.get(tenantId);
  return loadFinanceSnapshot(tenantId);
};

export const getTodayRevenue = async (snapshot, tenantId) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  const { invoices } = loaded;
  const today = toDateKey();
  const transactional = (loaded.payments || []).filter((payment) => payment.paymentType === 'invoice' && payment.status === 'completed' && toDateKey(payment.paymentDate) === today);
  const legacy = invoices.filter((invoice) => invoicePosition(loaded, invoice).legacyPaid && toDateKey(invoiceRecordDate(invoice)) === today);
  return {
    collectedRevenue: sumAmounts(transactional) + sumAmounts(legacy),
    paidInvoiceCount: new Set([
      ...transactional.filter((payment) => loaded.invoices.some((invoice) => Number(invoice.id) === Number(payment.invoiceId) && invoicePosition(loaded, invoice).status === 'paid')).map((payment) => payment.invoiceId),
      ...legacy.map((invoice) => invoice.id),
    ]).size,
    date: today,
    label: 'Completed invoice payments dated today, plus documented legacy-paid fallback',
  };
};

export const getTotalCollectedRevenue = async (snapshot, tenantId) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  const transactional = (loaded.payments || []).filter((payment) => payment.paymentType === 'invoice' && payment.status === 'completed');
  const legacy = loaded.invoices.filter((invoice) => invoicePosition(loaded, invoice).legacyPaid);
  return {
    collectedRevenue: sumAmounts(transactional) + sumAmounts(legacy),
    paidInvoiceCount: loaded.invoices.filter((invoice) => invoicePosition(loaded, invoice).status === 'paid').length,
    transactionalCollectionCount: transactional.length,
    legacyPaidInvoiceCount: legacy.length,
  };
};

export const getMonthlyRevenue = async (snapshot, tenantId, month = monthKey(new Date())) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  const transactional = (loaded.payments || []).filter((payment) => payment.paymentType === 'invoice' && payment.status === 'completed' && monthKey(payment.paymentDate) === month);
  const legacy = loaded.invoices.filter((invoice) => invoicePosition(loaded, invoice).legacyPaid && monthKey(invoiceRecordDate(invoice)) === month);
  return {
    month,
    collectedRevenue: sumAmounts(transactional) + sumAmounts(legacy),
    paidInvoiceCount: new Set([
      ...transactional.filter((payment) => loaded.invoices.some((invoice) => Number(invoice.id) === Number(payment.invoiceId) && invoicePosition(loaded, invoice).status === 'paid')).map((payment) => payment.invoiceId),
      ...legacy.map((invoice) => invoice.id),
    ]).size,
    transactionalCollectionCount: transactional.length,
    legacyPaidInvoiceCount: legacy.length,
  };
};

export const getTotalExpenses = async (snapshot, tenantId) => {
  const { expenses } = await getSnapshot(snapshot, tenantId);
  return {
    totalExpenses: sumAmounts(expenses),
    expenseCount: expenses.length,
  };
};

export const getTodayExpenses = async (snapshot, tenantId) => {
  const { expenses } = await getSnapshot(snapshot, tenantId);
  const today = toDateKey();
  const todayExpenses = expenses.filter((expense) => toDateKey(expense.expenseDate || expense.createdAt) === today);
  return {
    date: today,
    totalExpenses: sumAmounts(todayExpenses),
    expenseCount: todayExpenses.length,
  };
};

export const getMonthlyExpenses = async (snapshot, tenantId, month = monthKey(new Date())) => {
  const { expenses } = await getSnapshot(snapshot, tenantId);
  const monthExpenses = expenses.filter((expense) => monthKey(expense.expenseDate || expense.createdAt) === month);
  return {
    month,
    totalExpenses: sumAmounts(monthExpenses),
    expenseCount: monthExpenses.length,
  };
};

export const getNetProfit = async (snapshot, tenantId) => {
  const revenue = await getTotalCollectedRevenue(snapshot, tenantId);
  const expenses = await getTotalExpenses(snapshot, tenantId);
  return {
    collectedRevenue: revenue.collectedRevenue,
    totalExpenses: expenses.totalExpenses,
    netProfit: revenue.collectedRevenue - expenses.totalExpenses,
  };
};

export const getInvoiceSummary = async (snapshot, tenantId) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  const { invoices } = loaded;
  const byStatus = invoices.reduce((acc, invoice) => {
    const status = invoicePosition(loaded, invoice).status;
    acc[status] = (acc[status] || 0) + 1;
    return acc;
  }, {});
  const unpaidStatuses = new Set(['unpaid', 'partial', 'pending', 'overdue']);
  const unpaidInvoices = invoices.filter((invoice) => unpaidStatuses.has(invoicePosition(loaded, invoice).status));
  const nonCancelledInvoices = invoices.filter(isNonCancelledInvoice);

  return {
    invoiceCount: invoices.length,
    paidInvoiceCount: byStatus.paid || 0,
    unpaidInvoiceCount: byStatus.unpaid || 0,
    pendingInvoiceCount: byStatus.pending || 0,
    partialInvoiceCount: byStatus.partial || 0,
    overdueInvoiceCount: byStatus.overdue || 0,
    draftInvoiceCount: byStatus.draft || 0,
    cancelledInvoiceCount: byStatus.cancelled || 0,
    totalBilledAmount: sumAmounts(nonCancelledInvoices),
    outstandingAmount: unpaidInvoices.reduce((sum, invoice) => sum + invoicePosition(loaded, invoice).balanceDue, 0),
    statusCounts: byStatus,
  };
};

export const getUnpaidInvoices = async (snapshot, tenantId) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  return loaded.invoices.filter((invoice) => ['unpaid', 'partial'].includes(invoicePosition(loaded, invoice).status));
};

export const getOverdueInvoices = async (snapshot, tenantId) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  const { invoices } = loaded;
  const today = toDateKey();
  return invoices.filter((invoice) => {
    const status = invoicePosition(loaded, invoice, today).status;
    return status === 'overdue' || (['unpaid', 'pending'].includes(status) && invoice.dueDate && invoice.dueDate < today);
  });
};

export const getPendingInvoices = async (snapshot, tenantId) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  return loaded.invoices.filter((invoice) => invoicePosition(loaded, invoice).status === 'pending');
};

export const getStudentSummary = async (snapshot, tenantId) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  const { students } = loaded;
  const completedStudentPayments = (loaded.payments || []).filter((payment) => payment.paymentType === 'student_fee' && payment.status === 'completed');
  const totalRecordedFees = students.reduce((sum, student) => sum + toNumber(student.fees), 0);
  const totalStudentPayments = sumAmounts(completedStudentPayments);
  return {
    studentCount: students.length,
    totalRecordedFees,
    totalStudentPayments,
    totalStudentOutstanding: Math.max(0, totalRecordedFees - totalStudentPayments),
    dataLimitations: ['Student due schedules are not stored, so outstanding balances cannot be classified as overdue.'],
  };
};

export const getClientSummary = async (snapshot, tenantId) => {
  const { clients } = await getSnapshot(snapshot, tenantId);
  return {
    clientCount: clients.length,
    totalRecordedClientAmount: clients.reduce((sum, client) => sum + toNumber(client.amount), 0),
    dataLimitations: ['Client.amount remains a project value and is not used for linked invoice/payment analytics.'],
  };
};

export const getTopClients = async (snapshot, tenantId) => {
  const { clients } = await getSnapshot(snapshot, tenantId);
  return clients
    .filter((client) => toNumber(client.amount) > 0)
    .sort((a, b) => toNumber(b.amount) - toNumber(a.amount))
    .slice(0, 5)
    .map((client) => ({
      clientName: client.clientName,
      company: client.company || null,
      recordedAmount: toNumber(client.amount),
    }));
};

export const getUpcomingDueInvoices = async (snapshot, tenantId) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  const { invoices } = loaded;
  const unpaidStatuses = new Set(['unpaid', 'partial', 'pending', 'overdue']);
  return invoices
    .filter((invoice) => unpaidStatuses.has(invoicePosition(loaded, invoice).status))
    .sort((a, b) => String(a.dueDate || '').localeCompare(String(b.dueDate || '')))
    .slice(0, 10)
    .map((invoice) => ({
      invoiceNumber: invoice.invoiceNumber,
      amount: invoicePosition(loaded, invoice).balanceDue,
      dueDate: invoice.dueDate || null,
      paymentStatus: invoicePosition(loaded, invoice).status,
    }));
};

export const getTodaySummary = async (snapshot, tenantId) => {
  const revenue = await getTodayRevenue(snapshot, tenantId);
  const expenses = await getTodayExpenses(snapshot, tenantId);
  const invoiceSummary = await getInvoiceSummary(snapshot, tenantId);
  return {
    period: 'today',
    date: revenue.date,
    collectedRevenue: revenue.collectedRevenue,
    totalExpenses: expenses.totalExpenses,
    netProfit: revenue.collectedRevenue - expenses.totalExpenses,
    paidInvoiceCount: revenue.paidInvoiceCount,
    unpaidInvoiceCount: invoiceSummary.unpaidInvoiceCount,
    overdueInvoiceCount: invoiceSummary.overdueInvoiceCount,
    outstandingAmount: invoiceSummary.outstandingAmount,
    label: revenue.label,
  };
};

export const getFinanceOverview = async (snapshot, tenantId) => {
  const loaded = await getSnapshot(snapshot, tenantId);
  const [revenue, expenses, invoiceSummary, studentSummary, clientSummary, topClients, upcomingDueInvoices] = await Promise.all([
    getTotalCollectedRevenue(loaded, tenantId),
    getTotalExpenses(loaded, tenantId),
    getInvoiceSummary(loaded, tenantId),
    getStudentSummary(loaded, tenantId),
    getClientSummary(loaded, tenantId),
    getTopClients(loaded, tenantId),
    getUpcomingDueInvoices(loaded, tenantId),
  ]);

  return {
    asOfDate: toDateKey(loaded.loadedAt),
    currency: 'INR',
    collectedRevenue: revenue.collectedRevenue,
    totalExpenses: expenses.totalExpenses,
    netProfit: revenue.collectedRevenue - expenses.totalExpenses,
    paidInvoiceCount: revenue.paidInvoiceCount,
    ...invoiceSummary,
    studentCount: studentSummary.studentCount,
    clientCount: clientSummary.clientCount,
    topClients,
    upcomingDueInvoices,
    dataLimitations: [
      ...studentSummary.dataLimitations,
      ...clientSummary.dataLimitations,
      'Completed Payment rows use paymentDate; legacy Paid invoices without Payment rows use issueDate, falling back to createdAt.',
    ],
  };
};
