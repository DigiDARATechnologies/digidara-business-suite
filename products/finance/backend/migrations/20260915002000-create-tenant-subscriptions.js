import { DataTypes } from 'sequelize';

export const up = async (queryInterface, DataTypes) => {
  // Create TenantSubscriptions table if it does not exist
  const tables = await queryInterface.showAllTables();
  const exists = tables.map(String).some(t => t.toLowerCase() === 'tenantsubscriptions');
  if (!exists) {
    await queryInterface.createTable('TenantSubscriptions', {
      id: { type: DataTypes.INTEGER, primaryKey: true, autoIncrement: true },
      tenantId: {
        type: DataTypes.INTEGER,
        allowNull: false,
        references: { model: 'Tenants', key: 'id' },
        onUpdate: 'CASCADE',
        onDelete: 'CASCADE',
      },
      planId: {
        type: DataTypes.INTEGER,
        allowNull: false,
        references: { model: 'SaaSPlans', key: 'id' },
        onUpdate: 'CASCADE',
        onDelete: 'RESTRICT',
      },
      status: {
        type: DataTypes.ENUM('ACTIVE', 'TRIALING', 'PASTDUE', 'CANCELLED', 'EXPIRED'),
        allowNull: false,
        defaultValue: 'ACTIVE',
      },
      startDate: {
        type: DataTypes.DATE,
        allowNull: false,
        defaultValue: DataTypes.NOW,
      },
      endDate: {
        type: DataTypes.DATE,
        allowNull: true,
      },
      createdAt: {
        type: DataTypes.DATE,
        allowNull: false,
        defaultValue: DataTypes.NOW,
      },
      updatedAt: {
        type: DataTypes.DATE,
        allowNull: false,
        defaultValue: DataTypes.NOW,
      },
    });
  }
};

export const down = async (queryInterface, DataTypes) => {
  const tables = await queryInterface.showAllTables();
  const exists = tables.map(String).some(t => t.toLowerCase() === 'tenantsubscriptions');
  if (exists) {
    await queryInterface.dropTable('TenantSubscriptions');
  }
};
