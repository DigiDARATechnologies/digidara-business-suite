import Notification from '../../models/Notification.js';
import ReminderOccurrence from '../../models/ReminderOccurrence.js';
import { classifyEmailSubmission, sendEmail } from '../email/emailService.js';
import { getReminderEmailAttachments } from '../email/reminderEmailTemplate.js';

const reserve = async (data) => {
  try { return await ReminderOccurrence.create({ ...data, status: 'reserved', attemptCount: 1 }); }
  catch (error) { if (error.name === 'SequelizeUniqueConstraintError') return null; throw error; }
};
const finish = (occurrence, status, errorMessage = null) => occurrence.update({ status, errorMessage, sentAt: status === 'sent' ? new Date() : null });
export const sendInAppNotification = async ({ userId, type, title, message, entityType, entityId, scheduledDate }) => {
  const occurrence = await reserve({ reminderType: type, entityType, entityId: String(entityId), recipientType: 'user', destination: String(userId), scheduledDate, channel: 'in_app' });
  if (!occurrence) return { status: 'duplicate' };
  try { const notification = await Notification.create({ userId, type, title, message, entityType, entityId: String(entityId) }); await finish(occurrence, 'sent'); return { status: 'sent', notification }; }
  catch (error) { await finish(occurrence, 'failed', String(error.message || error).slice(0, 1000)); throw error; }
};
export const sendEmailNotification = async ({ destination, recipientType = 'customer', type, title, message, html, entityType, entityId, scheduledDate }) => {
  if (!destination) return { status: 'skipped', reason: 'missing_email' };
  const occurrence = await reserve({ reminderType: type, entityType, entityId: String(entityId), recipientType, destination, scheduledDate, channel: 'email' });
  if (!occurrence) return { status: 'duplicate' };
  try {
    const info = await sendEmail({ to: destination, subject: title, text: message, html, attachments: html?.includes('cid:digidara-logo') ? getReminderEmailAttachments() : [] });
    const submission = classifyEmailSubmission(info, destination);
    if (!submission.accepted) throw new Error(`Email provider acceptance failed: ${submission.reason}.`);
    await finish(occurrence, 'sent');
    return {
      status: 'sent',
      providerStatus: 'accepted',
      providerMessageId: submission.messageId,
      providerResponse: submission.response || null,
    };
  } catch (error) {
    const errorMessage = String(error.message || error).slice(0, 1000);
    await finish(occurrence, 'failed', errorMessage);
    console.error('[EmailNotification] Provider submission failed:', errorMessage);
    return { status: 'failed', providerStatus: 'rejected', error: errorMessage };
  }
};
