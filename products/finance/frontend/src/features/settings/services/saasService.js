import api from '../../../services/api';

export const getSubscription = async () => {
  const response = await api.get('/saas/subscription');
  return response.data;
};

export const getSummary = async () => {
  const response = await api.get('/saas/entitlements/summary');
  return response.data;
};
