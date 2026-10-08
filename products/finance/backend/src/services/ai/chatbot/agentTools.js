import {
  getFinanceOverview,
  getInvoiceSummary,
  getUnpaidInvoices,
  getOverdueInvoices,
  getNetProfit,
  getStudentSummary,
  loadFinanceSnapshot,
  getSnapshotInvoicePosition,
} from '../../finance/financeDataService.js';
import { getPaymentRemindersHistory } from '../../payments/paymentReminderService.js';
import { getInvoiceIntelligence } from '../modules/invoiceIntelligenceService.js';
import { getExpenseIntelligence as fetchExpenseIntelligence } from '../modules/expenseIntelligenceService.js';
import { getClientIntelligence as fetchClientIntelligence } from '../modules/clientIntelligenceService.js';
import Project from '../../../models/Project.js';
import Contract from '../../../models/Contract.js';
import Subscription from '../../../models/Subscription.js';
import Payment from '../../../models/Payment.js';
import Client from '../../../models/Client.js';
import Student from '../../../models/Student.js';

export const publicOverdueInvoice = (snapshot, invoice) => {
  const position = getSnapshotInvoicePosition(snapshot, invoice);
  return {
    invoiceNumber: invoice.invoiceNumber,
    amount: position.balanceDue,
    balanceDue: position.balanceDue,
    dueDate: invoice.dueDate,
    clientName: invoice.clientName || invoice.clientCompany,
    paymentStatus: position.status,
  };
};

export const publicPaymentReminder = (reminder) => {
  const value = reminder.toJSON ? reminder.toJSON() : reminder;
  return {
    invoiceNumber: value.invoice?.invoiceNumber || null,
    tier: value.tier,
    daysOverdue: value.daysOverdue,
    status: value.status,
    sentAt: value.sentAt,
  };
};

export const AGENT_TOOLS_SCHEMA = [
  {
    type: "function",
    function: {
      name: "getDashboardMetrics",
      description: "Get the high-level financial overview including collected revenue, total expenses, net profit, and outstanding amounts.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  },
  {
    type: "function",
    function: {
      name: "getInvoiceSummary",
      description: "Get a summary of invoices including counts and amounts for paid, unpaid, pending, and overdue statuses.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  },
  {
    type: "function",
    function: {
      name: "getOverdueInvoices",
      description: "Get a list of overdue invoices that require immediate collection follow-up.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  },
  {
    type: "function",
    function: {
      name: "getExpenseSummary",
      description: "Get an intelligence summary of expenses, including the highest expense category and expense growth trend.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  },
  {
    type: "function",
    function: {
      name: "getClientSummary",
      description: "Get a summary of clients including top clients by outstanding balance and revenue.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  },
  {
    type: "function",
    function: {
      name: "getStudentSummary",
      description: "Get a summary of students including recorded fees, payments, and outstanding balances.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  },
  {
    type: "function",
    function: {
      name: "getProjects",
      description: "Get a list of all active or completed projects for the tenant.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  },
  {
    type: "function",
    function: {
      name: "getContracts",
      description: "Get a list of all contracts for the tenant.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  },
  {
    type: "function",
    function: {
      name: "getSubscriptions",
      description: "Get a list of active subscriptions for the tenant.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  },
  {
    type: "function",
    function: {
      name: "getPaymentReminders",
      description: "Get a list of active payment reminders.",
      parameters: { type: "object", properties: {}, required: [] }
    }
  }
];

export const executeTool = async (name, args, tenantId) => {
  if (!tenantId) throw new Error("Tenant ID is required to execute tools.");
  
  const snapshot = await loadFinanceSnapshot(tenantId);
  
  switch (name) {
    case 'getDashboardMetrics': {
      const overview = await getFinanceOverview(snapshot, tenantId);
      return { success: true, data: overview };
    }
    case 'getInvoiceSummary': {
      const summary = await getInvoiceSummary(snapshot, tenantId);
      return { success: true, data: summary };
    }
    case 'getOverdueInvoices': {
      const invoices = await getOverdueInvoices(snapshot, tenantId);
      const publicInvoices = invoices.map((invoice) => publicOverdueInvoice(snapshot, invoice));
      return { success: true, data: publicInvoices };
    }
    case 'getExpenseSummary': {
      const intel = await fetchExpenseIntelligence(snapshot);
      return { success: true, data: intel };
    }
    case 'getClientSummary': {
      const intel = await fetchClientIntelligence(snapshot);
      return { success: true, data: intel };
    }
    case 'getStudentSummary': {
      const summary = await getStudentSummary(snapshot, tenantId);
      return { success: true, data: summary };
    }
    case 'getProjects': {
      const projects = await Project.findAll({ where: { tenantId }, attributes: ['projectName', 'startDate', 'endDate', 'status', 'budget'], limit: 50 });
      return { success: true, data: projects };
    }
    case 'getContracts': {
      const contracts = await Contract.findAll({ where: { tenantId }, attributes: ['contractNumber', 'title', 'status', 'contractDate', 'effectiveDate', 'endDate', 'totalValue', 'currency'], limit: 50 });
      return { success: true, data: contracts };
    }
    case 'getSubscriptions': {
      const subscriptions = await Subscription.findAll({ where: { tenantId }, attributes: ['name', 'vendor', 'category', 'frequency', 'cost', 'currency', 'nextRenewalDate', 'expiryDate', 'autoRenew', 'status'], limit: 50 });
      return { success: true, data: subscriptions };
    }
    case 'getPaymentReminders': {
      const reminders = await getPaymentRemindersHistory({ tenantId, limit: 50 });
      return {
        success: true,
        data: reminders.map(publicPaymentReminder),
      };
    }
    default:
      return { success: false, error: `Tool ${name} not found or not permitted.` };
  }
};
