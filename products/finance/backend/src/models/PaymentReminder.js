import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const PaymentReminder = sequelize.define('PaymentReminder', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },

  invoiceId: {
    type: DataTypes.INTEGER,
    allowNull: false,
  },

  recipientEmail: {
    type: DataTypes.STRING,
    allowNull: false,
  },

  recipientName: {
    type: DataTypes.STRING,
    allowNull: true,
  },

  tier: {
    type: DataTypes.ENUM('upcoming', 'polite', 'firm', 'final_notice'),
    allowNull: false,
  },

  daysOverdue: {
    type: DataTypes.INTEGER,
    allowNull: false,
  },

  sentAt: {
    type: DataTypes.DATE,
    allowNull: false,
    defaultValue: DataTypes.NOW,
  },

  status: {
    type: DataTypes.ENUM('sent', 'failed'),
    allowNull: false,
    defaultValue: 'sent',
    comment: 'sent means the SMTP provider accepted the message; it does not confirm inbox delivery',
  },

  errorMessage: {
    type: DataTypes.TEXT,
    allowNull: true,
  },

  sentBy: {
    type: DataTypes.ENUM('agent', 'human'),
    allowNull: false,
    defaultValue: 'agent',
  },
}, {
  timestamps: true,
});

export default PaymentReminder;
