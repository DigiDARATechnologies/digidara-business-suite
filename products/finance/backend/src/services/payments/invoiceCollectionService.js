import { Op } from 'sequelize';
import Invoice from '../../models/Invoice.js'; import Client from '../../models/Client.js'; import Student from '../../models/Student.js'; import User, { USER_ROLES, USER_STATUSES } from '../../models/User.js'; import PaymentReminder from '../../models/PaymentReminder.js';
import { recordAuditEvent } from '../audit/auditService.js'; import { getInvoicePaymentPosition } from './paymentService.js'; import { getReminderConfiguration } from '../settings/reminderConfigurationService.js';
import { sendEmailNotification, sendInAppNotification } from '../notifications/notificationService.js'; import { differenceInCalendarDays, todayDateOnly } from './reminderDateService.js'; import '../../models/associations.js';
import { buildBrandedReminderEmail } from '../email/reminderEmailTemplate.js';

export const formatInvoiceCurrency = (value, currency = 'INR') => new Intl.NumberFormat('en-IN', { style: 'currency', currency: String(currency || 'INR').toUpperCase(), minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(value || 0));
export const evaluateInvoiceReminder = ({ invoice, balanceDue, today, configuration }) => {
  if (!configuration.invoiceRemindersEnabled || invoice.invoiceStatus !== 'Sent' || !invoice.dueDate || Number(balanceDue) <= 0 || String(invoice.paymentStatus).toLowerCase() === 'paid') return null;
  const days = differenceInCalendarDays(today, invoice.dueDate);
  // Every unpaid invoice inside the configured lead window is eligible. This
  // also covers invoices created after the first lead-day run has passed.
  // ReminderOccurrence still deduplicates each channel for the same day.
  if (configuration.daysBeforeDue > 0 && days < 0 && days >= -configuration.daysBeforeDue) return { reminderType: 'INVOICE_DUE_SOON', daysOverdue: days, scheduledDate: today };
  if (days === 0 && configuration.reminderOnDueDate) return { reminderType: 'INVOICE_DUE_TODAY', daysOverdue: 0, scheduledDate: today };
  if (days >= configuration.initialOverdueDays) { const offset = days - configuration.initialOverdueDays; if (offset % configuration.repeatOverdueIntervalDays === 0 && offset / configuration.repeatOverdueIntervalDays < configuration.maxOverdueReminders) return { reminderType: 'INVOICE_OVERDUE', daysOverdue: days, scheduledDate: today }; }
  return null;
};
const customerName = (invoice) => invoice.clientName || invoice.client?.clientName || invoice.student?.name || 'Customer';
export const buildReminderMessage = ({ invoice, balanceDue, evaluation, companyProfile }) => {
  const companyName = companyProfile?.companyName || 'Finance Team';
  const amount = formatInvoiceCurrency(balanceDue, invoice.currency); const client = customerName(invoice); const partial = String(invoice.paymentStatus).toLowerCase() === 'partial'; let title; let message;
  if (evaluation.reminderType === 'INVOICE_DUE_SOON') { const days = Math.abs(evaluation.daysOverdue); title = `Invoice ${invoice.invoiceNumber} due soon`; message = `This is a ${companyName} reminder that invoice ${invoice.invoiceNumber} for ${client} is due in ${days} day${days === 1 ? '' : 's'}. Outstanding amount: ${amount}.`; }
  else if (evaluation.reminderType === 'INVOICE_DUE_TODAY') { title = `Invoice ${invoice.invoiceNumber} is due today`; message = `This is a ${companyName} reminder that invoice ${invoice.invoiceNumber} for ${client} is due today. Outstanding amount: ${amount}.`; }
  else { title = `Invoice ${invoice.invoiceNumber} is overdue`; message = `This is a ${companyName} reminder that invoice ${invoice.invoiceNumber} for ${client} is overdue by ${evaluation.daysOverdue} day${evaluation.daysOverdue === 1 ? '' : 's'}. Outstanding amount: ${amount}.`; }
  if (partial) message = `${client} has partially paid invoice ${invoice.invoiceNumber}. ${amount} remains outstanding. ${message}`;
  const badge = evaluation.reminderType === 'INVOICE_DUE_SOON' ? 'Upcoming' : evaluation.reminderType === 'INVOICE_DUE_TODAY' ? 'Due today' : 'Overdue';
  const html = buildBrandedReminderEmail({ companyProfile, badge, badgeTone: evaluation.reminderType === 'INVOICE_DUE_SOON' ? 'green' : evaluation.reminderType === 'INVOICE_DUE_TODAY' ? 'amber' : 'rose', heading: title, greeting: `Hi ${client},`, body: message, details: [{ label: 'Invoice number', value: invoice.invoiceNumber }, { label: 'Outstanding amount', value: amount }, { label: 'Due date', value: invoice.dueDate }, { label: 'Payment status', value: invoice.paymentStatus }] });
  return { title, message, html, notificationType: partial ? 'INVOICE_PARTIALLY_PAID' : evaluation.reminderType };
};
const notificationRecipients = async (invoice) => {
  const recipients = [];
  // Preserve the creator as a recipient when they are still active, but scope
  // the lookup to the invoice tenant to prevent cross-organization delivery.
  const creator = invoice.creator?.status === USER_STATUSES.ACTIVE && Number(invoice.creator.tenantId) === Number(invoice.tenantId)
    ? invoice.creator
    : (invoice.createdBy ? await User.findOne({ where: { id: invoice.createdBy, tenantId: invoice.tenantId, status: USER_STATUSES.ACTIVE } }) : null);
  if (creator) recipients.push(creator);

  // An overdue receivable is an organization finance event. Notify every
  // active administrator in that organization, not an arbitrary global admin.
  const admins = await User.findAll({ where: { tenantId: invoice.tenantId, role: USER_ROLES.ADMIN, status: USER_STATUSES.ACTIVE }, order: [['id', 'ASC']] });
  admins.forEach((admin) => {
    if (!recipients.some((recipient) => Number(recipient.id) === Number(admin.id))) recipients.push(admin);
  });
  return recipients;
};
export const runInvoiceCollectionAgent = async (triggeredBy = 'agent', auditContext = null, options = {}) => {
  const today = options.today || todayDateOnly();
  const whereClause = { invoiceStatus: 'Sent', dueDate: { [Op.ne]: null }, paymentStatus: { [Op.notIn]: ['Paid', 'paid', 'Cancelled', 'cancelled'] } };
  if (options.tenantId) {
    whereClause.tenantId = options.tenantId;
  }
  
  const invoices = await Invoice.findAll({ where: whereClause, include: [{ model: Client, as: 'client', attributes: ['id', 'clientName', 'email', 'status'], required: false }, { model: Student, as: 'student', attributes: ['id', 'name', 'email', 'status'], required: false }, { model: User, as: 'creator', attributes: ['id', 'username', 'email', 'role', 'status'], required: false }] });
  const results = { totalEvaluated: invoices.length, sentCount: 0, failedCount: 0, skippedCount: 0, details: [] };
  const configurations = new Map();
  for (const invoice of invoices) try {
    const configuration = configurations.get(invoice.tenantId) || await getReminderConfiguration(invoice.tenantId);
    configurations.set(invoice.tenantId, configuration);
    if (!configuration.invoiceRemindersEnabled) { results.skippedCount++; results.details.push({ invoiceId: invoice.id, reason: 'reminders_disabled' }); continue; }
    if (invoice.clientId && (!invoice.client || String(invoice.client.status || '').toLowerCase() !== 'active')) { results.skippedCount++; results.details.push({ invoiceId: invoice.id, reason: 'invalid_client' }); continue; }
    if (invoice.studentId && (!invoice.student || String(invoice.student.status || '').toLowerCase() !== 'active')) { results.skippedCount++; results.details.push({ invoiceId: invoice.id, reason: 'invalid_student' }); continue; }
    const position = await getInvoicePaymentPosition(invoice, invoice.tenantId); const evaluation = evaluateInvoiceReminder({ invoice, balanceDue: position.balanceDue, today, configuration });
    if (!evaluation) { results.skippedCount++; results.details.push({ invoiceId: invoice.id, reason: 'not_scheduled' }); continue; }
    const { default: CompanyProfile } = await import('../../models/CompanyProfile.js');
    const companyProfile = await CompanyProfile.findOne({ where: { tenantId: invoice.tenantId } }).catch(() => null);
    const content = buildReminderMessage({ invoice, balanceDue: position.balanceDue, evaluation, companyProfile }); const channels = {};
    if (configuration.internalNotificationEnabled) {
      const recipients = await notificationRecipients(invoice);
      const outcomes = await Promise.all(recipients.map((recipient) => sendInAppNotification({ userId: recipient.id, type: content.notificationType, title: content.title, message: content.message, entityType: 'Invoice', entityId: invoice.id, scheduledDate: today })));
      channels.internal = outcomes.some((outcome) => outcome.status === 'sent')
        ? { status: 'sent', recipients: recipients.map((recipient) => recipient.id), outcomes }
        : outcomes.some((outcome) => outcome.status === 'failed')
          ? { status: 'failed', recipients: recipients.map((recipient) => recipient.id), outcomes }
          : { status: 'skipped', reason: recipients.length ? 'already_notified' : 'no_tenant_notification_recipient', outcomes };
    }
    if (configuration.customerEmailEnabled) { const email = invoice.clientEmail || invoice.client?.email || invoice.student?.email; channels.customerEmail = await sendEmailNotification({ destination: email, type: evaluation.reminderType, title: content.title, message: content.message, html: content.html, entityType: 'Invoice', entityId: invoice.id, scheduledDate: today }); if (!['duplicate', 'skipped'].includes(channels.customerEmail.status)) await PaymentReminder.create({ invoiceId: invoice.id, recipientEmail: email, recipientName: customerName(invoice), tier: evaluation.reminderType === 'INVOICE_DUE_SOON' ? 'upcoming' : evaluation.daysOverdue <= 7 ? 'polite' : evaluation.daysOverdue <= 20 ? 'firm' : 'final_notice', daysOverdue: evaluation.daysOverdue, sentAt: new Date(), status: channels.customerEmail.status === 'sent' ? 'sent' : 'failed', errorMessage: channels.customerEmail.error || null, sentBy: triggeredBy }); }
    const statuses = Object.values(channels).map(({ status }) => status); if (statuses.includes('sent')) results.sentCount++; else if (statuses.includes('failed')) results.failedCount++; else results.skippedCount++;
    results.details.push({ invoiceId: invoice.id, invoiceNumber: invoice.invoiceNumber, reminderType: evaluation.reminderType, channels });
    await recordAuditEvent({ action: 'INVOICE_COLLECTION_REMINDER_EVALUATED', entityType: 'Invoice', entityId: invoice.id, description: `Invoice collection reminder ${evaluation.reminderType} evaluated.`, metadata: { channels, triggeredBy }, context: auditContext || {} });
  } catch (error) { results.failedCount++; results.details.push({ invoiceId: invoice.id, status: 'failed', reason: 'processing_error', error: String(error.message || error).slice(0, 500) }); }
  return results;
};
