import ReminderConfiguration, { REMINDER_DEFAULTS } from '../../models/ReminderConfiguration.js';
export const getReminderConfiguration = async () => {
  const [record] = await ReminderConfiguration.findOrCreate({ where: { scope: 'global' }, defaults: REMINDER_DEFAULTS });
  if (Number(record.daysBeforeDue) < REMINDER_DEFAULTS.daysBeforeDue) {
    await record.update({ daysBeforeDue: REMINDER_DEFAULTS.daysBeforeDue });
  }
  return record;
};
const integerRange = (value, name, min, max) => { const parsed = Number(value); if (!Number.isInteger(parsed) || parsed < min || parsed > max) throw Object.assign(new Error(`${name} must be an integer from ${min} to ${max}.`), { statusCode: 400 }); return parsed; };
export const validateReminderConfiguration = (input) => ({
  invoiceRemindersEnabled: Boolean(input.invoiceRemindersEnabled), daysBeforeDue: integerRange(input.daysBeforeDue, 'Days before due', 0, 90), reminderOnDueDate: Boolean(input.reminderOnDueDate),
  initialOverdueDays: integerRange(input.initialOverdueDays, 'Initial overdue days', 1, 90), repeatOverdueIntervalDays: integerRange(input.repeatOverdueIntervalDays, 'Repeat overdue interval', 1, 90),
  maxOverdueReminders: integerRange(input.maxOverdueReminders, 'Maximum overdue reminders', 1, 50), internalNotificationEnabled: Boolean(input.internalNotificationEnabled), customerEmailEnabled: Boolean(input.customerEmailEnabled),
});
