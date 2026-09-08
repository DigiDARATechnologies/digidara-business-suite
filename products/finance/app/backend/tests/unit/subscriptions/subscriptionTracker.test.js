import test from 'node:test'; import assert from 'node:assert/strict';
import { deriveState, validateSubscription } from '../../../src/services/subscriptions/subscriptionService.js';
import { migrations } from '../../../src/config/migrations.js';
import { buildSubscriptionReminderCandidates, currentReminderSlot } from '../../../src/services/subscriptions/subscriptionReminderService.js';

const subscription = (overrides = {}) => ({ status: 'Active', nextRenewalDate: '2026-09-19', expiryDate: null, ...overrides });
test('subscription urgency is derived without mutating lifecycle status', () => {
  assert.deepEqual(deriveState(subscription(), [30, 7, 3, 1, 0], '2026-08-20'), { urgency: 'Expiring Soon', daysUntilRenewal: 30 });
  assert.equal(deriveState(subscription({ nextRenewalDate: '2026-08-20' }), [30, 7, 3, 1, 0], '2026-08-20').urgency, 'Pending Renewal');
  assert.equal(deriveState(subscription({ nextRenewalDate: '2026-08-19' }), [30, 7, 3, 1, 0], '2026-08-20').urgency, 'Pending Renewal');
  assert.equal(deriveState(subscription({ status: 'Paused' }), [30], '2026-08-20').urgency, 'Paused');
  assert.equal(deriveState(subscription({ status: 'Paused', expiryDate: '2026-08-19' }), [30], '2026-08-20').urgency, 'Expired');
});
test('subscription validation bounds currency, custom frequency, cost, and payment descriptors', () => {
  const valid = { name: 'Hosting', vendor: 'Vendor', category: 'Hosting', frequency: 'Monthly', cost: 100, currency: 'INR', startDate: '2026-08-20', nextRenewalDate: '2026-09-20', paymentMethod: 'Visa ending 1234', responsibleEmail: 'billing@example.com' };
  assert.equal(validateSubscription(valid), valid);
  assert.throws(() => validateSubscription({ ...valid, currency: 'AED' }), /INR or USD/);
  assert.throws(() => validateSubscription({ ...valid, frequency: 'Custom' }), /Custom interval/);
  assert.throws(() => validateSubscription({ ...valid, paymentMethod: '4111111111111111' }), /never a full card/);
  assert.throws(() => validateSubscription({ ...valid, cancellationNoticeDays: -1 }), /0 to 365/);
  assert.throws(() => validateSubscription({ ...valid, subscribedMobile: 'phone' }), /valid phone number/);
  assert.doesNotThrow(() => validateSubscription({ ...valid, subscribedMobile: '+91 98765 43210' }));
  assert.doesNotThrow(() => validateSubscription({ ...valid, responsibleEmail: 'shared@example.com' }));
  assert.doesNotThrow(() => validateSubscription({ ...valid, name: 'Second tool', responsibleEmail: 'shared@example.com' }));
  assert.doesNotThrow(() => validateSubscription({ ...valid, responsibleEmail: '', subscribedMobile: '+91 90000 00000' }));
});
test('subscription tracker migration is registered after completed agents', () => {
  const names = migrations.map(([name]) => name);
  assert.ok(names.indexOf('20260820000400-create-subscription-tracker.js') > names.indexOf('20260820000300-create-expense-extraction-agent.js'));
  assert.ok(names.indexOf('20260820000500-add-student-fee-reminders.js') > names.indexOf('20260820000400-create-subscription-tracker.js'));
});
test('cancellation deadline creates a distinct deterministic reminder candidate', () => {
  const candidates = buildSubscriptionReminderCandidates({ name: 'Hosting', vendor: 'Vendor', currency: 'INR', cost: 1000, nextRenewalDate: '2026-08-27', cancellationNoticeDays: 7 }, [30, 7, 3, 1, 0], '2026-08-20');
  assert.deepEqual(candidates.map((item) => item.kind), ['renewal', 'cancellation_deadline']);
  assert.equal(candidates[1].type, 'SUBSCRIPTION_CANCELLATION_DEADLINE');
  assert.match(candidates[1].message, /today to avoid/);
});
test('final three subscription days produce slot-specific reminder types', () => {
  const morning = buildSubscriptionReminderCandidates(subscription({ name: 'CRM', vendor: 'Vendor', currency: 'INR', cost: 500, nextRenewalDate: '2026-08-23' }), [3, 2, 1, 0], '2026-08-21', { slot: 'morning' });
  const evening = buildSubscriptionReminderCandidates(subscription({ name: 'CRM', vendor: 'Vendor', currency: 'INR', cost: 500, nextRenewalDate: '2026-08-23' }), [3, 2, 1, 0], '2026-08-21', { slot: 'evening' });
  assert.equal(morning[0].type, 'SUBSCRIPTION_RENEWAL_2_DAY_MORNING');
  assert.equal(evening[0].type, 'SUBSCRIPTION_RENEWAL_2_DAY_EVENING');
  assert.equal(morning[0].slot, 'morning');
});
test('subscription reminder slot follows the day part', () => {
  assert.equal(currentReminderSlot(new Date('2026-08-20T09:00:00')), 'morning');
  assert.equal(currentReminderSlot(new Date('2026-08-20T14:00:00')), 'afternoon');
  assert.equal(currentReminderSlot(new Date('2026-08-20T19:00:00')), 'evening');
});
test('expired subscription creates a current-day email reminder candidate', () => {
  const candidates = buildSubscriptionReminderCandidates(subscription({ name: 'Hosting', vendor: 'Vendor', currency: 'INR', cost: 1000, nextRenewalDate: '2026-09-20', expiryDate: '2026-08-19' }), [30, 7, 3, 2, 1, 0], '2026-08-20');
  assert.equal(candidates[0].kind, 'expired');
  assert.equal(candidates[0].type, 'SUBSCRIPTION_EXPIRED');
  assert.equal(candidates[0].scheduledDate, '2026-08-20');
  assert.match(candidates[0].message, /expired on 2026-08-19/);
});
