import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const Expense = sequelize.define('Expense', {
  id: {
    type: DataTypes.INTEGER,
    autoIncrement: true,
    primaryKey: true,
  },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id'
    }
  },
  category: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  expenseType: {
    type: DataTypes.ENUM('Direct', 'Indirect'),
    allowNull: false,
    defaultValue: 'Indirect',
  },
  amount: {
    type: DataTypes.DECIMAL(10, 2),
    allowNull: false,
  },
  expenseDate: {
    type: DataTypes.DATEONLY,
    allowNull: true,
  },
  description: {
    type: DataTypes.TEXT,
  },
  isSubscription: {
    type: DataTypes.BOOLEAN,
    allowNull: false,
    defaultValue: false,
  },
  expiryDate: {
    type: DataTypes.DATEONLY,
    allowNull: true,
  },
  lastExpiryReminderSentAt: {
    type: DataTypes.DATE,
    allowNull: true,
  },
  subscriptionId: { type: DataTypes.INTEGER, allowNull: true },
}, {
  timestamps: true,
});

export default Expense;
