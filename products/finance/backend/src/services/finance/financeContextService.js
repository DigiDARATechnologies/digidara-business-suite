import { detectPeriod, normalizeText } from '../ai/chatbot/chatbotIntentService.js';
import {
  formatINR,
  getClientSummary,
  getFinanceOverview,
  getInvoiceSummary,
  getMonthlyExpenses,
  getMonthlyRevenue,
  getNetProfit,
  getOverdueInvoices,
  getStudentSummary,
  getTodayExpenses,
  getTodayRevenue,
  getTodaySummary,
  getTopClients,
  getTotalCollectedRevenue,
  getTotalExpenses,
  getUpcomingDueInvoices,
  getUnpaidInvoices,
  loadFinanceSnapshot,
  toDateKey,
  toNumber,
  getSnapshotInvoicePosition,
} from './financeDataService.js';
import { getInvoiceIntelligence } from '../ai/modules/invoiceIntelligenceService.js';
import { getExpenseIntelligence } from '../ai/modules/expenseIntelligenceService.js';
import { getClientIntelligence } from '../ai/modules/clientIntelligenceService.js';
import { getCashPosition } from '../ai/modules/cashPositionService.js';
import { getFinanceDecision } from '../ai/modules/financeDecisionService.js';
import { getAiFinanceAnalysis } from '../ai/core/aiResponseService.js';

const publicInvoiceList = (invoices) => invoices.slice(0, 10).map((invoice) => ({
  invoiceNumber: invoice.invoiceNumber,
  amount: toNumber(invoice.amount),
  dueDate: invoice.dueDate || null,
  paymentStatus: String(invoice.paymentStatus || '').trim() || 'Unpaid',
}));

export const buildFinanceContext = async ({ intent, message }, tenantId) => {
  if (!tenantId) throw new Error('[financeContextService] tenantId is required.');
  const snapshot = await loadFinanceSnapshot(tenantId);
  const period = detectPeriod(message);
  const text = normalizeText(message);
  const overview = await getFinanceOverview(snapshot, tenantId);
  let data = { ...overview, period };
  const dataLimitations = [...overview.dataLimitations];

  if (intent === 'finance_summary') {
    data = period === 'today'
      ? { ...await getTodaySummary(snapshot, tenantId), currency: 'INR', dataLimitations }
      : { ...overview, period, dataLimitations };
  }

  if (intent === 'revenue_query') {
    if (period === 'today') data = { ...await getTodayRevenue(snapshot, tenantId), period, currency: 'INR', dataLimitations };
    else if (period === 'current_month') data = { ...await getMonthlyRevenue(snapshot, tenantId), period, currency: 'INR', dataLimitations };
    else data = { ...await getTotalCollectedRevenue(snapshot, tenantId), period, currency: 'INR', dataLimitations };
  }

  if (intent === 'expense_query') {
    if (period === 'today') data = { ...await getTodayExpenses(snapshot, tenantId), period, currency: 'INR', dataLimitations };
    else if (period === 'current_month') data = { ...await getMonthlyExpenses(snapshot, tenantId), period, currency: 'INR', dataLimitations };
    else data = { ...await getTotalExpenses(snapshot, tenantId), period, currency: 'INR', dataLimitations };
  }

  if (intent === 'profit_query') {
    data = { ...await getNetProfit(snapshot, tenantId), period, currency: 'INR', dataLimitations };
  }

  if (intent === 'invoice_query' || intent === 'payment_query') {
    const invoiceSummary = await getInvoiceSummary(snapshot, tenantId);
    data = { ...invoiceSummary, period, currency: 'INR', dataLimitations };
    if (text.includes('overdue')) data.overdueInvoices = publicInvoiceList(await getOverdueInvoices(snapshot, tenantId));
    if (text.includes('unpaid')) data.unpaidInvoices = publicInvoiceList(await getUnpaidInvoices(snapshot, tenantId));
    if (text.includes('follow') || text.includes('due')) data.followUpInvoices = await getUpcomingDueInvoices(snapshot, tenantId);
    const requestedNumber = String(message || '').match(/\bDD[\w/-]*\d\b/i)?.[0];
    if (requestedNumber) {
      const compact = (value) => String(value || '').replace(/[^a-z0-9]/gi, '').toLowerCase();
      const invoice = snapshot.invoices.find((item) => compact(item.invoiceNumber).includes(compact(requestedNumber)));
      if (invoice) data.invoiceDetail = { invoiceNumber: invoice.invoiceNumber, ...getSnapshotInvoicePosition(snapshot, invoice) };
    }
    if (text.includes('partial')) data.partialInvoices = snapshot.invoices.filter((invoice) => getSnapshotInvoicePosition(snapshot, invoice).status === 'partial').slice(0, 10).map((invoice) => ({ invoiceNumber: invoice.invoiceNumber, ...getSnapshotInvoicePosition(snapshot, invoice) }));
  }

  if (intent === 'student_query') {
    data = { ...await getStudentSummary(snapshot, tenantId), period, currency: 'INR' };
  }

  if (intent === 'client_query') {
    const recentClientPayments = (snapshot.payments || []).filter((payment) => payment.paymentType === 'invoice' && payment.status === 'completed' && payment.clientId).sort((a, b) => String(b.paymentDate).localeCompare(String(a.paymentDate))).slice(0, 5).map((payment) => ({ clientName: snapshot.clients.find((client) => Number(client.id) === Number(payment.clientId))?.clientName || 'Linked client', amount: toNumber(payment.amount), paymentDate: payment.paymentDate }));
    data = { ...await getClientSummary(snapshot, tenantId), topClients: await getTopClients(snapshot, tenantId), clientIntelligence: await getClientIntelligence(snapshot), recentClientPayments, period, currency: 'INR' };
  }

  if (intent === 'report_query') {
    data = { ...overview, period, dataLimitations };
  }

  if (intent === 'attention_query' || intent === 'decision_query') {
    data = { decision: await getFinanceDecision(snapshot), period, dataLimitations };
  }

  if (intent === 'invoice_priority_query') {
    data = { ...await getInvoiceIntelligence(snapshot), period };
  }

  if (intent === 'expense_driver_query') {
    data = { ...await getExpenseIntelligence(snapshot), period };
  }

  if (intent === 'cash_position_query') {
    data = { ...await getCashPosition(snapshot), period };
  }

  if (intent === 'business_health_query') {
    const analysis = await getAiFinanceAnalysis({ snapshot, summarizeWithGroq: async () => null });
    data = { metrics: analysis.metrics, businessHealth: analysis.businessHealth, trends: analysis.trends, dataLimitations: analysis.dataLimitations, period };
  }

  if (intent === 'data_quality_query') {
    const [invoiceIntelligence, expenseIntelligence, clientIntelligence] = await Promise.all([
      getInvoiceIntelligence(snapshot), getExpenseIntelligence(snapshot), getClientIntelligence(snapshot),
    ]);
    data = { invoice: { confidence: invoiceIntelligence.confidence, limitations: invoiceIntelligence.dataLimitations }, expense: { confidence: expenseIntelligence.confidence, limitations: expenseIntelligence.dataLimitations }, client: { confidence: clientIntelligence.confidence, limitations: clientIntelligence.dataLimitations }, period };
  }

  return {
    intent,
    source: 'live_database',
    period,
    data: {
      asOfDate: toDateKey(),
      ...data,
    },
  };
};

export const buildFinanceFallbackReply = ({ intent, data }, message = '') => {
  const text = normalizeText(message);

  if (intent === 'finance_summary') {
    return `${data.period === 'today' ? "Today's" : 'Current'} finance summary: collected revenue ${formatINR(data.collectedRevenue)}, expenses ${formatINR(data.totalExpenses)}, net profit ${formatINR(data.netProfit)}, ${data.paidInvoiceCount || 0} paid invoice${(data.paidInvoiceCount || 0) === 1 ? '' : 's'}, and outstanding amount ${formatINR(data.outstandingAmount)}.`;
  }

  if (intent === 'revenue_query') {
    if (text.includes('billed')) {
      return `Total billed amount is ${formatINR(data.totalBilledAmount || 0)} across non-cancelled invoices.`;
    }
    const label = data.period === 'today' ? 'Paid invoices recorded today total' : data.period === 'current_month' ? "This month's collected revenue is" : 'Total collected revenue is';
    return `${label} ${formatINR(data.collectedRevenue)} from ${data.paidInvoiceCount || 0} paid invoice${(data.paidInvoiceCount || 0) === 1 ? '' : 's'}.`;
  }

  if (intent === 'expense_query') {
    const label = data.period === 'today' ? "Today's expenses are" : data.period === 'current_month' ? "This month's expenses are" : 'Total expenses are';
    return `${label} ${formatINR(data.totalExpenses)} across ${data.expenseCount || 0} expense entr${(data.expenseCount || 0) === 1 ? 'y' : 'ies'}.`;
  }

  if (intent === 'profit_query') {
    return `Net profit is ${formatINR(data.netProfit)}, calculated as ${formatINR(data.collectedRevenue)} collected revenue minus ${formatINR(data.totalExpenses)} expenses.`;
  }

  if (intent === 'invoice_query' || intent === 'payment_query') {
    if (data.invoiceDetail) return `${data.invoiceDetail.invoiceNumber} has ${formatINR(data.invoiceDetail.paidAmount)} paid and ${formatINR(data.invoiceDetail.balanceDue)} balance due. Payment status is ${data.invoiceDetail.status}.${data.invoiceDetail.legacyPaid ? ' This uses legacy Paid status because no transaction rows exist.' : ''}`;
    if (text.includes('partial')) return `${data.partialInvoices?.length || 0} invoice${(data.partialInvoices?.length || 0) === 1 ? ' is' : 's are'} partially paid.${data.partialInvoices?.length ? ` Outstanding balance across the listed invoices is ${formatINR(data.partialInvoices.reduce((sum, invoice) => sum + invoice.balanceDue, 0))}.` : ''}`;
    if (text.includes('overdue')) {
      const count = data.overdueInvoices?.length ?? data.overdueInvoiceCount ?? 0;
      return `${count} overdue invoice${count === 1 ? '' : 's'} need attention. Outstanding amount is ${formatINR(data.outstandingAmount || 0)}.`;
    }
    if (text.includes('unpaid')) {
      return `${data.unpaidInvoiceCount || 0} invoice${(data.unpaidInvoiceCount || 0) === 1 ? ' is' : 's are'} unpaid. Outstanding amount is ${formatINR(data.outstandingAmount || 0)}.`;
    }
    if (text.includes('pending')) {
      const pendingCount = data.pendingInvoiceCount || 0;
      const overdueCount = data.overdueInvoiceCount || 0;
      return `${pendingCount} invoice${pendingCount === 1 ? ' is' : 's are'} pending payment. ${overdueCount} overdue invoice${overdueCount === 1 ? ' requires' : 's require'} collection follow-up. Total outstanding amount is ${formatINR(data.outstandingAmount || 0)}.`;
    }
    if (text.includes('outstanding') || text.includes('balance due')) {
      const overdueCount = data.overdueInvoiceCount || 0;
      return `Total outstanding amount is ${formatINR(data.outstandingAmount || 0)} across ${data.invoiceCount || 0} invoice${(data.invoiceCount || 0) === 1 ? '' : 's'}. ${overdueCount} overdue invoice${overdueCount === 1 ? ' requires' : 's require'} follow-up.`;
    }
    if (text.includes('paid')) {
      return `${data.paidInvoiceCount || 0} invoice${(data.paidInvoiceCount || 0) === 1 ? ' is' : 's are'} paid. Collected revenue is ${formatINR(data.collectedRevenue || 0)}.`;
    }
    if (text.includes('follow')) {
      return `${data.followUpInvoices?.length || 0} invoice${(data.followUpInvoices?.length || 0) === 1 ? '' : 's'} need follow-up. Outstanding amount is ${formatINR(data.outstandingAmount || 0)}.`;
    }
    if (text.includes('billed')) {
      return `Total billed amount is ${formatINR(data.totalBilledAmount || 0)} across non-cancelled invoices.`;
    }
    return `There are ${data.invoiceCount || 0} invoices: ${data.paidInvoiceCount || 0} paid, ${data.unpaidInvoiceCount || 0} unpaid, ${data.pendingInvoiceCount || 0} pending, and ${data.overdueInvoiceCount || 0} overdue.`;
  }

  if (intent === 'student_query') {
    return `There are ${data.studentCount || 0} students with ${formatINR(data.totalRecordedFees || 0)} in recorded fees, ${formatINR(data.totalStudentPayments || 0)} completed student payments, and ${formatINR(data.totalStudentOutstanding || 0)} outstanding. Due schedules are unavailable, so outstanding balances are not classified as overdue.`;
  }

  if (intent === 'client_query') {
    if (text.includes('recent')) {
      const recent = data.recentClientPayments?.[0];
      return recent ? `${recent.clientName} made the most recent linked payment of ${formatINR(recent.amount)} on ${toDateKey(recent.paymentDate)}.` : 'No completed client-linked Payment transaction is available.';
    }
    if (text.includes('reliability')) {
      return 'Client payment reliability is not predicted yet because sufficient long-term transaction history is not available.';
    }
    if (text.includes('outstanding')) {
      const top = data.clientIntelligence?.summary?.highestOutstandingClient;
      return top
        ? `${top.clientName} has the highest linked outstanding amount at ${formatINR(top.outstandingAmount)} across ${top.invoiceCount} invoice${top.invoiceCount === 1 ? '' : 's'}.`
        : 'No linked client invoice has an outstanding balance in the current records.';
    }
    const topClient = data.topClients?.[0];
    if (topClient) {
      return `There are ${data.clientCount || 0} clients. The top client by recorded project amount is ${topClient.clientName} with ${formatINR(topClient.recordedAmount)}.`;
    }
    return `There are ${data.clientCount || 0} clients in the system. No client has a recorded project amount yet.`;
  }

  if (intent === 'attention_query' || intent === 'decision_query') {
    const item = data.decision;
    return `${item.title}: ${item.reason} Recommended action: ${item.recommendedAction}`;
  }

  if (intent === 'invoice_priority_query') {
    const items = data.priorityInvoices || [];
    if (!items.length) return 'No outstanding invoices require collection follow-up based on current verified records.';
    const list = items.slice(0, 3).map((item) => `${item.invoiceNumber} (${formatINR(item.amount)}, ${item.priority})`).join('; ');
    return `Follow up in this order: ${list}. ${items[0].whyHighlighted} Historical payment behavior is unavailable.`;
  }

  if (intent === 'expense_driver_query') {
    const category = data.summary?.highestCategory;
    if (!category) return 'No recorded expenses are available to identify a cost driver.';
    const direction = data.summary.expenseGrowth === null ? 'A comparable prior period is unavailable, so expense growth cannot be determined.' : `Current-period expense growth is ${data.summary.expenseGrowth}%.`;
    return `${category.category} is the highest recorded expense category at ${formatINR(category.amount)}, representing ${category.share}% of expenses. ${direction}`;
  }

  if (intent === 'cash_position_query') {
    return `Calculated finance position: ${formatINR(data.collectedRevenue)} collected revenue minus ${formatINR(data.recordedExpenses)} recorded expenses equals ${formatINR(data.currentCalculatedNetPosition)}. Outstanding invoice value is ${formatINR(data.outstandingInvoiceValue)}. This is not a bank balance.`;
  }

  if (intent === 'business_health_query') {
    return `${data.businessHealth.explanation} The calculation uses verified collection, profitability, overdue control, expense control, and available revenue trend data.`;
  }

  if (intent === 'data_quality_query') {
    const limitations = [...new Set([...(data.invoice?.limitations || []), ...(data.expense?.limitations || []), ...(data.client?.limitations || [])])];
    return `Data completeness is ${data.client?.confidence?.level || 'LIMITED'} where client attribution is required. Current invoice and expense totals are verified. Missing information: ${limitations.join(' ')}`;
  }

  return `Current finance snapshot: collected revenue ${formatINR(data.collectedRevenue)}, expenses ${formatINR(data.totalExpenses)}, net profit ${formatINR(data.netProfit)}, and outstanding amount ${formatINR(data.outstandingAmount)}.`;
};
