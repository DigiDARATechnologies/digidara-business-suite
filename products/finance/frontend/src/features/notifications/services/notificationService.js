import api from '../../../services/api';
export const getNotifications = async (limit = 20) => (await api.get('/notifications', { params: { limit } })).data;
export const getUnreadCount = async () => (await api.get('/notifications/unread-count')).data;
export const markNotificationRead = async (id) => (await api.patch(`/notifications/${id}/read`)).data;
export const markAllNotificationsRead = async () => (await api.patch('/notifications/read-all')).data;
