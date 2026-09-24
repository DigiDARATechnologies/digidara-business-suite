import { DataTypes } from 'sequelize';

/**
 * Migration to enforce NOT NULL constraint on tenantId for all tenant-owned tables.
 * This ensures rows cannot exist without an associated tenant, preventing orphaned data.
 */
export const up = async (queryInterface, Sequelize) => {
  // Disable strict zero‑date mode to allow cleaning existing zero dates
  await queryInterface.sequelize.query('SET SESSION sql_mode = REPLACE(@@sql_mode, "NO_ZERO_DATE", "");');
  const tables = [
    'Users',
    'Clients',
    'Students',
    'Projects',
    'Contracts',
    'Invoices',
    'Payments',
    'Expenses',
    'Subscriptions',
    'AuditLogs',
    'CompanyProfiles',
    'ReminderConfigurations',
    'ContractTemplates',
    'UsageCounters',
    'TenantInvitations',
    'TenantSubscriptions',
    'Accounts',
    'JournalEntries',
  ];
  for (const table of tables) {
    const exists = await queryInterface.tableExists(table);
    if (!exists) continue;
    const columns = await queryInterface.describeTable(table);
    if (!columns.tenantId) continue;
    // Backfill any zero dates in startDate columns to a safe default before any update
    if (columns.startDate) {
      await queryInterface.sequelize.query(`UPDATE \`${table}\` SET startDate = CURRENT_DATE WHERE startDate = '0000-00-00' OR startDate = '0000-00-00 00:00:00';`);
    }
    // Backfill any NULL tenantId values with the default tenant (id = 1)
    await queryInterface.sequelize.query(`UPDATE \`${table}\` SET tenantId = COALESCE(tenantId,1) WHERE tenantId IS NULL;`);
    await queryInterface.changeColumn(table, 'tenantId', {
      type: Sequelize.INTEGER,
      allowNull: false,
      references: { model: 'Tenants', key: 'id' },
      onUpdate: 'CASCADE',
      onDelete: 'RESTRICT',
    });
  }
};

export const down = async (queryInterface, Sequelize) => {
  const tables = [
    'Users',
    'Clients',
    'Students',
    'Projects',
    'Contracts',
    'Invoices',
    'Payments',
    'Expenses',
    'Subscriptions',
    'AuditLogs',
    'CompanyProfiles',
    'ReminderConfigurations',
    'ContractTemplates',
    'UsageCounters',
    'TenantInvitations',
    'TenantSubscriptions',
    'Accounts',
    'JournalEntries',
  ];
  for (const table of tables) {
    const exists = await queryInterface.tableExists(table);
    if (!exists) continue;
    const columns = await queryInterface.describeTable(table);
    if (!columns.tenantId) continue;
    await queryInterface.changeColumn(table, 'tenantId', {
      type: Sequelize.INTEGER,
      allowNull: true,
      references: { model: 'Tenants', key: 'id' },
      onUpdate: 'CASCADE',
      onDelete: 'SET NULL',
    });
  }
};
