import api from '../../../services/api';

export const getInvoicePayments = async (invoiceId) => (await api.get(`/payments/invoice/${invoiceId}`)).data;
const paymentHeaders = (idempotencyKey) => ({ headers: { 'Idempotency-Key': idempotencyKey } });
export const recordInvoicePayment = async (invoiceId, payload, idempotencyKey) => (await api.post(`/payments/invoice/${invoiceId}`, payload, paymentHeaders(idempotencyKey))).data;
export const getStudentPayments = async (studentId) => (await api.get(`/payments/student/${studentId}`)).data;
export const getStudentPaymentActivity = async () => (await api.get('/payments/student-activity')).data.payments;
export const recordStudentPayment = async (studentId, payload, idempotencyKey) => (await api.post(`/payments/student/${studentId}`, payload, paymentHeaders(idempotencyKey))).data;
export const getClientPayments = async (clientId) => (await api.get(`/payments/client/${clientId}`)).data;
export const recordClientPayment = async (clientId, payload, idempotencyKey) => (await api.post(`/payments/client/${clientId}`, payload, paymentHeaders(idempotencyKey))).data;
export const reversePayment = async (paymentId, reason) => (await api.post(`/payments/${paymentId}/reverse`, { reason })).data;
