import { DataTypes } from 'sequelize';

export const up = async (queryInterface, Sequelize) => {
  const defaultTenantId = 1;

  // 1. Add tenantId to Accounts and JournalEntries
  const tables = ['Accounts', 'JournalEntries'];
  for (const table of tables) {
    const tableExists = await queryInterface.tableExists(table);
    if (tableExists) {
      await queryInterface.addColumn(table, 'tenantId', {
        type: Sequelize.INTEGER,
        allowNull: true
      });

      // Backfill
      await queryInterface.sequelize.query(
        `UPDATE ${table} SET tenantId = ${defaultTenantId} WHERE tenantId IS NULL;`
      );

      // Add constraints
      await queryInterface.changeColumn(table, 'tenantId', {
        type: Sequelize.INTEGER,
        allowNull: false,
        references: {
          model: 'Tenants',
          key: 'id'
        },
        onUpdate: 'CASCADE',
        onDelete: 'RESTRICT'
      });
    }
  }

  // 2. Fix Unique Constraints on Accounts
  // Accounts usually have unique code and unique name globally.
  // We need to drop those and make them unique per tenant.
  try {
    await queryInterface.removeConstraint('Accounts', 'name');
    await queryInterface.removeConstraint('Accounts', 'code');
  } catch (e) {
    // Some dialects use index instead of constraint
    try {
      await queryInterface.removeIndex('Accounts', 'name');
      await queryInterface.removeIndex('Accounts', 'code');
    } catch (err) {
      // Ignore if they don't exist
    }
  }

  // Add composite unique indexes
  await queryInterface.addIndex('Accounts', ['tenantId', 'name'], {
    unique: true,
    name: 'Accounts_tenantId_name_unique'
  });
  
  await queryInterface.addIndex('Accounts', ['tenantId', 'code'], {
    unique: true,
    name: 'Accounts_tenantId_code_unique'
  });
};

export const down = async (queryInterface, Sequelize) => {
  // Remove composite indexes
  await queryInterface.removeIndex('Accounts', 'Accounts_tenantId_name_unique');
  await queryInterface.removeIndex('Accounts', 'Accounts_tenantId_code_unique');

  // Restore global indexes (best effort)
  await queryInterface.addIndex('Accounts', ['name'], { unique: true });
  await queryInterface.addIndex('Accounts', ['code'], { unique: true });

  const tables = ['Accounts', 'JournalEntries'];
  for (const table of tables) {
    const tableExists = await queryInterface.tableExists(table);
    if (tableExists) {
      await queryInterface.removeColumn(table, 'tenantId');
    }
  }
};
