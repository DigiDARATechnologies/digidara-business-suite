import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';
export const REMINDER_DEFAULTS = Object.freeze({ scope: 'tenant', invoiceRemindersEnabled: true, daysBeforeDue: 7, reminderOnDueDate: true, initialOverdueDays: 1, repeatOverdueIntervalDays: 3, maxOverdueReminders: 5, internalNotificationEnabled: true, customerEmailEnabled: true });
const ReminderConfiguration = sequelize.define('ReminderConfiguration', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id'
    }
  }, scope: { type: DataTypes.STRING(32), allowNull: false, defaultValue: 'tenant' },
  invoiceRemindersEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true }, daysBeforeDue: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 7 }, reminderOnDueDate: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true },
  initialOverdueDays: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 1 }, repeatOverdueIntervalDays: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 3 }, maxOverdueReminders: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 5 },
  internalNotificationEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true }, customerEmailEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true },
}, { timestamps: true, indexes: [{ unique: true, fields: ['tenantId', 'scope'], name: 'reminder_configurations_tenant_scope_unique' }] });
export default ReminderConfiguration;
