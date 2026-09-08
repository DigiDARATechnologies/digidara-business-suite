import api from '../../../services/api';

// Fetch all expenses
export const getExpenses = async () => {
  const response = await api.get('/expenses');
  return response.data;
};

// Create a new expense
export const createExpense = async (expenseData) => {
  const response = await api.post('/expenses', expenseData);
  return response.data;
};

// Update an existing expense
export const updateExpense = async (id, expenseData) => {
  const response = await api.put(`/expenses/${id}`, expenseData);
  return response.data;
};

// Delete an expense
export const deleteExpense = async (id, reason) => {
  const response = await api.delete(`/expenses/${id}`, { data: { reason } });
  return response.data;
};

// Fetch subscriptions expiring soon
export const getExpiringSubscriptions = async () => {
  const response = await api.get('/expenses/expiring-soon');
  return response.data;
};

// Trigger subscription expiry check manually
export const triggerSubscriptionExpiries = async () => {
  const response = await api.post('/expenses/check-expiries');
  return response.data;
};
