import { Op } from 'sequelize';
import sequelize from '../../config/db.js';
import { tenantFindAll, tenantFind } from '../../utils/tenantHelpers.js';
import Subscription from '../../models/Subscription.js';
import SubscriptionPayment from '../../models/SubscriptionPayment.js';
import SubscriptionReminderConfiguration, { SUBSCRIPTION_REMINDER_DEFAULTS } from '../../models/SubscriptionReminderConfiguration.js';
import Expense from '../../models/Expense.js';
import User, { USER_ROLES, USER_STATUSES } from '../../models/User.js';
import { createExpenseWithJournal } from '../expenses/expensePersistenceService.js';
import { recordAuditEvent } from '../audit/auditService.js';
import { differenceInCalendarDays, todayDateOnly } from '../payments/reminderDateService.js';

const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PHONE = /^\+?[0-9][0-9\s().-]{6,30}$/;
const allowedCurrencies = ['INR', 'USD'];
const assertTenantId = (tenantId) => {
  if (tenantId === undefined || tenantId === null) {
    throw Object.assign(new Error('[subscriptionService] tenantId is required but was not provided. Ensure req.user.tenantId is propagated from the controller.'), { statusCode: 500 });
  }
};
const addPeriod = (dateOnly, frequency, customDays) => {
  const [year, month, day] = String(dateOnly).split('-').map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  if (frequency === 'Custom') date.setUTCDate(date.getUTCDate() + Number(customDays));
  else date.setUTCMonth(date.getUTCMonth() + ({ Monthly: 1, Quarterly: 3, 'Half-Yearly': 6, Yearly: 12 }[frequency] || 0));
  return date.toISOString().slice(0, 10);
};

export const validateSubscription = (body, partial = false) => {
  const required = ['name', 'vendor', 'category', 'frequency', 'cost', 'currency', 'startDate', 'nextRenewalDate'];
  if (!partial) for (const field of required) if (body[field] === undefined || body[field] === '') throw Object.assign(new Error(`${field} is required.`), { statusCode: 400 });
  if (body.cost !== undefined && (!Number.isFinite(Number(body.cost)) || Number(body.cost) <= 0)) throw Object.assign(new Error('Cost must be a positive number.'), { statusCode: 400 });
  if (body.currency !== undefined && !allowedCurrencies.includes(body.currency)) throw Object.assign(new Error('Currency must be INR or USD.'), { statusCode: 400 });
  if (body.frequency === 'Custom' && (!Number.isInteger(Number(body.customIntervalDays)) || Number(body.customIntervalDays) < 1)) throw Object.assign(new Error('Custom interval days must be a positive whole number.'), { statusCode: 400 });
  if (body.cancellationNoticeDays !== undefined && body.cancellationNoticeDays !== null && (!Number.isInteger(Number(body.cancellationNoticeDays)) || Number(body.cancellationNoticeDays) < 0 || Number(body.cancellationNoticeDays) > 365)) throw Object.assign(new Error('Cancellation notice days must be a whole number from 0 to 365.'), { statusCode: 400 });
  for (const field of ['startDate', 'nextRenewalDate', 'expiryDate']) if (body[field] && !DATE_ONLY.test(body[field])) throw Object.assign(new Error(`${field} must use YYYY-MM-DD.`), { statusCode: 400 });
  if (body.paymentMethod && /\b\d{12,19}\b/.test(body.paymentMethod.replace(/\s/g, ''))) throw Object.assign(new Error('Store only a safe payment descriptor, never a full card or account number.'), { statusCode: 400 });
  if (body.responsibleEmail && !EMAIL.test(String(body.responsibleEmail).trim())) throw Object.assign(new Error('Responsible email must be a valid email address.'), { statusCode: 400 });
  if (body.subscribedMobile && !PHONE.test(String(body.subscribedMobile).trim())) throw Object.assign(new Error('Subscribed mobile must be a valid phone number.'), { statusCode: 400 });
  if (!partial && !body.responsibleUserId && !body.responsibleEmail && !body.subscribedMobile) throw Object.assign(new Error('Enter a subscribed email or mobile number.'), { statusCode: 400 });
  return body;
};

export const getReminderConfig = async (tenantId) => {
  assertTenantId(tenantId);
  const [record] = await SubscriptionReminderConfiguration.findOrCreate({ where: { tenantId, scope: 'tenant' }, defaults: { ...SUBSCRIPTION_REMINDER_DEFAULTS, tenantId } });
  const savedOffsets = Array.isArray(record.reminderOffsets) ? record.reminderOffsets.map(Number).filter(Number.isFinite) : [];
  const requiredOffsets = SUBSCRIPTION_REMINDER_DEFAULTS.reminderOffsets;
  const mergedOffsets = [...new Set([...savedOffsets, ...requiredOffsets])].sort((a, b) => b - a);
  const updates = {};
  if (JSON.stringify(savedOffsets) !== JSON.stringify(mergedOffsets)) updates.reminderOffsets = mergedOffsets;
  if (!record.emailEnabled) updates.emailEnabled = true;
  if (Object.keys(updates).length) await record.update(updates);
  return record;
};
export const deriveState = (subscription, offsets = SUBSCRIPTION_REMINDER_DEFAULTS.reminderOffsets, today = todayDateOnly()) => {
  const days = differenceInCalendarDays(subscription.nextRenewalDate, today);
  if (subscription.status === 'Cancelled') return { urgency: subscription.status, daysUntilRenewal: null };
  if (subscription.expiryDate && differenceInCalendarDays(subscription.expiryDate, today) < 0) return { urgency: 'Expired', daysUntilRenewal: days };
  if (subscription.status !== 'Active') return { urgency: subscription.status, daysUntilRenewal: null };
  if (days <= 0) return { urgency: 'Pending Renewal', daysUntilRenewal: days };
  if (days <= Math.max(...offsets, 0)) return { urgency: 'Expiring Soon', daysUntilRenewal: days };
  return { urgency: 'Active', daysUntilRenewal: days };
};
export const serializeSubscription = (row, offsets) => ({ ...row.toJSON(), ...deriveState(row, offsets) });

export const listSubscriptions = async (tenantId, { status, search } = {}) => {
  assertTenantId(tenantId);
  const where = {};
  if (status && ['Active', 'Paused', 'Cancelled'].includes(status)) where.status = status;
  if (search) where[Op.or] = ['name', 'vendor', 'category', 'department', 'responsibleEmail', 'subscribedMobile'].map((field) => ({ [field]: { [Op.like]: `%${search}%` } }));
  const [rows, config] = await Promise.all([tenantFindAll(Subscription, tenantId, { where, include: [{ model: User, as: 'responsibleUser', attributes: ['id', 'username', 'email', 'status'] }], order: [['nextRenewalDate', 'ASC']] }), getReminderConfig(tenantId)]);
  return rows.map((row) => serializeSubscription(row, config.reminderOffsets));
};
export const getSubscription = async (id, tenantId) => {
  const row = tenantId ? await tenantFind(Subscription, id, tenantId, { include: [{ model: User, as: 'responsibleUser', attributes: ['id', 'username', 'email', 'status'] }, { model: SubscriptionPayment, as: 'payments', include: [{ model: Expense, as: 'expense' }] }] }) : await Subscription.findByPk(id, { include: [{ model: User, as: 'responsibleUser', attributes: ['id', 'username', 'email', 'status'] }, { model: SubscriptionPayment, as: 'payments', include: [{ model: Expense, as: 'expense' }] }] });
  if (!row) throw Object.assign(new Error('Subscription not found.'), { statusCode: 404 });
  const config = await getReminderConfig(tenantId); return serializeSubscription(row, config.reminderOffsets);
};
export const canOperate = (user, sub) => user.role === USER_ROLES.ADMIN || Number(sub.responsibleUserId) === Number(user.id) || Number(sub.createdBy) === Number(user.id);

export const recordRenewalPayment = async ({ subscription, user, body, auditContext }) => sequelize.transaction(async (transaction) => {
  if (subscription.status === 'Cancelled') throw Object.assign(new Error('Cancelled subscriptions cannot record renewal payments.'), { statusCode: 409 });
  const periodKey = subscription.nextRenewalDate;
  const existing = await SubscriptionPayment.findOne({ where: { subscriptionId: subscription.id, renewalPeriodKey: periodKey }, transaction });
  if (existing) throw Object.assign(new Error('A payment has already been recorded for this renewal period.'), { statusCode: 409 });
  const amount = body.amount === undefined ? subscription.cost : body.amount;
  if (!Number.isFinite(Number(amount)) || Number(amount) <= 0) throw Object.assign(new Error('Payment amount must be positive.'), { statusCode: 400 });
  const expense = await createExpenseWithJournal({ category: subscription.category, expenseType: body.expenseType || 'Indirect', amount, expenseDate: body.expenseDate || todayDateOnly(), description: body.description || `${subscription.name} renewal - ${periodKey}`, isSubscription: false, expiryDate: null, subscriptionId: subscription.id, tenantId: user.tenantId }, transaction);
  const payment = await SubscriptionPayment.create({ subscriptionId: subscription.id, renewalPeriodKey: periodKey, expenseId: expense.id, recordedBy: user.id }, { transaction });
  const nextDate = addPeriod(periodKey, subscription.frequency, subscription.customIntervalDays);
  await subscription.update({ nextRenewalDate: nextDate, lastReviewedAt: new Date(), lastReviewedBy: user.id }, { transaction });
  await recordAuditEvent({ action: 'SUBSCRIPTION_PAYMENT_RECORDED', entityType: 'Subscription', entityId: subscription.id, description: `Renewal payment recorded for ${periodKey}.`, afterData: { payment, expense, nextRenewalDate: nextDate }, context: auditContext, transaction });
  return { payment, expense, nextRenewalDate: nextDate };
});

export const chooseRecipient = async (sub) => {
  if (sub.responsibleEmail) return { id: null, email: String(sub.responsibleEmail).trim(), username: null, recipientType: 'custom_email' };
  const ids = [sub.responsibleUserId, sub.createdBy].filter(Boolean);
  for (const id of ids) { const user = await User.findOne({ where: { id, status: USER_STATUSES.ACTIVE } }); if (user) return user; }
  return User.findOne({ where: { role: USER_ROLES.ADMIN, status: USER_STATUSES.ACTIVE }, order: [['id', 'ASC']] });
};

export const subscriptionAnalytics = async (tenantId) => {
  assertTenantId(tenantId);
  const rows = await tenantFindAll(Subscription, tenantId); const today = todayDateOnly();
  const totalsByCurrency = {}; const monthlyByCurrency = {}; const upcoming = [];
  for (const row of rows) {
    if (row.status === 'Cancelled') continue;
    totalsByCurrency[row.currency] = (totalsByCurrency[row.currency] || 0) + Number(row.cost);
    const monthly = Number(row.cost) / ({ Monthly: 1, Quarterly: 3, 'Half-Yearly': 6, Yearly: 12, Custom: Math.max(Number(row.customIntervalDays || 30) / 30, 1) }[row.frequency]);
    monthlyByCurrency[row.currency] = (monthlyByCurrency[row.currency] || 0) + monthly;
    const days = differenceInCalendarDays(row.nextRenewalDate, today); if (days <= 30) upcoming.push({ id: row.id, name: row.name, vendor: row.vendor, currency: row.currency, cost: Number(row.cost), nextRenewalDate: row.nextRenewalDate, daysUntilRenewal: days });
  }
  return { activeCount: rows.filter((r) => r.status === 'Active').length, totalsByCurrency, estimatedMonthlyByCurrency: monthlyByCurrency, upcomingRenewals: upcoming.sort((a, b) => a.daysUntilRenewal - b.daysUntilRenewal) };
};
