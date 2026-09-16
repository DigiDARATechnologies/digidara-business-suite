import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const UsageCounter = sequelize.define('UsageCounter', {
  id: {
    type: DataTypes.INTEGER,
    primaryKey: true,
    autoIncrement: true,
  },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id',
    },
    onDelete: 'CASCADE',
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
}, {
  tableName: 'UsageCounters',
  timestamps: true,
  indexes: [
    {
      unique: true,
      fields: ['tenantId', 'featureKey', 'periodStart', 'periodEnd'],
      name: 'uq_usagecounter_tenant_feature_period'
    }
  ]
});

export default UsageCounter;
