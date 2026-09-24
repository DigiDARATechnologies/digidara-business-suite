import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const Invoice = sequelize.define('Invoice', {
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
  invoiceNumber: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  invoiceCategory: {
    type: DataTypes.ENUM('BB', 'BC', 'BE'),
    allowNull: false,
    defaultValue: 'BC',
  },
  clientId: {
    type: DataTypes.INTEGER,
    allowNull: true,
  },
  studentId: { type: DataTypes.INTEGER, allowNull: true },
  contractId: { type: DataTypes.INTEGER, allowNull: true },
  milestoneId: { type: DataTypes.INTEGER, allowNull: true },
  createdBy: { type: DataTypes.INTEGER, allowNull: true },
  amount: {
    type: DataTypes.DECIMAL(10, 2),
    allowNull: false,
  },
  currency: { type: DataTypes.STRING(3), allowNull: false, defaultValue: 'INR' },
  subtotal: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
  taxAmount: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
  discountAmount: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
  totalAmount: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
  notes: { type: DataTypes.TEXT, allowNull: true },
  terms: { type: DataTypes.TEXT, allowNull: true },
  paymentMethod: { type: DataTypes.STRING, allowNull: true },
  gstType: { type: DataTypes.ENUM('IGST', 'CGST_SGST'), allowNull: false, defaultValue: 'IGST' },
  clientName: { type: DataTypes.STRING, allowNull: true },
  clientEmail: { type: DataTypes.STRING, allowNull: true },
  clientPhone: { type: DataTypes.STRING, allowNull: true },
  clientCompany: { type: DataTypes.STRING, allowNull: true },
  clientGST: { type: DataTypes.STRING, allowNull: true },
  clientAddress: { type: DataTypes.TEXT, allowNull: true },
  invoiceStatus: { type: DataTypes.ENUM('Draft', 'Sent', 'Cancelled'), allowNull: false, defaultValue: 'Sent' },
  issueDate: {
    // Calendar date on which the invoice is issued.
    type: DataTypes.DATEONLY,
  },
  dueDate: {
    type: DataTypes.DATEONLY,
  },
  paymentStatus: {
    type: DataTypes.STRING,
    defaultValue: 'Unpaid',
  },
}, {
  timestamps: true,
  indexes: [
    {
      unique: true,
      fields: ['tenantId', 'invoiceNumber'],
      name: 'invoices_tenant_invoicenumber_unique'
    }
  ]
});

export default Invoice;
