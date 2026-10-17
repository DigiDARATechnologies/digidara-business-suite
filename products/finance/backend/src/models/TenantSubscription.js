import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const TenantSubscription = sequelize.define('TenantSubscription', {
  id: {
    type: DataTypes.INTEGER,
    primaryKey: true,
    autoIncrement: true,
  },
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
    type: DataTypes.ENUM('PENDING', 'ACTIVE', 'TRIALING', 'PASTDUE', 'CANCELLED', 'EXPIRED'),
    allowNull: false,
    defaultValue: 'PENDING',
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
  providerSubscriptionId: {
    type: DataTypes.STRING,
    allowNull: true,
  },
  currentPeriodStart: {
    type: DataTypes.DATE,
    allowNull: true,
  },
  currentPeriodEnd: {
    type: DataTypes.DATE,
    allowNull: true,
  },
  // Plan chosen at checkout; applied by the "subscription.charged" webhook.
  pendingPlanId: {
    type: DataTypes.INTEGER,
    allowNull: true,
  },
  cancelAtPeriodEnd: {
    type: DataTypes.BOOLEAN,
    allowNull: false,
    defaultValue: false,
  },
  // audit fields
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
}, {
  tableName: 'TenantSubscriptions',
  timestamps: true,
});

export default TenantSubscription;
