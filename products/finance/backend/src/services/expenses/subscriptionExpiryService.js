/**
 * Subscription Expiry Reminder Service
 *
 * Scans for active recurring expense subscriptions that are set to expire
 * or renew within the next 2 days (or today/overdue).
 *
 * Dispatches an email alert to the admin/finance manager and records
 * an audit entry (`SUBSCRIPTION_EXPIRY_REMINDER_SENT`).
 */

import { Op } from 'sequelize';
import Expense from '../../models/Expense.js';
import { sendEmail } from '../email/emailService.js';
import { recordAuditEvent } from '../audit/auditService.js';

const inr = (v) => `Rs. ${Number(v || 0).toLocaleString('en-IN')}`;

const formatDate = (v) => (v ? new Date(v).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : 'Not set');

/**
 * Run Subscription Expiry Agent
 * @param {string} triggeredBy - 'agent' or 'human'
 * @param {object} auditContext
 */
export const runSubscriptionExpiryAgent = async (triggeredBy = 'agent', auditContext = null, options = {}) => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const startOfToday = new Date(today);

  // Expiry window: next 2 days
  const twoDaysFromNow = new Date(today);
  twoDaysFromNow.setDate(twoDaysFromNow.getDate() + 2);
  twoDaysFromNow.setHours(23, 59, 59, 999);

  const whereClause = {
    isSubscription: true,
    expiryDate: {
      [Op.ne]: null,
      [Op.lte]: twoDaysFromNow,
    },
    [Op.or]: [
      { lastExpiryReminderSentAt: null },
      { lastExpiryReminderSentAt: { [Op.lt]: startOfToday } },
    ],
  };

  if (options.tenantId) {
    whereClause.tenantId = options.tenantId;
  }

  // Find candidate subscriptions expiring soon or today
  const candidateExpenses = await Expense.findAll({
    where: whereClause,
  });

  const results = {
    totalEvaluated: candidateExpenses.length,
    sentCount: 0,
    failedCount: 0,
    skippedCount: 0,
    details: [],
  };

  const recipientEmail = String(
    process.env.DEFAULT_ADMIN_EMAIL || process.env.SMTP_FROM_EMAIL || 'billing@digidara.com'
  ).trim();

  for (const expense of candidateExpenses) {
    try {
      const expDate = new Date(expense.expiryDate);
      expDate.setHours(0, 0, 0, 0);

      const daysRemaining = Math.ceil((expDate.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
      const expDateFormatted = formatDate(expense.expiryDate);
      const amtFormatted = inr(expense.amount);

      let headline = `Subscription Renewal Alert: ${daysRemaining > 0 ? `Expires in ${daysRemaining} Days` : daysRemaining === 0 ? 'Expires Today!' : 'Expired!'}`;
      let subject = `Subscription Expiry Notice - ${expense.category} (${expense.description || 'Subscription'})`;

      const html = `
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f4f5f8; margin: 0; padding: 20px; color: #1e293b; }
    .container { max-width: 580px; margin: 0 auto; background: #ffffff; border-radius: 16px; overflow: hidden; border: 1px solid #e2e8f0; }
    .header { background: #6D4AFF; padding: 24px; text-align: center; color: #ffffff; }
    .header h1 { margin: 0; font-size: 20px; font-weight: 800; }
    .header p { margin: 4px 0 0 0; font-size: 12px; color: #e0e7ff; }
    .content { padding: 32px 24px; }
    .badge { display: inline-block; padding: 4px 12px; background-color: #F59E0B; color: #ffffff; border-radius: 20px; font-size: 11px; font-weight: 700; text-transform: uppercase; margin-bottom: 16px; }
    .headline { font-size: 18px; font-weight: 700; margin: 0 0 12px 0; color: #0f172a; }
    .message { font-size: 14px; line-height: 1.6; color: #475569; margin-bottom: 24px; }
    .details-box { background: #f8fafc; border-radius: 12px; border: 1px solid #e2e8f0; padding: 16px; margin-bottom: 24px; }
    .details-row { display: flex; justify-content: space-between; font-size: 13px; margin-bottom: 8px; }
    .details-row:last-child { margin-bottom: 0; }
    .details-label { color: #64748b; font-weight: 500; }
    .details-val { font-weight: 700; color: #0f172a; }
    .footer { background: #f8fafc; padding: 20px; text-align: center; font-size: 12px; color: #94a3b8; border-top: 1px solid #e2e8f0; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>DigiDARA Finance</h1>
      <p>Subscription & Vendor Renewal Alert</p>
    </div>
    <div class="content">
      <span class="badge">${daysRemaining <= 0 ? 'EXPIRED / RENEWAL DUE' : 'RENEWAL DUE SOON'}</span>
      <h2 class="headline">${headline}</h2>
      <p class="message">
        Your subscription for <strong>${expense.category}</strong> (${expense.description || 'Recurring Tool'}) is set to expire on <strong>${expDateFormatted}</strong>.
        Please review and renew this service to avoid disruption to your operations.
      </p>
      
      <div class="details-box">
        <div class="details-row"><span class="details-label">Category</span><span class="details-val">${expense.category}</span></div>
        <div class="details-row"><span class="details-label">Type</span><span class="details-val">${expense.expenseType} Expense</span></div>
        <div class="details-row"><span class="details-label">Cost Amount</span><span class="details-val" style="color:#6D4AFF;">${amtFormatted}</span></div>
        <div class="details-row"><span class="details-label">Expiry / Renewal Date</span><span class="details-val" style="color:#ef4444;">${expDateFormatted}</span></div>
        <div class="details-row"><span class="details-label">Time Remaining</span><span class="details-val">${daysRemaining > 0 ? `${daysRemaining} Days` : 'Due Today / Overdue'}</span></div>
      </div>
    </div>
    <div class="footer">
      &copy; 2026 DigiDARA Finance. Automated subscription alert generated on ${new Date().toLocaleDateString('en-IN')}.
    </div>
  </div>
</body>
</html>
      `;

      let status = 'sent';
      try {
        await sendEmail({
          to: recipientEmail,
          subject,
          text: `Subscription Renewal Alert: ${expense.category} (${expense.description}) for ${amtFormatted} expires on ${expDateFormatted}. Please renew it to prevent disruption.`,
          html,
        });
      } catch (err) {
        status = 'failed';
        console.error(`[SubscriptionExpiryAgent] Email failed for expense #${expense.id}:`, err);
      }

      await expense.update({ lastExpiryReminderSentAt: new Date() });

      if (status === 'sent') {
        results.sentCount++;
        await recordAuditEvent({
          action: 'SUBSCRIPTION_EXPIRY_REMINDER_SENT',
          entityType: 'Expense',
          entityId: expense.id,
          description: `Sent subscription renewal alert for ${expense.category} (${expDateFormatted}).`,
          afterData: expense.toJSON(),
          metadata: { expenseId: expense.id, expiryDate: expense.expiryDate, daysRemaining, recipientEmail, sentBy: triggeredBy },
          context: auditContext || {},
        });
      } else {
        results.failedCount++;
      }

      results.details.push({
        expenseId: expense.id,
        category: expense.category,
        expiryDate: expense.expiryDate,
        daysRemaining,
        status,
      });
    } catch (expErr) {
      console.error(`[SubscriptionExpiryAgent] Error processing expense #${expense.id}:`, expErr);
      results.failedCount++;
    }
  }

  return results;
};

/**
 * Fetch list of subscriptions expiring in the next 7 days for the UI banner
 */
export const getExpiringSubscriptions = async ({ tenantId } = {}) => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const sevenDaysFromNow = new Date(today);
  sevenDaysFromNow.setDate(sevenDaysFromNow.getDate() + 7);
  sevenDaysFromNow.setHours(23, 59, 59, 999);

  const whereClause = {
    isSubscription: true,
    expiryDate: {
      [Op.ne]: null,
      [Op.lte]: sevenDaysFromNow,
    },
  };

  if (tenantId) {
    whereClause.tenantId = tenantId;
  }

  return Expense.findAll({
    where: whereClause,
    order: [['expiryDate', 'ASC']],
  });
};
