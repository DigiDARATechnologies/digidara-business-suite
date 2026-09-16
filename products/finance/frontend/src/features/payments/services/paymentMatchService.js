import api from '../../../services/api';

/**
 * Payment Match API service
 * Communicates with the backend Payment Matching Agent endpoints.
 */

/** Get all payments currently in the "needs review" queue */
export const getNeedsReviewQueue = async () => {
  const response = await api.get('/payment-matches/review');
  return response.data;
};

/** Get the matching result for a specific payment */
export const getMatchForPayment = async (paymentId) => {
  const response = await api.get(`/payment-matches/payment/${paymentId}`);
  return response.data;
};

/**
 * Staff confirms that a specific invoice is the correct match for a payment.
 * @param {number} matchId - ID of the PaymentMatch record
 * @param {number} invoiceId - The invoice the staff selected
 */
export const confirmMatch = async (matchId, invoiceId) => {
  const response = await api.post(`/payment-matches/${matchId}/confirm`, { invoiceId });
  return response.data;
};

/**
 * Staff dismisses a flagged payment — no invoice will be linked.
 * @param {number} matchId - ID of the PaymentMatch record
 */
export const dismissMatch = async (matchId) => {
  const response = await api.post(`/payment-matches/${matchId}/dismiss`);
  return response.data;
};
