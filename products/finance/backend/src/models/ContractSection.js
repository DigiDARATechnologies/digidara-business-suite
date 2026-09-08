import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const ContractSection = sequelize.define('ContractSection', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  templateId: { type: DataTypes.INTEGER, allowNull: true },
  contractId: { type: DataTypes.INTEGER, allowNull: true },
  title: { type: DataTypes.STRING, allowNull: false },
  body: { type: DataTypes.TEXT, allowNull: false },
  isLegalProtection: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: false },
  sortOrder: { type: DataTypes.INTEGER, allowNull: false, defaultValue: 0 },
}, { timestamps: true });

export default ContractSection;
