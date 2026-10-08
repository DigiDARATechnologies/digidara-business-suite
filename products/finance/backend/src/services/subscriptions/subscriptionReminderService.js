import Subscription from '../../models/Subscription.js';
import { sendEmailNotification, sendInAppNotification } from '../notifications/notificationService.js';
import { differenceInCalendarDays, todayDateOnly } from '../payments/reminderDateService.js';
import { chooseRecipient, getReminderConfig } from './subscriptionService.js';
import { recordAuditEvent } from '../audit/auditService.js';
import { buildBrandedReminderEmail } from '../email/reminderEmailTemplate.js';

export const currentReminderSlot = (now = new Date()) => {
  const hour = Number(new Intl.DateTimeFormat('en-US', { timeZone: 'Asia/Kolkata', hour: 'numeric', hour12: false }).format(now));
  if (hour < 12) return 'morning';
  if (hour < 17) return 'afternoon';
  return 'evening';
};

export const buildSubscriptionReminderCandidates = (sub, offsets, today, { slot = currentReminderSlot(), companyProfile } = {}) => {
  const companyName = companyProfile?.companyName || 'Finance Team';
  const daysUntilRenewal = differenceInCalendarDays(sub.nextRenewalDate, today);
  const daysUntilExpiry = sub.expiryDate ? differenceInCalendarDays(sub.expiryDate, today) : null;
  const candidates = [];
  if (daysUntilExpiry !== null && daysUntilExpiry < 0) {
    candidates.push({
      type: 'SUBSCRIPTION_EXPIRED',
      scheduledDate: today,
      title: `${sub.name} subscription is expired`,
      message: `This is a ${companyName} reminder that the ${sub.vendor} subscription expired on ${sub.expiryDate}. Renewal amount: ${sub.currency} ${Number(sub.cost).toLocaleString('en-IN')}.`,
      daysUntilRenewal,
      daysUntilExpiry,
      kind: 'expired',
      slot: null,
    });
  } else if ((offsets || []).includes(daysUntilRenewal) || daysUntilRenewal < 0) {
    const finalWindow = daysUntilRenewal >= 1 && daysUntilRenewal <= 3;
    const reminderType = daysUntilRenewal < 0 ? 'SUBSCRIPTION_EXPIRED' : finalWindow ? `SUBSCRIPTION_RENEWAL_${daysUntilRenewal}_DAY_${slot.toUpperCase()}` : `SUBSCRIPTION_RENEWAL_${daysUntilRenewal}_DAY`;
    candidates.push({
      type: reminderType,
      scheduledDate: today,
      title: daysUntilRenewal < 0 ? `${sub.name} renewal is overdue` : daysUntilRenewal === 0 ? `${sub.name} renews today` : `${sub.name} renews in ${daysUntilRenewal} days`,
      message: `${sub.vendor} · ${sub.currency} ${Number(sub.cost).toLocaleString('en-IN')} · renewal ${sub.nextRenewalDate}.`,
      daysUntilRenewal,
      kind: 'renewal',
      slot: finalWindow ? slot : null,
    });
  }
  const noticeDays = sub.cancellationNoticeDays === null || sub.cancellationNoticeDays === undefined ? null : Number(sub.cancellationNoticeDays);
  if (noticeDays !== null && noticeDays >= 0 && daysUntilRenewal === noticeDays) {
    candidates.push({
      type: 'SUBSCRIPTION_CANCELLATION_DEADLINE', scheduledDate: today,
      title: `${sub.name} cancellation deadline is today`,
      message: `This is a ${companyName} cancellation reminder. Cancel ${sub.name} with ${sub.vendor} today to avoid the ${sub.nextRenewalDate} renewal charge of ${sub.currency} ${Number(sub.cost).toLocaleString('en-IN')}.`,
      daysUntilRenewal, kind: 'cancellation_deadline',
    });
  }
  return candidates;
};

export const runSubscriptionReminderAgent = async (triggeredBy = 'agent', auditContext = {}, { subscriptionId = null, tenantId = null } = {}) => {
  const summary = { totalEvaluated: 0, sentCount: 0, failedCount: 0, skippedCount: 0, details: [] };
  const subscriptions = await Subscription.findAll({ where: { status: ['Active', 'Paused'], remindersEnabled: true, ...(subscriptionId ? { id: subscriptionId } : {}), ...(tenantId ? { tenantId } : {}) } }); const today = todayDateOnly();
  const configurations = new Map();
  for (const sub of subscriptions) {
    const config = configurations.get(sub.tenantId) || await getReminderConfig(sub.tenantId);
    configurations.set(sub.tenantId, config);
    if (!config.enabled) { summary.skippedCount += 1; summary.details.push({ subscriptionId: sub.id, reason: 'reminders_disabled' }); continue; }
    summary.totalEvaluated += 1; 
    const { default: CompanyProfile } = await import('../../models/CompanyProfile.js');
    const companyProfile = await CompanyProfile.findOne({ where: { tenantId: sub.tenantId } }).catch(() => null);
    const companyName = companyProfile?.companyName || 'Finance Team';
    const candidates = buildSubscriptionReminderCandidates(sub, config.reminderOffsets || [], today, { companyProfile });
    if (!candidates.length) { summary.skippedCount += 1; continue; }
    const recipient = await chooseRecipient(sub);
    if (!recipient) { summary.skippedCount += 1; summary.details.push({ subscriptionId: sub.id, status: 'missing_recipient' }); continue; }
    for (const candidate of candidates) try {
      const outcomes = []; const { type, title, scheduledDate } = candidate; const message = candidate.kind === 'renewal' ? `This is a ${companyName} reminder for ${sub.name} from ${sub.vendor}. Renewal amount: ${sub.currency} ${Number(sub.cost).toLocaleString('en-IN')}. Renewal date: ${sub.nextRenewalDate}.` : candidate.message;
      if (config.internalNotificationEnabled && recipient.id) outcomes.push(await sendInAppNotification({ userId: recipient.id, type, title, message, entityType: 'Subscription', entityId: sub.id, scheduledDate }));
      if (config.emailEnabled) { const expired = candidate.kind === 'expired' || candidate.daysUntilRenewal < 0; const html = buildBrandedReminderEmail({ companyProfile, badge: candidate.kind === 'cancellation_deadline' ? 'Cancellation deadline' : expired ? 'Overdue' : candidate.daysUntilRenewal === 0 ? 'Due today' : 'Upcoming', badgeTone: candidate.kind === 'cancellation_deadline' ? 'rose' : expired || candidate.daysUntilRenewal === 0 ? 'amber' : 'green', heading: title, greeting: `Hi ${recipient.username || 'Team'},`, body: message, details: [{ label: 'Subscription', value: sub.name }, { label: 'Vendor', value: sub.vendor }, { label: 'Renewal amount', value: `${sub.currency} ${Number(sub.cost).toLocaleString('en-IN')}` }, { label: 'Renewal date', value: sub.nextRenewalDate }, { label: 'Expiry date', value: sub.expiryDate || 'Not set' }, { label: 'Cancellation notice', value: sub.cancellationNoticeDays === null ? 'Not set' : `${sub.cancellationNoticeDays} days` }] }); outcomes.push(await sendEmailNotification({ destination: recipient.email, recipientType: recipient.recipientType || 'responsible_user', type, title, message, html, entityType: 'Subscription', entityId: sub.id, scheduledDate })); }
      const sent = outcomes.some((o) => o.status === 'sent'); const duplicate = outcomes.length && outcomes.every((o) => o.status === 'duplicate');
      if (sent) summary.sentCount += 1; else if (duplicate || !outcomes.length) summary.skippedCount += 1; else summary.failedCount += 1;
      summary.details.push({ subscriptionId: sub.id, kind: candidate.kind, daysUntilRenewal: candidate.daysUntilRenewal, slot: candidate.slot, outcomes });
      if (sent) await recordAuditEvent({ action: candidate.kind === 'cancellation_deadline' ? 'SUBSCRIPTION_CANCELLATION_DEADLINE_REMINDER_SENT' : 'SUBSCRIPTION_REMINDER_SENT', entityType: 'Subscription', entityId: sub.id, description: title, metadata: { daysUntilRenewal: candidate.daysUntilRenewal, triggeredBy, reminderKind: candidate.kind, reminderSlot: candidate.slot }, context: auditContext });
    } catch (error) { summary.failedCount += 1; summary.details.push({ subscriptionId: sub.id, kind: candidate.kind, status: 'failed', error: String(error.message || error) }); }
  }
  return summary;
};
