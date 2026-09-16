// migrations/20260920000100-create-feature-entitlements.js
export const up = async (queryInterface, DataTypes) => {
  await queryInterface.createTable('FeatureEntitlements', {
    id: {
      type: DataTypes.INTEGER,
      primaryKey: true,
      autoIncrement: true,
      allowNull: false,
    },
    planId: {
      type: DataTypes.INTEGER,
      allowNull: false,
      references: { model: 'SaaSPlans', key: 'id' },
      onDelete: 'CASCADE',
      onUpdate: 'CASCADE',
    },
    featureKey: {
      type: DataTypes.STRING,
      allowNull: false,
    },
    hardLimit: {
      type: DataTypes.INTEGER,
      allowNull: true,
    },
    softLimit: {
      type: DataTypes.INTEGER,
      allowNull: true,
    },
    resetInterval: {
      type: DataTypes.ENUM('none', 'daily', 'monthly'),
      allowNull: false,
      defaultValue: 'none',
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
  // unique constraint on planId + featureKey
  await queryInterface.addConstraint('FeatureEntitlements', {
    fields: ['planId', 'featureKey'],
    type: 'unique',
    name: 'uq_featureentitlement_plan_feature',
  });
};

export const down = async (queryInterface, DataTypes) => {
  await queryInterface.removeConstraint('FeatureEntitlements', 'uq_featureentitlement_plan_feature');
  await queryInterface.dropTable('FeatureEntitlements');
};
