import asyncHandler from '../../middleware/asyncHandler.js';
import { auditContextFromRequest } from '../../services/audit/auditService.js';
import {
  getPaymentRemindersHistory,
  getPaymentReminderStats,
} from '../../services/payments/paymentReminderService.js';
import { runInvoiceCollectionAgent } from '../../services/payments/invoiceCollectionService.js';

/**
 * GET /api/payment-reminders
 * List sent reminder history with optional query filters: ?limit=50&tier=firm&status=sent
 */
export const listPaymentReminders = asyncHandler(async (req, res) => {
  const limit = Math.min(100, Math.max(1, Number(req.query.limit || 50)));
  const { tier, status } = req.query;

  const [reminders, stats] = await Promise.all([
    getPaymentRemindersHistory({ limit, tier, status, tenantId: req.user.tenantId }),
    getPaymentReminderStats({ tenantId: req.user.tenantId }),
  ]);

  return res.status(200).json({ reminders, stats });
});

/**
 * POST /api/payment-reminders/trigger
 * Manually trigger the Payment Reminder Agent now (staff / admin button).
 */
export const triggerReminders = asyncHandler(async (req, res) => {
  const auditContext = auditContextFromRequest(req);
  const summary = await runInvoiceCollectionAgent('human', auditContext, { tenantId: req.user.tenantId });

  return res.status(200).json({
    message: `Payment reminder agent execution complete. Provider accepted: ${summary.sentCount}, Failed: ${summary.failedCount}, Skipped: ${summary.skippedCount}.`,
    summary,
  });
});

/**
 * GET /api/payment-reminders/stats
 * Get reminder metrics by tier and status
 */
export const getReminderStatsHandler = asyncHandler(async (req, res) => {
  const stats = await getPaymentReminderStats({ tenantId: req.user.tenantId });
  return res.status(200).json({ stats });
});
