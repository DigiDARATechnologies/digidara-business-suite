import assert from 'node:assert/strict'; import test from 'node:test'; import Notification from '../../../src/models/Notification.js';
import { listNotifications, unreadCount, markNotificationRead, markAllNotificationsRead } from '../../../src/controllers/notifications/notificationController.js';

const invoke = (handler, req) => new Promise((resolve, reject) => { const res = { json: resolve, status() { return this; } }; handler(req, res, reject); });
test('notification list and unread count are scoped to the authenticated user', async () => {
  const originalFindAll = Notification.findAll; const originalCount = Notification.count; const seen = [];
  Notification.findAll = async (options) => { seen.push(options.where.userId); return [{ id: 1 }]; }; Notification.count = async (options) => { seen.push(options.where.userId); return 2; };
  try { assert.deepEqual((await invoke(listNotifications, { user: { id: 7 }, query: {} })).notifications, [{ id: 1 }]); assert.equal((await invoke(unreadCount, { user: { id: 7 } })).count, 2); assert.deepEqual(seen, [7, 7]); }
  finally { Notification.findAll = originalFindAll; Notification.count = originalCount; }
});
test('a user cannot mark another user notification as read', async () => {
  const original = Notification.findOne; let where; Notification.findOne = async (options) => { where = options.where; return null; };
  try { await assert.rejects(invoke(markNotificationRead, { user: { id: 7 }, params: { id: 99 } }), /not found/i); assert.deepEqual(where, { id: 99, userId: 7 }); } finally { Notification.findOne = original; }
});
test('mark one and mark all update only the authenticated user records', async () => {
  const originalFindOne = Notification.findOne; const originalUpdate = Notification.update; let singleValues; let bulkWhere;
  Notification.findOne = async () => { const record = { readAt: null, update: async (values) => { singleValues = values; Object.assign(record, values); return record; } }; return record; }; Notification.update = async (_values, options) => { bulkWhere = options.where; };
  try { const one = await invoke(markNotificationRead, { user: { id: 7 }, params: { id: 1 } }); assert.equal(one.notification.isRead, true); await invoke(markAllNotificationsRead, { user: { id: 7 } }); assert.equal(bulkWhere.userId, 7); assert.equal(bulkWhere.isRead, false); }
  finally { Notification.findOne = originalFindOne; Notification.update = originalUpdate; }
});
