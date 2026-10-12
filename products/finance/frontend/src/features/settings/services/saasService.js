import api from '../../../services/api';

export const getSubscription = async () => {
  const response = await api.get('/saas/subscription');
  return response.data;
};

export const getSummary = async () => {
  const response = await api.get('/saas/entitlements/summary');
  return response.data;
};

export const getPlans = async () => {
  const response = await api.get('/saas/plans');
  return response.data;
};

export const startCheckout = async (planId) => {
  const response = await api.post('/billing/checkout', { planId });
  return response.data;
};
