const CONFIG_TABLES = [
  { table: 'ReminderConfigurations', index: 'reminder_configurations_tenant_scope_unique', defaults: { invoiceRemindersEnabled: true, daysBeforeDue: 7, reminderOnDueDate: true, initialOverdueDays: 1, repeatOverdueIntervalDays: 3, maxOverdueReminders: 5, internalNotificationEnabled: true, customerEmailEnabled: true } },
  { table: 'SubscriptionReminderConfigurations', index: 'subscription_reminder_configurations_tenant_scope_unique', defaults: { enabled: true, reminderOffsets: JSON.stringify([30, 7, 3, 2, 1, 0]), internalNotificationEnabled: true, emailEnabled: true } },
];

const columnNames = (index) => (index.fields || []).map((field) => String(field.attribute || field.name || '').toLowerCase());

const removeLegacyScopeIndexes = async (queryInterface, table) => {
  const indexes = await queryInterface.showIndex(table);
  for (const index of indexes) {
    if (index.unique && columnNames(index).length === 1 && columnNames(index)[0] === 'scope') await queryInterface.removeIndex(table, index.name);
  }
};

const ensureTenantScopeIndex = async (queryInterface, table, index) => {
  const indexes = await queryInterface.showIndex(table);
  const exists = indexes.some((item) => item.name === index || (item.unique && columnNames(item).join(',') === 'tenantid,scope'));
  if (!exists) await queryInterface.addIndex(table, ['tenantId', 'scope'], { unique: true, name: index });
};

const copyLegacyConfigurationToTenants = async (queryInterface, table, columns, defaults) => {
  const [tenants] = await queryInterface.sequelize.query('SELECT id FROM Tenants ORDER BY id ASC');
  const [legacyRows] = await queryInterface.sequelize.query(`SELECT * FROM ${table} WHERE scope = 'global' ORDER BY id ASC LIMIT 1`);
  const legacy = legacyRows[0] || null;

  for (const tenant of tenants) {
    const [existing] = await queryInterface.sequelize.query(`SELECT id FROM ${table} WHERE tenantId = :tenantId AND scope = 'tenant' LIMIT 1`, { replacements: { tenantId: tenant.id } });
    if (existing.length) continue;
    const copiedSettings = Object.fromEntries(Object.keys(defaults).map((key) => {
      const value = legacy?.[key] ?? defaults[key];
      return [key, value && typeof value === 'object' ? JSON.stringify(value) : value];
    }));
    const values = {
      tenantId: tenant.id,
      scope: 'tenant',
      ...copiedSettings,
      createdAt: new Date(),
      updatedAt: new Date(),
    };
    const fields = Object.keys(values).filter((key) => columns[key]);
    const quotedFields = fields.map((field) => `\`${field}\``).join(', ');
    const placeholders = fields.map((field) => `:${field}`).join(', ');
    await queryInterface.sequelize.query(`INSERT INTO \`${table}\` (${quotedFields}) VALUES (${placeholders})`, {
      replacements: Object.fromEntries(fields.map((field) => [field, values[field]])),
    });
  }
  await queryInterface.bulkDelete(table, { scope: 'global' });
};

export const up = async (queryInterface, DataTypes) => {
  for (const { table, index, defaults } of CONFIG_TABLES) {
    const columns = await queryInterface.describeTable(table);
    if (!columns.tenantId) await queryInterface.addColumn(table, 'tenantId', { type: DataTypes.INTEGER, allowNull: true, references: { model: 'Tenants', key: 'id' } });
    await removeLegacyScopeIndexes(queryInterface, table);
    await copyLegacyConfigurationToTenants(queryInterface, table, await queryInterface.describeTable(table), defaults);
    await queryInterface.changeColumn(table, 'tenantId', { type: DataTypes.INTEGER, allowNull: false, references: { model: 'Tenants', key: 'id' } });
    await queryInterface.changeColumn(table, 'scope', { type: DataTypes.STRING(32), allowNull: false, defaultValue: 'tenant' });
    await ensureTenantScopeIndex(queryInterface, table, index);
  }
};

export const down = async (queryInterface) => {
  for (const { table, index } of CONFIG_TABLES) {
    try { await queryInterface.removeIndex(table, index); } catch { /* The index may not exist after an interrupted migration. */ }
  }
};
