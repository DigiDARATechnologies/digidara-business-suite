import asyncHandler from '../../middleware/asyncHandler.js';
import { auditContextFromRequest } from '../../services/audit/auditService.js';
import {
  getNeedsReviewQueue,
  getMatchForPayment,
  confirmPaymentMatch,
  dismissPaymentMatch,
} from '../../services/payments/paymentMatchingService.js';

/**
 * GET /api/payment-matches/review
 * Returns all payment match records with status = 'needs_review'.
 */
export const listNeedsReview = asyncHandler(async (req, res) => {
  const queue = await getNeedsReviewQueue(req.user.tenantId);
  return res.status(200).json({ queue, count: queue.length });
});

/**
 * GET /api/payment-matches/payment/:paymentId
 * Returns the matching result (if any) for a specific payment.
 */
export const getPaymentMatchResult = asyncHandler(async (req, res) => {
  const match = await getMatchForPayment(req.params.paymentId, req.user.tenantId);
  if (!match) return res.status(404).json({ message: 'No match record found for this payment.' });
  return res.status(200).json({ match });
});

/**
 * POST /api/payment-matches/:matchId/confirm
 * Body: { invoiceId }
 * Staff confirms the correct invoice for a flagged payment.
 */
export const confirmMatch = asyncHandler(async (req, res) => {
  const { invoiceId } = req.body;
  if (!invoiceId) {
    const error = new Error('invoiceId is required in the request body.');
    error.statusCode = 400;
    throw error;
  }
  const result = await confirmPaymentMatch(
    req.params.matchId,
    invoiceId,
    req.user?.id,
    req.user.tenantId,
    auditContextFromRequest(req),
  );
  return res.status(200).json(result);
});

/**
 * POST /api/payment-matches/:matchId/dismiss
 * Staff dismisses (skips) a flagged payment — no invoice will be linked.
 */
export const dismissMatch = asyncHandler(async (req, res) => {
  const result = await dismissPaymentMatch(
    req.params.matchId,
    req.user?.id,
    req.user.tenantId,
    auditContextFromRequest(req),
  );
  return res.status(200).json({ match: result });
});
