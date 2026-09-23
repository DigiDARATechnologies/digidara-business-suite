/**
 * Payment Reminder Agent Service
 *
 * Scans for overdue invoices daily (or via manual trigger).
 * Evaluates days overdue and assigns escalation tiers:
 *   - 1-7 days: polite
 *   - 8-20 days: firm
 *   - 21+ days: final_notice
 *
 * Rules:
 *   - Max 1 reminder per invoice per day (checks sentAt >= start of today).
 *   - Skips invoices that are fully paid, cancelled, or have balanceDue <= 0.
 *   - Sends email via emailService.
 *   - Logs success/failure to PaymentReminders table and AuditLog.
 *   - Resilient: email failures are logged without crashing the batch loop.
 */

import { Op } from 'sequelize';
import Invoice from '../../models/Invoice.js';
import Client from '../../models/Client.js';
import Student from '../../models/Student.js';
import PaymentReminder from '../../models/PaymentReminder.js';
import { sendEmail } from '../email/emailService.js';
import { recordAuditEvent } from '../audit/auditService.js';
import { getInvoicePaymentPosition } from './paymentService.js';
import '../../models/associations.js';

// --------------------------------------------------------------------------
// Helpers & Escalation Templates
// --------------------------------------------------------------------------

const inr = (v) => `Rs. ${Number(v || 0).toLocaleString('en-IN')}`;

const formatDate = (v) => (v ? new Date(v).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : 'Not set');

/**
 * Determine overdue tier and build template parameters based on days overdue
 */
export const getReminderTier = (daysOverdue, invoiceNumber, amount, dueDate, recipientName, companyProfile) => {
  const companyName = companyProfile?.companyName || 'Finance Team';
  const name = recipientName || 'Valued Customer';
  const amtFormatted = inr(amount);
  const dateFormatted = formatDate(dueDate);

  let tier = 'upcoming';
  let subject = `Upcoming Payment Due Soon - Invoice #${invoiceNumber}`;
  let headline = `Upcoming Payment Reminder`;
  let bodyText = `Hi ${name}, this is a gentle reminder that Invoice #${invoiceNumber} for ${amtFormatted} is due on ${dateFormatted}. Please ensure timely payment. Thank you.`;
  let badgeColor = '#10B981'; // Emerald Green

  if (daysOverdue >= 1 && daysOverdue <= 7) {
    tier = 'polite';
    subject = `Payment Reminder - Invoice #${invoiceNumber}`;
    headline = `Friendly Payment Reminder (${daysOverdue} Days Overdue)`;
    bodyText = `Hi ${name}, this is a friendly reminder that Invoice #${invoiceNumber} for ${amtFormatted} was due on ${dateFormatted}. Please make the payment at your earliest convenience. Thank you.`;
    badgeColor = '#3B82F6'; // Blue
  } else if (daysOverdue > 7 && daysOverdue <= 20) {
    tier = 'firm';
    subject = `Overdue Payment - Invoice #${invoiceNumber}`;
    headline = `Overdue Payment Notice (${daysOverdue} Days Overdue)`;
    bodyText = `Hi ${name}, Invoice #${invoiceNumber} for ${amtFormatted} is now ${daysOverdue} days overdue. Please arrange payment as soon as possible to avoid any disruption to your account.`;
    badgeColor = '#F59E0B'; // Amber
  } else if (daysOverdue > 20) {
    tier = 'final_notice';
    subject = `Final Notice - Invoice #${invoiceNumber} Overdue`;
    headline = `FINAL NOTICE: Overdue Invoice #${invoiceNumber}`;
    bodyText = `Hi ${name}, this is a final notice that Invoice #${invoiceNumber} for ${amtFormatted}, originally due on ${dateFormatted}, remains unpaid after ${daysOverdue} days. Please contact us immediately to resolve this.`;
    badgeColor = '#EF4444'; // Red
  }

  const html = `
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f4f5f8; margin: 0; padding: 20px; color: #1e293b; }
    .container { max-width: 580px; margin: 0 auto; background: #ffffff; border-radius: 16px; overflow: hidden; border: 1px solid #e2e8f0; shadow: 0 4px 12px rgba(0,0,0,0.05); }
    .header { background: #24133F; padding: 24px; text-align: center; color: #ffffff; }
    .header h1 { margin: 0; font-size: 20px; font-weight: 800; tracking: 0.5px; }
    .header p { margin: 4px 0 0 0; font-size: 12px; color: #cbd5e1; font-weight: 500; }
    .content { padding: 32px 24px; }
    .badge { display: inline-block; padding: 4px 12px; background-color: ${badgeColor}; color: #ffffff; border-radius: 20px; font-size: 11px; font-weight: 700; text-transform: uppercase; margin-bottom: 16px; }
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
      <h1>${companyName}</h1>
      <p>Billing & Financial Intelligence</p>
    </div>
    <div class="content">
      <span class="badge">${tier.replace('_', ' ')}</span>
      <h2 class="headline">${headline}</h2>
      <p class="message">${bodyText}</p>
      
      <div class="details-box">
        <div class="details-row"><span class="details-label">Invoice Number</span><span class="details-val">#${invoiceNumber}</span></div>
        <div class="details-row"><span class="details-label">Amount Due</span><span class="details-val" style="color:#6D4AFF;">${amtFormatted}</span></div>
        <div class="details-row"><span class="details-label">Original Due Date</span><span class="details-val">${dateFormatted}</span></div>
        <div class="details-row"><span class="details-label">Days Overdue</span><span class="details-val" style="color:#ef4444;">${daysOverdue} Days</span></div>
      </div>

      <p class="message" style="font-size: 12px; color: #94a3b8; text-align: center;">If you have already made this payment, please disregard this automated notification.</p>
    </div>
    <div class="footer">
      &copy; ${new Date().getFullYear()} ${companyName}. All rights reserved.<br/>
      This is an automated payment reminder sent on behalf of ${companyName}.
    </div>
  </div>
</body>
</html>
  `;

  return { tier, subject, text: bodyText, html };
};

/**
 * Check if a reminder was already sent for this invoice today
 */
const alreadySentToday = async (invoiceId) => {
  const startOfToday = new Date();
  startOfToday.setHours(0, 0, 0, 0);

  const existing = await PaymentReminder.findOne({
    where: {
      invoiceId,
      sentAt: { [Op.gte]: startOfToday },
      status: 'sent',
    },
  });

  return Boolean(existing);
};

/**
 * Resolve recipient email & name from client or linked student
 */
const resolveRecipient = async (invoice) => {
  if (invoice.client) {
    return {
      email: invoice.client.email,
      name: invoice.client.clientName,
    };
  }

  if (invoice.clientId) {
    const client = await Client.findByPk(invoice.clientId);
    if (client?.email) return { email: client.email, name: client.clientName };
  }

  // Fallback check if student email exists directly or via legacy client email
  if (invoice.clientEmail) {
    return { email: invoice.clientEmail, name: invoice.clientName || 'Customer' };
  }

  return null;
};

// --------------------------------------------------------------------------
// Core Agent Execution Function
// --------------------------------------------------------------------------

/**
 * runPaymentReminderAgent
 *
 * @param {string} triggeredBy - 'agent' (cron) or 'human' (admin button)
 * @param {object} auditContext - Audit context from HTTP request if manually triggered
 */
export const runPaymentReminderAgent = async (triggeredBy = 'agent', auditContext = null) => {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const threeDaysFromNow = new Date(today);
  threeDaysFromNow.setDate(threeDaysFromNow.getDate() + 3);

  // Fetch candidate overdue & upcoming invoices (due within 3 days or overdue)
  const candidateInvoices = await Invoice.findAll({
    where: {
      invoiceStatus: { [Op.ne]: 'Cancelled' },
      paymentStatus: { [Op.notIn]: ['Paid', 'Cancelled', 'paid', 'cancelled'] },
      dueDate: { [Op.ne]: null, [Op.lte]: threeDaysFromNow },
    },
    include: [
      { model: Client, as: 'client', attributes: ['id', 'clientName', 'email'] },
    ],
  });

  const results = {
    totalEvaluated: candidateInvoices.length,
    sentCount: 0,
    failedCount: 0,
    skippedCount: 0,
    details: [],
  };

  for (const invoice of candidateInvoices) {
    try {
      // Re-calculate remaining balance
      const position = await getInvoicePaymentPosition(invoice, invoice.tenantId);
      if (position.balanceDue <= 0) {
        results.skippedCount++;
        results.details.push({ invoiceId: invoice.id, reason: 'fully_paid' });
        continue;
      }

      // Skip if already sent today
      if (await alreadySentToday(invoice.id)) {
        results.skippedCount++;
        results.details.push({ invoiceId: invoice.id, reason: 'already_sent_today' });
        continue;
      }

      // Resolve recipient info
      const recipient = await resolveRecipient(invoice);
      if (!recipient?.email) {
        results.skippedCount++;
        results.details.push({ invoiceId: invoice.id, reason: 'no_recipient_email' });
        continue;
      }

      // Calculate days overdue (negative if due in the future/upcoming, 0 if due today, positive if overdue)
      const dueTime = new Date(invoice.dueDate).getTime();
      const nowTime = new Date().getTime();
      const daysOverdue = Math.floor((nowTime - dueTime) / (1000 * 60 * 60 * 24));

      const { default: CompanyProfile } = await import('../../models/CompanyProfile.js');
      const companyProfile = await CompanyProfile.findOne({ where: { tenantId: invoice.tenantId } }).catch(() => null);

      // Get email tier template
      const template = getReminderTier(
        daysOverdue,
        invoice.invoiceNumber,
        position.balanceDue,
        invoice.dueDate,
        recipient.name,
        companyProfile,
      );

      // Attempt sending email
      let status = 'sent';
      let errorMessage = null;

      try {
        await sendEmail({
          to: recipient.email,
          subject: template.subject,
          text: template.text,
          html: template.html,
        });
      } catch (emailErr) {
        status = 'failed';
        errorMessage = String(emailErr.message || emailErr).slice(0, 1000);
        console.error(`[PaymentReminderAgent] Failed to send email for invoice #${invoice.invoiceNumber}:`, emailErr);
      }

      // Save reminder record
      const reminderRecord = await PaymentReminder.create({
        invoiceId: invoice.id,
        recipientEmail: recipient.email,
        recipientName: recipient.name,
        tier: template.tier,
        daysOverdue,
        sentAt: new Date(),
        status,
        errorMessage,
        sentBy: triggeredBy,
      });

      // Audit Log entry
      if (status === 'sent') {
        results.sentCount++;
        await recordAuditEvent({
          action: 'PAYMENT_REMINDER_SENT',
          entityType: 'PaymentReminder',
          entityId: reminderRecord.id,
          description: `Reminder sent (${template.tier}) to ${recipient.email} for Invoice #${invoice.invoiceNumber} (${daysOverdue}d overdue).`,
          afterData: reminderRecord.toJSON(),
          metadata: { invoiceId: invoice.id, tier: template.tier, daysOverdue, recipientEmail: recipient.email, sentBy: triggeredBy },
          context: auditContext || {},
        });
      } else {
        results.failedCount++;
        await recordAuditEvent({
          action: 'PAYMENT_REMINDER_FAILED',
          entityType: 'PaymentReminder',
          entityId: reminderRecord.id,
          description: `Failed to send reminder to ${recipient.email} for Invoice #${invoice.invoiceNumber}. Error: ${errorMessage}`,
          afterData: reminderRecord.toJSON(),
          metadata: { invoiceId: invoice.id, tier: template.tier, daysOverdue, error: errorMessage, sentBy: triggeredBy },
          context: auditContext || {},
        });
      }

      results.details.push({
        invoiceId: invoice.id,
        invoiceNumber: invoice.invoiceNumber,
        recipientEmail: recipient.email,
        tier: template.tier,
        daysOverdue,
        status,
      });
    } catch (invoiceErr) {
      // Loop resiliency — catch error for this single invoice and continue
      console.error(`[PaymentReminderAgent] Error processing invoice #${invoice?.id}:`, invoiceErr);
      results.failedCount++;
      results.details.push({
        invoiceId: invoice?.id || null,
        invoiceNumber: invoice?.invoiceNumber || null,
        status: 'failed',
        reason: 'processing_error',
        error: String(invoiceErr?.message || invoiceErr).slice(0, 500),
      });
    }
  }

  return results;
};

// --------------------------------------------------------------------------
// History & Reporting Queries
// --------------------------------------------------------------------------

export const getPaymentRemindersHistory = async ({ limit = 50, tier, status, tenantId } = {}) => {
  const where = {};
  if (tier) where.tier = tier;
  if (status) where.status = status;

  return PaymentReminder.findAll({
    where,
    include: [
      {
        model: Invoice,
        as: 'invoice',
        attributes: ['id', 'invoiceNumber', 'amount', 'dueDate', 'paymentStatus'],
        where: tenantId ? { tenantId } : undefined,
      },
    ],
    order: [['sentAt', 'DESC']],
    limit,
  });
};

export const getPaymentReminderStats = async ({ tenantId } = {}) => {
  const include = tenantId ? [{ model: Invoice, as: 'invoice', where: { tenantId }, attributes: [] }] : [];

  const [totalSent, upcomingCount, politeCount, firmCount, finalCount, failedCount] = await Promise.all([
    PaymentReminder.count({ where: { status: 'sent' }, include }),
    PaymentReminder.count({ where: { tier: 'upcoming', status: 'sent' }, include }),
    PaymentReminder.count({ where: { tier: 'polite', status: 'sent' }, include }),
    PaymentReminder.count({ where: { tier: 'firm', status: 'sent' }, include }),
    PaymentReminder.count({ where: { tier: 'final_notice', status: 'sent' }, include }),
    PaymentReminder.count({ where: { status: 'failed' }, include }),
  ]);

  return {
    totalSent,
    upcomingCount,
    politeCount,
    firmCount,
    finalCount,
    failedCount,
  };
};
