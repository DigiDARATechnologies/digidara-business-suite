import assert from 'node:assert/strict'; import test from 'node:test'; import Notification from '../../../src/models/Notification.js'; import ReminderOccurrence from '../../../src/models/ReminderOccurrence.js'; import { sendInAppNotification } from '../../../src/services/notifications/notificationService.js';
test('a duplicate reminder occurrence cannot create a second in-app notification', async () => {
  const originalOccurrenceCreate = ReminderOccurrence.create; const originalNotificationCreate = Notification.create; let reserved = false; let notificationCount = 0;
  ReminderOccurrence.create = async () => { if (reserved) { const error = new Error('duplicate'); error.name = 'SequelizeUniqueConstraintError'; throw error; } reserved = true; return { update: async () => {} }; };
  Notification.create = async (data) => { notificationCount++; return data; };
  const payload = { userId: 4, type: 'INVOICE_DUE_TODAY', title: 'Due', message: 'Due today', entityType: 'Invoice', entityId: 8, scheduledDate: '2026-08-20' };
  try { assert.equal((await sendInAppNotification(payload)).status, 'sent'); assert.equal((await sendInAppNotification(payload)).status, 'duplicate'); assert.equal(notificationCount, 1); }
  finally { ReminderOccurrence.create = originalOccurrenceCreate; Notification.create = originalNotificationCreate; }
});
