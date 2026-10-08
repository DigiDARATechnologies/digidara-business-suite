import asyncHandler from '../../middleware/asyncHandler.js';
import sequelize from '../../config/db.js';
import Subscription from '../../models/Subscription.js';
import Expense from '../../models/Expense.js';
import User from '../../models/User.js';
import SubscriptionPayment from '../../models/SubscriptionPayment.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import { canOperate, getReminderConfig, getSubscription, listSubscriptions, recordRenewalPayment, subscriptionAnalytics, validateSubscription } from '../../services/subscriptions/subscriptionService.js';
import { runSubscriptionReminderAgent } from '../../services/subscriptions/subscriptionReminderService.js';
import { tenantFind, tenantFindAll, ensureTenantOwnership } from '../../utils/tenantHelpers.js';
import EntitlementService from '../../services/saas/entitlementService.js';


const find = async (id, tenantId) => {
  const row = await tenantFind(Subscription, id, tenantId);
  if (!row) throw Object.assign(new Error('Subscription not found.'), { statusCode: 404 });
  return row;
};
export const list = asyncHandler(async (req, res) => res.json({ subscriptions: await listSubscriptions(req.user.tenantId, req.query) }));
export const detail = asyncHandler(async (req, res) => res.json({ subscription: await getSubscription(req.params.id, req.user.tenantId) }));
export const create = asyncHandler(async (req, res) => { validateSubscription(req.body); const duplicate = await tenantFindAll(Subscription, req.user.tenantId, {
  where: {
    name: req.body.name.trim(),
    vendor: req.body.vendor.trim(),
    frequency: req.body.frequency,
    cost: req.body.cost,
    currency: req.body.currency,
    nextRenewalDate: req.body.nextRenewalDate,
    status: ['Active', 'Paused']
  }
}).then(results => results[0] || null); if (duplicate) return res.status(409).json({ message: `A matching active subscription already exists (ID ${duplicate.id}). Open and update that record instead.`, existingSubscriptionId: duplicate.id }); const row = await sequelize.transaction(async (transaction) => { const sub = await Subscription.create({ ...req.body, name: req.body.name.trim(), vendor: req.body.vendor.trim(), responsibleEmail: req.body.responsibleEmail?.trim().toLowerCase() || null, subscribedMobile: req.body.subscribedMobile?.trim() || null, createdBy: req.user.id, tenantId: req.user.tenantId }, { transaction }); 

const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('finance_subscriptions');
await EntitlementService.incrementUsage(req.user.tenantId, 'finance_subscriptions', 1, periodStart, periodEnd, transaction);

await recordAuditEvent({ action: 'SUBSCRIPTION_CREATED', entityType: 'Subscription', entityId: sub.id, description: 'Subscription created.', afterData: sub, context: auditContextFromRequest(req), transaction }); return sub; }); const reminderSummary = await runSubscriptionReminderAgent('subscription_created', auditContextFromRequest(req), { subscriptionId: row.id }); 

const response = { subscription: row, reminderSummary };
if (req.entitlementWarning) response.warning = req.entitlementWarning;

res.status(201).json(response); });
export const update = asyncHandler(async (req, res) => { validateSubscription(req.body, true); const row = await find(req.params.id, req.user.tenantId); if (!canOperate(req.user, row)) return res.status(403).json({ message: 'Only the responsible user, creator, or an administrator can edit this subscription.' }); const before = row.toJSON(); const updates = { ...req.body, ...(Object.hasOwn(req.body, 'responsibleEmail') ? { responsibleEmail: req.body.responsibleEmail?.trim().toLowerCase() || null } : {}), ...(Object.hasOwn(req.body, 'subscribedMobile') ? { subscribedMobile: req.body.subscribedMobile?.trim() || null } : {}) }; await sequelize.transaction(async (transaction) => { await row.update(updates, { transaction }); await recordAuditEvent({ action: 'SUBSCRIPTION_UPDATED', entityType: 'Subscription', entityId: row.id, description: 'Subscription updated.', beforeData: before, afterData: row, context: auditContextFromRequest(req), transaction }); }); const reminderSummary = await runSubscriptionReminderAgent('subscription_updated', auditContextFromRequest(req), { subscriptionId: row.id }); res.json({ subscription: row, reminderSummary }); });
export const remove = asyncHandler(async (req, res) => { const deletionReason = String(req.body?.reason || '').trim(); if (!deletionReason) return res.status(400).json({ message: 'Deletion reason is required.' }); const row = await find(req.params.id, req.user.tenantId); const paymentCount = await SubscriptionPayment.count({ where: { subscriptionId: row.id } }); if (paymentCount) return res.status(409).json({ message: 'This subscription has renewal-payment history and cannot be deleted. Cancel it instead.' }); const before = row.toJSON(); await sequelize.transaction(async (transaction) => { await recordAuditEvent({ action: 'SUBSCRIPTION_DELETED', entityType: 'Subscription', entityId: row.id, description: 'Subscription deleted before any renewal payment was recorded.', beforeData: before, metadata: { deletionReason }, context: auditContextFromRequest(req), transaction }); await row.destroy({ transaction }); }); res.json({ message: 'Subscription deleted successfully.' }); });
const transition = (status, action) => asyncHandler(async (req, res) => { const row = await find(req.params.id, req.user.tenantId); const before = row.toJSON(); await row.update({ status }); await recordAuditEvent({ action, entityType: 'Subscription', entityId: row.id, description: `Subscription marked ${status}.`, beforeData: before, afterData: row, context: auditContextFromRequest(req) }); res.json({ subscription: row }); });
export const pause = transition('Paused', 'SUBSCRIPTION_PAUSED'); export const resume = transition('Active', 'SUBSCRIPTION_RESUMED'); export const cancel = transition('Cancelled', 'SUBSCRIPTION_CANCELLED');
export const review = asyncHandler(async (req, res) => { const row = await find(req.params.id, req.user.tenantId); if (!canOperate(req.user, row)) return res.status(403).json({ message: 'Only the responsible user, creator, or an administrator can review this subscription.' }); await row.update({ lastReviewedAt: new Date(), lastReviewedBy: req.user.id }); await recordAuditEvent({ action: 'SUBSCRIPTION_REVIEWED', entityType: 'Subscription', entityId: row.id, description: 'Subscription reviewed.', context: auditContextFromRequest(req) }); res.json({ subscription: row }); });
export const payment = asyncHandler(async (req, res) => { const row = await find(req.params.id, req.user.tenantId); if (!canOperate(req.user, row)) return res.status(403).json({ message: 'Only the responsible user, creator, or an administrator can record this payment.' }); res.status(201).json(await recordRenewalPayment({ subscription: row, user: req.user, body: req.body, auditContext: auditContextFromRequest(req) })); });
export const analytics = asyncHandler(async (req, res) => res.json(await subscriptionAnalytics(req.user.tenantId)));
export const legacy = asyncHandler(async (req, res) => res.json({ legacySubscriptions: await tenantFindAll(Expense, req.user.tenantId, { where: { isSubscription: true }, order: [['expiryDate', 'ASC']] }), transitionNote: 'Legacy expense subscriptions are preserved as historical records. Create normalized tracker records manually because vendor, frequency, and responsibility cannot be inferred safely.' }));
export const users = asyncHandler(async (req, res) => res.json({ users: await tenantFindAll(User, req.user.tenantId, { attributes: ['id', 'username', 'email', 'role', 'status'], order: [['username', 'ASC']] }) }));
export const config = asyncHandler(async (req, res) => res.json({ configuration: await getReminderConfig(req.user.tenantId) }));
export const updateConfig = asyncHandler(async (req, res) => { const row = await getReminderConfig(req.user.tenantId); const offsets = req.body.reminderOffsets; if (offsets && (!Array.isArray(offsets) || offsets.some((v) => !Number.isInteger(Number(v)) || Number(v) < 0 || Number(v) > 365))) return res.status(400).json({ message: 'Reminder offsets must be whole numbers from 0 to 365.' }); await row.update({ ...req.body, ...(offsets ? { reminderOffsets: [...new Set(offsets.map(Number))].sort((a, b) => b - a) } : {}) }); await recordAuditEvent({ action: 'SUBSCRIPTION_REMINDER_CONFIG_UPDATED', entityType: 'SubscriptionReminderConfiguration', entityId: row.id, description: 'Subscription reminder configuration updated.', afterData: row, context: auditContextFromRequest(req) }); res.json({ configuration: row }); });
export const runAgent = asyncHandler(async (req, res) => res.json({ summary: await runSubscriptionReminderAgent('human', auditContextFromRequest(req), { tenantId: req.user.tenantId }) }));
