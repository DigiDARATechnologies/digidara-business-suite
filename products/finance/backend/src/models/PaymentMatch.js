import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const PaymentMatch = sequelize.define('PaymentMatch', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },

  paymentId: {
    type: DataTypes.INTEGER,
    allowNull: false,
  },

  matchedInvoiceId: {
    type: DataTypes.INTEGER,
    allowNull: true,
  },

  // JSON array of { invoiceId, score, invoiceNumber, amount, balanceDue, confidence }
  candidateInvoiceIds: {
    type: DataTypes.JSON,
    allowNull: true,
  },

  confidence: {
    type: DataTypes.ENUM('high', 'medium', 'low'),
    allowNull: false,
  },

  status: {
    type: DataTypes.ENUM('auto_matched', 'needs_review', 'confirmed', 'dismissed'),
    allowNull: false,
    defaultValue: 'needs_review',
  },

  matchedBy: {
    type: DataTypes.ENUM('agent', 'human'),
    allowNull: true,
  },

  reviewedBy: {
    type: DataTypes.INTEGER,
    allowNull: true,
  },

  agentScore: {
    type: DataTypes.DECIMAL(5, 2),
    allowNull: true,
  },

  notes: {
    type: DataTypes.TEXT,
    allowNull: true,
  },
}, {
  timestamps: true,
});

export default PaymentMatch;
