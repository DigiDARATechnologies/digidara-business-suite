import api from '../../../services/api';

export const getCompanyProfile = async () => {
  const response = await api.get('/settings/company-profile');
  return response.data;
};

export const updateCompanyProfile = async (profileData) => {
  const response = await api.put('/settings/company-profile', profileData);
  return response.data;
};

export const getInvoiceSettings = async () => {
  const response = await api.get('/settings/invoice-settings');
  return response.data;
};

export const updateInvoiceSettings = async (settingsData) => {
  const response = await api.put('/settings/invoice-settings', settingsData);
  return response.data;
};

