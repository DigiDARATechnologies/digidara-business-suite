import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const InvoiceSetting = sequelize.define('InvoiceSetting', {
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
  prefix: {
    type: DataTypes.STRING,
    allowNull: false,
    defaultValue: 'INV',
  },
  paymentTerms: {
    type: DataTypes.STRING,
    allowNull: false,
    defaultValue: '30',
  },
  currency: {
    type: DataTypes.STRING,
    allowNull: false,
    defaultValue: 'INR',
  },
  footerNotes: {
    type: DataTypes.TEXT,
    allowNull: true,
    defaultValue: 'Thank you for your business. Please pay within the due date.',
  },
}, {
  timestamps: true,
});

export default InvoiceSetting;
