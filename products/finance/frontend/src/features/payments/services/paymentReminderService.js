import api from '../../../services/api';

/**
 * Payment Reminder API Service
 */

/** Get sent reminder history & statistics */
export const getPaymentReminders = async (params = {}) => {
  const response = await api.get('/payment-reminders', { params });
  return response.data;
};

/** Manually trigger the Payment Reminder Agent to check overdue invoices now */
export const triggerRemindersNow = async () => {
  const response = await api.post('/payment-reminders/trigger');
  return response.data;
};

/** Get reminder statistics breakdown */
export const getReminderStats = async () => {
  const response = await api.get('/payment-reminders/stats');
  return response.data;
};
