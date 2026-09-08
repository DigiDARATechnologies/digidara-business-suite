import api from '../../../services/api';

export const generateAiReport = async (period) => {
  const response = await api.post('/ai-insights/report', period, { timeout: 45000 });
  return response.data;
};
