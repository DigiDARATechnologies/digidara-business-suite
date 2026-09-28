import { DataTypes } from 'sequelize';

export const up = async (queryInterface, Sequelize) => {
  // 1. Create Tenants Table
  await queryInterface.createTable('Tenants', {
    id: {
      allowNull: false,
      autoIncrement: true,
      primaryKey: true,
      type: Sequelize.INTEGER
    },
    name: {
      type: Sequelize.STRING,
      allowNull: false
    },
    slug: {
      type: Sequelize.STRING,
      allowNull: false,
      unique: true
    },
    status: {
      type: Sequelize.ENUM('Active', 'Suspended'),
      allowNull: false,
      defaultValue: 'Active'
    },
    createdAt: {
      allowNull: false,
      type: Sequelize.DATE
    },
    updatedAt: {
      allowNull: false,
      type: Sequelize.DATE
    }
  });

  // 2. Insert Default Tenant for existing data
  await queryInterface.sequelize.query(
    `INSERT INTO Tenants (name, slug, status, createdAt, updatedAt) VALUES ('DigiDARA Default', 'digidara-default', 'Active', NOW(), NOW());`
  );
  const defaultTenantId = 1;

  // 3. Add tenantId to all Root Entities
  const rootEntities = [
    'Users', 'Clients', 'Students', 'Projects', 'Contracts',
    'Invoices', 'Payments', 'Expenses', 'Subscriptions',
    'AuditLogs', 'CompanyProfiles', 'ReminderConfigurations',
    'ContractTemplates'
  ];

  for (const table of rootEntities) {
    const tableExists = await queryInterface.tableExists(table);
    if (tableExists) {
      await queryInterface.addColumn(table, 'tenantId', {
        type: Sequelize.INTEGER,
        allowNull: true
      });

      // 4. Backfill existing records
      await queryInterface.sequelize.query(
        `UPDATE ${table} SET tenantId = ${defaultTenantId} WHERE tenantId IS NULL;`
      );

      // 5. Apply NOT NULL constraint and foreign key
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

  const paymentIndexes = await queryInterface.showIndex('Payments');
  if (!paymentIndexes.some((index) => index.name === 'payments_tenant_idempotency_key_uq')) {
    await queryInterface.addIndex('Payments', ['tenantId', 'idempotencyKey'], { name: 'payments_tenant_idempotency_key_uq', unique: true });
  }
};

export const down = async (queryInterface, Sequelize) => {
  const rootEntities = [
    'Users', 'Clients', 'Students', 'Projects', 'Contracts',
    'Invoices', 'Payments', 'Expenses', 'Subscriptions',
    'AuditLogs', 'CompanyProfiles', 'ReminderConfigurations',
    'ContractTemplates'
  ];

  for (const table of rootEntities) {
    const tableExists = await queryInterface.tableExists(table);
    if (tableExists) {
      await queryInterface.removeColumn(table, 'tenantId');
    }
  }

  await queryInterface.dropTable('Tenants');
};
