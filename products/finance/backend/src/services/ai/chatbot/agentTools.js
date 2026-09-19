import {
  getFinanceOverview,
  getInvoiceSummary,
  getUnpaidInvoices,
  getOverdueInvoices,
  getNetProfit,
  getStudentSummary,
  loadFinanceSnapshot
} from '../../finance/financeDataService.js';
import { getInvoiceIntelligence } from '../modules/invoiceIntelligenceService.js';
import { getExpenseIntelligence as fetchExpenseIntelligence } from '../modules/expenseIntelligenceService.js';
import { getClientIntelligence as fetchClientIntelligence } from '../modules/clientIntelligenceService.js';

export const AGENT_TOOLS_SCHEMA = [
  {
    type: "function",
    function: {
      name: "getDashboardMetrics",
      description: "Get the high-level financial overview including collected revenue, total expenses, net profit, and outstanding amounts.",
      parameters: {
        type: "object",
        properties: {},
        required: [],
      }
    }
  },
  {
    type: "function",
    function: {
      name: "getInvoiceSummary",
      description: "Get a summary of invoices including counts and amounts for paid, unpaid, pending, and overdue statuses.",
      parameters: {
        type: "object",
        properties: {},
        required: [],
      }
    }
  },
  {
    type: "function",
    function: {
      name: "getOverdueInvoices",
      description: "Get a list of overdue invoices that require immediate collection follow-up.",
      parameters: {
        type: "object",
        properties: {},
        required: [],
      }
    }
  },
  {
    type: "function",
    function: {
      name: "getExpenseSummary",
      description: "Get an intelligence summary of expenses, including the highest expense category and expense growth trend.",
      parameters: {
        type: "object",
        properties: {},
        required: [],
      }
    }
  },
  {
    type: "function",
    function: {
      name: "getClientSummary",
      description: "Get a summary of clients including top clients by outstanding balance and revenue.",
      parameters: {
        type: "object",
        properties: {},
        required: [],
      }
    }
  },
  {
    type: "function",
    function: {
      name: "getStudentSummary",
      description: "Get a summary of students including recorded fees, payments, and outstanding balances.",
      parameters: {
        type: "object",
        properties: {},
        required: [],
      }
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
      const publicInvoices = invoices.map(i => ({
        invoiceNumber: i.invoiceNumber,
        amount: i.amount,
        balanceDue: i.balanceDue ?? i.amount,
        dueDate: i.dueDate,
        clientName: i.clientName || i.clientCompany
      }));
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
    default:
      return { success: false, error: `Tool ${name} not found or not permitted.` };
  }
};
