export const up = async (queryInterface, DataTypes) => {
  await queryInterface.createTable('UsageCounters', {
    id: {
      type: DataTypes.INTEGER,
      primaryKey: true,
      autoIncrement: true,
      allowNull: false,
    },
    tenantId: {
      type: DataTypes.INTEGER,
      allowNull: false,
      references: { model: 'Tenants', key: 'id' },
      onDelete: 'CASCADE',
      onUpdate: 'CASCADE',
    },
    featureKey: {
      type: DataTypes.STRING,
      allowNull: false,
    },
    value: {
      type: DataTypes.INTEGER,
      allowNull: false,
      defaultValue: 0,
    },
    periodStart: {
      type: DataTypes.DATE,
      allowNull: true,
    },
    periodEnd: {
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

  await queryInterface.addConstraint('UsageCounters', {
    fields: ['tenantId', 'featureKey', 'periodStart', 'periodEnd'],
    type: 'unique',
    name: 'uq_usagecounter_tenant_feature_period',
  });
};

export const down = async (queryInterface) => {
  await queryInterface.removeConstraint('UsageCounters', 'uq_usagecounter_tenant_feature_period');
  await queryInterface.dropTable('UsageCounters');
};
