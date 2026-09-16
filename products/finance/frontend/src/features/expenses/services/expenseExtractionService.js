import api from '../../../services/api';
export const uploadExpenseDocument = async (file) => (await api.post('/expense-extractions/upload', file, { headers: { 'Content-Type': file.type || 'application/octet-stream', 'X-File-Name': encodeURIComponent(file.name) }, timeout: 35000 })).data;
export const getExpenseExtractions = async (status) => (await api.get('/expense-extractions', { params: status ? { status } : {} })).data;
export const updateExpenseExtraction = async (id, data) => (await api.patch(`/expense-extractions/${id}`, data)).data;
export const reprocessExpenseExtraction = async (id) => (await api.post(`/expense-extractions/${id}/reprocess`, {}, { timeout: 35000 })).data;
export const approveExpenseExtraction = async (id) => (await api.post(`/expense-extractions/${id}/approve`)).data;
export const rejectExpenseExtraction = async (id, reason) => (await api.post(`/expense-extractions/${id}/reject`, { reason })).data;
export const getExpenseDocumentBlob = async (id) => (await api.get(`/expense-extractions/documents/${id}/file`, { responseType: 'blob' })).data;
