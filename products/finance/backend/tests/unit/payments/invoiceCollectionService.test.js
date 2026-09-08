import assert from 'node:assert/strict'; import test from 'node:test';
import { evaluateInvoiceReminder, buildReminderMessage, formatInvoiceCurrency } from '../../../src/services/payments/invoiceCollectionService.js';
import { differenceInCalendarDays } from '../../../src/services/payments/reminderDateService.js';
import { validateReminderConfiguration } from '../../../src/services/settings/reminderConfigurationService.js';

const config = { invoiceRemindersEnabled: true, daysBeforeDue: 7, reminderOnDueDate: true, initialOverdueDays: 1, repeatOverdueIntervalDays: 3, maxOverdueReminders: 5 };
const invoice = (overrides = {}) => ({ invoiceStatus: 'Sent', paymentStatus: 'Unpaid', dueDate: '2026-08-22', invoiceNumber: 'INV-102', currency: 'USD', clientName: 'ABC LLC', ...overrides });
const evaluate = (overrides = {}, balanceDue = 5000, today = '2026-08-19', configuration = config) => evaluateInvoiceReminder({ invoice: invoice(overrides), balanceDue, today, configuration });

test('DATEONLY arithmetic is timezone-independent', () => assert.equal(differenceInCalendarDays('2026-08-20', '2026-08-19'), 1));
test('evaluates every day inside the configured due-soon window and the due date', () => {
  assert.equal(evaluate({}, 5000, '2026-08-19').reminderType, 'INVOICE_DUE_SOON');
  assert.equal(evaluate({}, 5000, '2026-08-20').reminderType, 'INVOICE_DUE_SOON');
  assert.equal(evaluate({}, 5000, '2026-08-21').reminderType, 'INVOICE_DUE_SOON');
  assert.equal(evaluate({}, 5000, '2026-08-15').reminderType, 'INVOICE_DUE_SOON');
  assert.equal(evaluate({}, 5000, '2026-08-14'), null);
  assert.equal(evaluate({}, 5000, '2026-08-22').reminderType, 'INVOICE_DUE_TODAY');
});
test('evaluates initial and repeating overdue reminders through the configured maximum', () => {
  assert.equal(evaluate({}, 5000, '2026-08-23').reminderType, 'INVOICE_OVERDUE');
  assert.equal(evaluate({}, 5000, '2026-08-26').reminderType, 'INVOICE_OVERDUE');
  assert.equal(evaluate({}, 5000, '2026-08-24'), null);
  assert.equal(evaluate({}, 5000, '2026-09-07'), null);
});
test('ignores paid, cancelled, draft, and zero-outstanding invoices', () => {
  assert.equal(evaluate({ paymentStatus: 'Paid' }), null); assert.equal(evaluate({ invoiceStatus: 'Cancelled' }), null); assert.equal(evaluate({ invoiceStatus: 'Draft' }), null); assert.equal(evaluate({}, 0), null);
});
test('respects disabled reminders and different configuration values', () => {
  assert.equal(evaluate({}, 5000, '2026-08-19', { ...config, invoiceRemindersEnabled: false }), null);
  assert.equal(evaluate({}, 5000, '2026-08-20', { ...config, daysBeforeDue: 2 }).reminderType, 'INVOICE_DUE_SOON');
  assert.equal(evaluate({}, 5000, '2026-08-19', { ...config, daysBeforeDue: 2 }), null);
  assert.equal(evaluate({}, 5000, '2026-08-21', { ...config, daysBeforeDue: 0 }), null);
});
test('partial-payment message uses remaining balance and persisted currency', () => {
  const evaluated = evaluate({ paymentStatus: 'Partial' }); const content = buildReminderMessage({ invoice: invoice({ paymentStatus: 'Partial' }), balanceDue: 1500, evaluation: evaluated });
  assert.equal(content.notificationType, 'INVOICE_PARTIALLY_PAID'); assert.match(content.message, /partially paid/); assert.match(content.message, /1,500\.00/); assert.match(content.message, /\$/);
  assert.match(formatInvoiceCurrency(3200, 'INR'), /3,200\.00/);
});
test('validates configuration ranges', () => {
  assert.throws(() => validateReminderConfiguration({ ...config, internalNotificationEnabled: true, customerEmailEnabled: true, daysBeforeDue: -1 }), /0 to 90/);
  assert.throws(() => validateReminderConfiguration({ ...config, internalNotificationEnabled: true, customerEmailEnabled: true, repeatOverdueIntervalDays: 0 }), /1 to 90/);
  assert.equal(validateReminderConfiguration({ ...config, internalNotificationEnabled: true, customerEmailEnabled: false }).customerEmailEnabled, false);
});
