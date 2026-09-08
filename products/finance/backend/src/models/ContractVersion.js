import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const ContractVersion = sequelize.define('ContractVersion', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  contractId: { type: DataTypes.INTEGER, allowNull: false },
  versionNumber: { type: DataTypes.INTEGER, allowNull: false },
  changeSummary: { type: DataTypes.TEXT, allowNull: true },
  snapshot: { type: DataTypes.JSON, allowNull: true },
  createdBy: { type: DataTypes.INTEGER, allowNull: true },
}, { timestamps: true, updatedAt: false, indexes: [{ unique: true, fields: ['contractId', 'versionNumber'] }] });

export default ContractVersion;
