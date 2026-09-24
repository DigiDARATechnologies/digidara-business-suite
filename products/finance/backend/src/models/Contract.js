import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const Contract = sequelize.define('Contract', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id'
    }
  },
  clientId: { type: DataTypes.INTEGER, allowNull: true },
  projectId: { type: DataTypes.INTEGER, allowNull: true },
  contractNumber: { type: DataTypes.STRING, allowNull: true },
  title: { type: DataTypes.STRING, allowNull: true },
  description: { type: DataTypes.TEXT, allowNull: true },
  contractType: { type: DataTypes.STRING, allowNull: true },
  customContractType: { type: DataTypes.STRING, allowNull: true },
  status: { type: DataTypes.ENUM('Draft', 'Under Review', 'Ready to Send', 'Sent to Client', 'Pending Signature', 'Active', 'Cancelled', 'Terminated', 'Approved', 'Sent', 'Accepted', 'Completed'), allowNull: false, defaultValue: 'Draft' },
  workType: { type: DataTypes.STRING, allowNull: true },
  contractDate: { type: DataTypes.DATEONLY, allowNull: true },
  effectiveDate: { type: DataTypes.DATEONLY, allowNull: true },
  startDate: { type: DataTypes.DATEONLY, allowNull: true },
  endDate: { type: DataTypes.DATEONLY, allowNull: true },
  contractValue: { type: DataTypes.DECIMAL(12, 2), allowNull: true },
  baseValue: { type: DataTypes.DECIMAL(12, 2), allowNull: true },
  taxAmount: { type: DataTypes.DECIMAL(12, 2), allowNull: true },
  totalValue: { type: DataTypes.DECIMAL(12, 2), allowNull: true },
  currency: { type: DataTypes.ENUM('INR', 'USD'), allowNull: false, defaultValue: 'INR' },
  paymentTerms: { type: DataTypes.TEXT, allowNull: true },
  signedDate: { type: DataTypes.DATEONLY, allowNull: true },
  approvedBy: { type: DataTypes.INTEGER, allowNull: true },
  approvedAt: { type: DataTypes.DATE, allowNull: true },
  acceptedByName: { type: DataTypes.STRING, allowNull: true },
  acceptanceMethod: { type: DataTypes.STRING, allowNull: true },
  acceptedAt: { type: DataTypes.DATE, allowNull: true },
  completedAt: { type: DataTypes.DATE, allowNull: true },
  currentVersion: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 1 },
  notes: { type: DataTypes.TEXT, allowNull: true },
  createdBy: { type: DataTypes.INTEGER, allowNull: true },
}, {
  timestamps: true,
  indexes: [
    {
      unique: true,
      fields: ['tenantId', 'contractNumber'],
      name: 'contracts_tenant_contractnumber_unique'
    }
  ]
});

export default Contract;
