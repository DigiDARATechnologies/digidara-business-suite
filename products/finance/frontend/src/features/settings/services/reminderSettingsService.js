import api from '../../../services/api';
export const getReminderSettings = async () => (await api.get('/settings/reminder-configuration')).data;
export const updateReminderSettings = async (settings) => (await api.put('/settings/reminder-configuration', settings)).data;
