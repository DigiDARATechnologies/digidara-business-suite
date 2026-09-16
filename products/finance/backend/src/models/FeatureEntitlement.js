import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const FeatureEntitlement = sequelize.define('FeatureEntitlement', {
  id: {
    type: DataTypes.INTEGER,
    primaryKey: true,
    autoIncrement: true,
  },
  planId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'SaaSPlans',
      key: 'id',
    },
    onDelete: 'CASCADE',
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
}, {
  tableName: 'FeatureEntitlements',
  timestamps: true,
});

export default FeatureEntitlement;
