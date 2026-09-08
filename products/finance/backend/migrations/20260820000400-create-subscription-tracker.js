const hasTable = async (qi, name) => (await qi.showAllTables()).map(String).some((t) => t.toLowerCase() === name.toLowerCase());
const hasColumn = async (qi, table, column) => Object.hasOwn(await qi.describeTable(table), column);

export const up = async (qi, DataTypes) => {
  if (!await hasTable(qi, 'Subscriptions')) {
    await qi.createTable('Subscriptions', {
      id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
      name: { type: DataTypes.STRING(160), allowNull: false }, vendor: { type: DataTypes.STRING(160), allowNull: false }, category: { type: DataTypes.STRING(100), allowNull: false },
      frequency: { type: DataTypes.ENUM('Monthly', 'Quarterly', 'Half-Yearly', 'Yearly', 'Custom'), allowNull: false }, customIntervalDays: { type: DataTypes.INTEGER, allowNull: true },
      cost: { type: DataTypes.DECIMAL(12, 2), allowNull: false }, currency: { type: DataTypes.ENUM('INR', 'AED', 'USD'), allowNull: false, defaultValue: 'INR' },
      startDate: { type: DataTypes.DATEONLY, allowNull: false }, nextRenewalDate: { type: DataTypes.DATEONLY, allowNull: false }, expiryDate: { type: DataTypes.DATEONLY, allowNull: true },
      autoRenew: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: false }, paymentMethod: { type: DataTypes.STRING(100), allowNull: true },
      responsibleUserId: { type: DataTypes.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' }, department: { type: DataTypes.STRING(100), allowNull: true },
      status: { type: DataTypes.ENUM('Active', 'Paused', 'Cancelled'), allowNull: false, defaultValue: 'Active' }, remindersEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true },
      cancellationNoticeDays: { type: DataTypes.INTEGER, allowNull: true }, lastReviewedAt: { type: DataTypes.DATE, allowNull: true }, lastReviewedBy: { type: DataTypes.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
      notes: { type: DataTypes.TEXT, allowNull: true }, createdBy: { type: DataTypes.INTEGER, allowNull: false, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' },
      createdAt: { type: DataTypes.DATE, allowNull: false }, updatedAt: { type: DataTypes.DATE, allowNull: false },
    });
    await qi.addIndex('Subscriptions', ['status', 'nextRenewalDate'], { name: 'subscriptions_status_renewal_idx' });
    await qi.addIndex('Subscriptions', ['responsibleUserId'], { name: 'subscriptions_responsible_idx' });
  }
  if (!await hasTable(qi, 'SubscriptionReminderConfigurations')) {
    await qi.createTable('SubscriptionReminderConfigurations', {
      id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true }, scope: { type: DataTypes.STRING(32), allowNull: false, defaultValue: 'global', unique: true },
      enabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true }, reminderOffsets: { type: DataTypes.JSON, allowNull: false }, internalNotificationEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true }, emailEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: false },
      createdAt: { type: DataTypes.DATE, allowNull: false }, updatedAt: { type: DataTypes.DATE, allowNull: false },
    });
  }
  if (!await hasColumn(qi, 'Expenses', 'subscriptionId')) await qi.addColumn('Expenses', 'subscriptionId', { type: DataTypes.INTEGER, allowNull: true, references: { model: 'Subscriptions', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' });
  if (!await hasTable(qi, 'SubscriptionPayments')) {
    await qi.createTable('SubscriptionPayments', {
      id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true }, subscriptionId: { type: DataTypes.INTEGER, allowNull: false, references: { model: 'Subscriptions', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' },
      renewalPeriodKey: { type: DataTypes.STRING(32), allowNull: false }, expenseId: { type: DataTypes.INTEGER, allowNull: false, unique: true, references: { model: 'Expenses', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' }, recordedBy: { type: DataTypes.INTEGER, allowNull: false, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' },
      createdAt: { type: DataTypes.DATE, allowNull: false }, updatedAt: { type: DataTypes.DATE, allowNull: false },
    });
    await qi.addIndex('SubscriptionPayments', ['subscriptionId', 'renewalPeriodKey'], { unique: true, name: 'subscription_payments_period_unique' });
  }
};

export const down = async (qi) => {
  if (await hasTable(qi, 'SubscriptionPayments')) await qi.dropTable('SubscriptionPayments');
  if (await hasColumn(qi, 'Expenses', 'subscriptionId')) await qi.removeColumn('Expenses', 'subscriptionId');
  if (await hasTable(qi, 'SubscriptionReminderConfigurations')) await qi.dropTable('SubscriptionReminderConfigurations');
  if (await hasTable(qi, 'Subscriptions')) await qi.dropTable('Subscriptions');
};
