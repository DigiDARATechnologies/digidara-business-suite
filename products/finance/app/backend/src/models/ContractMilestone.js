import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const ContractMilestone = sequelize.define('ContractMilestone', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  contractId: { type: DataTypes.INTEGER, allowNull: false },
  title: { type: DataTypes.STRING, allowNull: false },
  description: { type: DataTypes.TEXT, allowNull: true },
  dueDate: { type: DataTypes.DATEONLY, allowNull: true },
  amount: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
  status: { type: DataTypes.ENUM('Pending', 'Ready To Invoice', 'Invoiced', 'Paid', 'Waived'), allowNull: false, defaultValue: 'Pending' },
  sortOrder: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 0 },
}, { timestamps: true });

export default ContractMilestone;
