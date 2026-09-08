import api from '../../../services/api';

export const getDashboardAiInsights = async () => {
  const response = await api.get('/ai-insights/dashboard', { timeout: 30000 });
  return response.data;
};

const getModuleInsights = async (module) => {
  const response = await api.get(`/ai-insights/${module}`, { timeout: 30000 });
  return response.data;
};

export const getInvoiceAiInsights = () => getModuleInsights('invoices');
export const getExpenseAiInsights = () => getModuleInsights('expenses');
export const getClientAiInsights = () => getModuleInsights('clients');
export const getCashPositionInsights = () => getModuleInsights('cash-position');
export const getFinanceDecision = () => getModuleInsights('decision');
