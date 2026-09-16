const tableExists = async (queryInterface, name) => (await queryInterface.showAllTables()).map(String).some((table) => table.toLowerCase() === name.toLowerCase());

export const up = async (queryInterface, DataTypes) => {
  const invoiceColumns = await queryInterface.describeTable('Invoices');
  if (!invoiceColumns.createdBy) {
    await queryInterface.addColumn('Invoices', 'createdBy', { type: DataTypes.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' });
    await queryInterface.addIndex('Invoices', ['createdBy'], { name: 'invoices_created_by_idx' });
  }

  if (!await tableExists(queryInterface, 'ReminderConfigurations')) {
    await queryInterface.createTable('ReminderConfigurations', {
      id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
      scope: { type: DataTypes.STRING(32), allowNull: false, defaultValue: 'global', unique: true },
      invoiceRemindersEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true },
      daysBeforeDue: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 7 },
      reminderOnDueDate: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true },
      initialOverdueDays: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 1 },
      repeatOverdueIntervalDays: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 3 },
      maxOverdueReminders: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 5 },
      internalNotificationEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true },
      customerEmailEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true },
      createdAt: { type: DataTypes.DATE, allowNull: false }, updatedAt: { type: DataTypes.DATE, allowNull: false },
    });
    await queryInterface.bulkInsert('ReminderConfigurations', [{ scope: 'global', invoiceRemindersEnabled: true, daysBeforeDue: 7, reminderOnDueDate: true, initialOverdueDays: 1, repeatOverdueIntervalDays: 3, maxOverdueReminders: 5, internalNotificationEnabled: true, customerEmailEnabled: true, createdAt: new Date(), updatedAt: new Date() }]);
  }

  if (!await tableExists(queryInterface, 'Notifications')) {
    await queryInterface.createTable('Notifications', {
      id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
      userId: { type: DataTypes.INTEGER, allowNull: false, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'CASCADE' },
      type: { type: DataTypes.STRING(64), allowNull: false }, title: { type: DataTypes.STRING(255), allowNull: false }, message: { type: DataTypes.TEXT, allowNull: false },
      entityType: { type: DataTypes.STRING(64), allowNull: true }, entityId: { type: DataTypes.STRING(64), allowNull: true },
      isRead: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: false }, readAt: { type: DataTypes.DATE, allowNull: true },
      createdAt: { type: DataTypes.DATE, allowNull: false }, updatedAt: { type: DataTypes.DATE, allowNull: false },
    });
    await queryInterface.addIndex('Notifications', ['userId', 'isRead', 'createdAt'], { name: 'notifications_user_unread_created_idx' });
  }

  if (!await tableExists(queryInterface, 'ReminderOccurrences')) {
    await queryInterface.createTable('ReminderOccurrences', {
      id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true }, reminderType: { type: DataTypes.STRING(64), allowNull: false },
      entityType: { type: DataTypes.STRING(64), allowNull: false }, entityId: { type: DataTypes.STRING(64), allowNull: false },
      recipientType: { type: DataTypes.STRING(32), allowNull: false }, destination: { type: DataTypes.STRING(255), allowNull: false },
      scheduledDate: { type: DataTypes.DATEONLY, allowNull: false }, channel: { type: DataTypes.STRING(32), allowNull: false },
      sentAt: { type: DataTypes.DATE, allowNull: true }, status: { type: DataTypes.STRING(32), allowNull: false, defaultValue: 'reserved' },
      errorMessage: { type: DataTypes.TEXT, allowNull: true }, attemptCount: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 0 },
      createdAt: { type: DataTypes.DATE, allowNull: false }, updatedAt: { type: DataTypes.DATE, allowNull: false },
    });
    await queryInterface.addIndex('ReminderOccurrences', ['entityType', 'entityId', 'reminderType', 'scheduledDate', 'recipientType', 'destination', 'channel'], { name: 'reminder_occurrences_dedupe_uq', unique: true });
  }
};

export const down = async (queryInterface) => {
  for (const table of ['ReminderOccurrences', 'Notifications', 'ReminderConfigurations']) if (await tableExists(queryInterface, table)) await queryInterface.dropTable(table);
  const columns = await queryInterface.describeTable('Invoices');
  if (columns.createdBy) { try { await queryInterface.removeIndex('Invoices', 'invoices_created_by_idx'); } catch {} await queryInterface.removeColumn('Invoices', 'createdBy'); }
};
