import { getSnapshotInvoicePosition, loadFinanceSnapshot, toDateKey, toNumber } from '../../finance/financeDataService.js';
import { paymentDataConfidence } from '../core/confidenceService.js';

const OUTSTANDING = new Set(['unpaid', 'partial', 'pending', 'overdue']);
const round = (value) => Math.round((Number(value) + Number.EPSILON) * 100) / 100;
const dayDifference = (from, to) => Math.ceil((new Date(`${to}T00:00:00Z`) - new Date(`${from}T00:00:00Z`)) / 86400000);

const publicInvoice = (invoice, position, client, today, outstandingTotal, averageOutstanding) => {
  const status = position.status;
  const amount = position.balanceDue;
  const dueDate = toDateKey(invoice.dueDate);
  const daysUntilDue = dueDate ? dayDifference(today, dueDate) : null;
  const daysOverdue = daysUntilDue !== null && daysUntilDue < 0 ? Math.abs(daysUntilDue) : 0;
  const overdue = status === 'overdue' || (OUTSTANDING.has(status) && daysOverdue > 0);
  const concentrationShare = outstandingTotal > 0 ? round((amount / outstandingTotal) * 100) : 0;
  const highValue = amount > 0 && (concentrationShare >= 25 || (averageOutstanding > 0 && amount >= averageOutstanding * 1.5));
  const approachingDue = !overdue && daysUntilDue !== null && daysUntilDue >= 0 && daysUntilDue <= 7;
  const priority = overdue || (highValue && (daysUntilDue === null || daysUntilDue <= 14))
    ? 'HIGH'
    : approachingDue || highValue
      ? 'MEDIUM'
      : 'LOW';
  const reason = overdue
    ? `This invoice is ${daysOverdue || 'already'} day${daysOverdue === 1 ? '' : 's'} overdue and remains outstanding.`
    : highValue
      ? `This invoice represents ${concentrationShare}% of current outstanding value.`
      : approachingDue
        ? `This invoice is due in ${daysUntilDue} day${daysUntilDue === 1 ? '' : 's'}.`
        : 'This invoice remains outstanding but has no immediate verified due-date trigger.';

  return {
    id: invoice.id,
    invoiceNumber: invoice.invoiceNumber,
    client: client ? { id: client.id, name: client.clientName, company: client.company || null } : null,
    invoiceAmount: toNumber(invoice.amount),
    amount: round(amount),
    paidAmount: position.paidAmount,
    balanceDue: position.balanceDue,
    lastPaymentDate: position.completed.sort((a, b) => String(b.paymentDate).localeCompare(String(a.paymentDate)))[0]?.paymentDate || null,
    legacyPaid: position.legacyPaid,
    status,
    dueDate: dueDate || null,
    daysUntilDue,
    daysOverdue,
    priority,
    highValue,
    approachingDue,
    concentrationShare,
    whyHighlighted: reason,
    suggestedAction: priority === 'LOW'
      ? 'Monitor the due date and keep the invoice status current.'
      : 'Review the invoice and confirm the expected payment date with the client.',
    explainability: {
      dataUsed: ['payment status', 'invoice amount', 'due date', 'current outstanding value'],
      logic: overdue ? 'Outstanding and past due date → HIGH.' : highValue ? 'Material share of outstanding value → elevated priority.' : approachingDue ? 'Due within seven days → MEDIUM.' : 'Outstanding with sufficient time → LOW.',
      limitations: position.legacyPaid ? ['This invoice uses legacy Paid status because no transaction rows exist.'] : [],
    },
  };
};

export const getInvoiceIntelligence = async (snapshot, { asOfDate = new Date() } = {}) => {
  const loaded = snapshot || await loadFinanceSnapshot();
  const today = toDateKey(asOfDate);
  const positions = new Map(loaded.invoices.map((invoice) => [invoice.id, getSnapshotInvoicePosition(loaded, invoice, asOfDate)]));
  const outstanding = loaded.invoices.filter((invoice) => OUTSTANDING.has(positions.get(invoice.id).status));
  const totalOutstanding = round(outstanding.reduce((sum, invoice) => sum + positions.get(invoice.id).balanceDue, 0));
  const averageOutstanding = outstanding.length ? totalOutstanding / outstanding.length : 0;
  const prioritizedInvoices = outstanding
    .map((invoice) => publicInvoice(invoice, positions.get(invoice.id), loaded.clients.find((client) => Number(client.id) === Number(invoice.clientId)), today, totalOutstanding, averageOutstanding))
    .sort((a, b) => ({ HIGH: 0, MEDIUM: 1, LOW: 2 }[a.priority] - ({ HIGH: 0, MEDIUM: 1, LOW: 2 }[b.priority]) || b.amount - a.amount));
  const nonCancelled = loaded.invoices.filter((invoice) => positions.get(invoice.id).status !== 'cancelled');
  const billed = nonCancelled.reduce((sum, invoice) => sum + toNumber(invoice.amount), 0);
  const collected = loaded.invoices.reduce((sum, invoice) => sum + positions.get(invoice.id).paidAmount, 0);

  return {
    summary: {
      totalOutstanding,
      outstandingInvoiceCount: outstanding.length,
      unpaidInvoiceCount: outstanding.filter((invoice) => positions.get(invoice.id).status === 'unpaid').length,
      partialInvoiceCount: outstanding.filter((invoice) => positions.get(invoice.id).status === 'partial').length,
      pendingInvoiceCount: outstanding.filter((invoice) => positions.get(invoice.id).status === 'pending').length,
      overdueInvoiceCount: prioritizedInvoices.filter((invoice) => invoice.daysOverdue > 0 || invoice.status === 'overdue').length,
      highValueOutstandingCount: prioritizedInvoices.filter((invoice) => invoice.highValue).length,
      approachingDueCount: prioritizedInvoices.filter((invoice) => invoice.approachingDue).length,
      immediateFollowUpCount: prioritizedInvoices.filter((invoice) => invoice.priority === 'HIGH').length,
      collectionEfficiency: billed > 0 ? round((collected / billed) * 100) : 0,
      largestOutstandingShare: prioritizedInvoices[0]?.concentrationShare || 0,
    },
    priorityInvoices: prioritizedInvoices.slice(0, 8),
    confidence: paymentDataConfidence(loaded),
    dataLimitations: [
      ...(loaded.invoices.some((invoice) => !invoice.clientId) ? ['Some legacy invoices are not linked to a client.'] : []),
      ...(loaded.invoices.some((invoice) => positions.get(invoice.id).legacyPaid) ? ['Some Paid invoices use legacy status because no Payment transaction exists.'] : []),
      'Predictive payment reliability is not calculated.',
    ],
    source: 'live_database',
    generatedAt: new Date().toISOString(),
  };
};
