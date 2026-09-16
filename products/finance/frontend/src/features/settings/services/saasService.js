import api from '../../../services/api';

export const getSubscription = async () => {
  const response = await api.get('/api/saas/subscription');
  return response.data;
};

export const getSummary = async () => {
  const response = await api.get('/api/saas/entitlements/summary');
  return response.data;
};
