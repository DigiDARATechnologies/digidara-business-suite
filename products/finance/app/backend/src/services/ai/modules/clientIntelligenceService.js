import { getSnapshotInvoicePosition, loadFinanceSnapshot, toNumber } from '../../finance/financeDataService.js';
import { paymentDataConfidence } from '../core/confidenceService.js';

export const getClientIntelligence = async (snapshot) => {
  const loaded = snapshot || await loadFinanceSnapshot();
  const clients = (loaded.clients || []).map((client) => {
    const invoices = loaded.invoices.filter((invoice) => Number(invoice.clientId) === Number(client.id));
    const positions = invoices.map((invoice) => getSnapshotInvoicePosition(loaded, invoice));
    const billedAmount = invoices.reduce((sum, invoice) => sum + toNumber(invoice.amount), 0);
    const collectedAmount = positions.reduce((sum, item) => sum + item.paidAmount, 0);
    const outstandingAmount = positions.reduce((sum, item) => sum + item.balanceDue, 0);
    const overdueInvoiceCount = positions.filter((item) => item.status === 'overdue').length;
    const unpaidInvoiceCount = positions.filter((item) => ['unpaid', 'partial', 'pending'].includes(item.status)).length;
    const classification = overdueInvoiceCount > 0 ? 'Collection Priority' : outstandingAmount > 0 ? 'Attention Required' : 'Healthy';
    return { id: client.id, clientName: client.clientName, company: client.company || null, recordedProjectAmount: toNumber(client.amount), classification, billedAmount, collectedAmount, outstandingAmount, invoiceCount: invoices.length, paidInvoiceCount: positions.filter((item) => item.status === 'paid').length, unpaidInvoiceCount, overdueInvoiceCount, explanation: invoices.length ? 'Classification uses linked invoice balances and due-date status only.' : 'No linked invoices are available for this client.' };
  });
  const classified = clients.filter((client) => client.invoiceCount > 0);

  return {
    summary: {
      clientCount: clients.length,
      classifiedClientCount: classified.length,
      highestOutstandingClient: [...classified].sort((a, b) => b.outstandingAmount - a.outstandingAmount)[0] || null,
    },
    clients,
    confidence: paymentDataConfidence(loaded),
    dataLimitations: [
      ...(loaded.invoices.some((invoice) => !invoice.clientId) ? ['Some legacy invoices have no clientId and are excluded from client attribution.'] : []),
      'Client payment reliability is not predicted; more dated payment history is required.',
    ],
    source: 'live_database',
    generatedAt: new Date().toISOString(),
  };
};
