import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';
export const SUBSCRIPTION_FREQUENCIES = ['Monthly', 'Quarterly', 'Half-Yearly', 'Yearly', 'Custom'];
export const SUBSCRIPTION_STATUSES = ['Active', 'Paused', 'Cancelled'];
const Subscription = sequelize.define('Subscription', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id'
    }
  }, name: { type: DataTypes.STRING(160), allowNull: false }, vendor: { type: DataTypes.STRING(160), allowNull: false }, category: { type: DataTypes.STRING(100), allowNull: false },
  frequency: { type: DataTypes.ENUM(...SUBSCRIPTION_FREQUENCIES), allowNull: false }, customIntervalDays: { type: DataTypes.INTEGER, allowNull: true }, cost: { type: DataTypes.DECIMAL(12, 2), allowNull: false }, currency: { type: DataTypes.ENUM('INR', 'AED', 'USD'), allowNull: false, defaultValue: 'INR' },
  startDate: { type: DataTypes.DATEONLY, allowNull: false }, nextRenewalDate: { type: DataTypes.DATEONLY, allowNull: false }, expiryDate: { type: DataTypes.DATEONLY, allowNull: true }, autoRenew: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: false }, paymentMethod: DataTypes.STRING(100),
  responsibleUserId: DataTypes.INTEGER, responsibleEmail: { type: DataTypes.STRING(254), allowNull: true, validate: { isEmail: true } }, subscribedMobile: { type: DataTypes.STRING(32), allowNull: true }, department: DataTypes.STRING(100), status: { type: DataTypes.ENUM(...SUBSCRIPTION_STATUSES), allowNull: false, defaultValue: 'Active' }, remindersEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true }, cancellationNoticeDays: DataTypes.INTEGER,
  lastReviewedAt: DataTypes.DATE, lastReviewedBy: DataTypes.INTEGER, notes: DataTypes.TEXT, createdBy: { type: DataTypes.INTEGER, allowNull: false },
}, { timestamps: true });
export default Subscription;
